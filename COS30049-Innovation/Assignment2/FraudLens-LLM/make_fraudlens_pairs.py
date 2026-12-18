"""Merge FraudLens analyst examples into the prepared banking data.

Kept as the record of how data/prepared_fraudlens/ was made. It will not run from this folder: facts and
wording came from an example generator (src/chatbot) in an earlier version of our project, which is not
included. They were rendered as plain English because GPT-2's tokenizer has no slot tokens. The facts are
synthetic but use the factor names of the earlier fraud models.
Test rows use only the held-out question and answer patterns.
"""
import argparse
import hashlib
import json
import random
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PROVIDED_COUNTS = dict(train=8000, dev=500, test=1000)
# Generated maths with wrong answers, and support placeholders the model would copy.
DROP_QUESTION = re.compile(r"^\s*(calculate|determine|compute)\b", re.I)
DROP_ANSWER = re.compile(r"\[[^\]\n]{2,40}\]")


def context(f, factors, channel_phrases):
    lines = [f"Channel: {channel_phrases[f.channel]}", f"Risk level: {f.level}", f"Score: {f.score:.2f}",
             f"Review threshold: {f.threshold:.2f}", f"Flagged for review: {'yes' if f.flagged else 'no'}",
             "Factors, most important first:"]
    lines += [f"- {factors[f.channel][fid][0 if d == 'up' else 1]}" for fid, d in f.factors]
    if f.cluster:
        lines.append(f"Behaviour group: {f.cluster}")
    return "\n".join(lines)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--repo", type=Path, required=True, help="earlier project folder holding src/chatbot")
    p.add_argument("--base", type=Path, default=ROOT/"data/prepared")
    p.add_argument("--out", type=Path, default=ROOT/"data/prepared_fraudlens")
    p.add_argument("--results-dir", type=Path, help="real classifier result CSVs, instead of synthetic facts")
    p.add_argument("--seed", type=int, default=42)
    a = p.parse_args()
    if a.out.exists() and any(a.out.iterdir()):
        raise FileExistsError(f"{a.out} must be empty")

    # This project also has a package called src, so the repo must come first on the path.
    sys.path.insert(0, str(a.repo.resolve()))
    from src.chatbot.checks import render
    from src.chatbot.dataset import make_example
    from src.chatbot.facts import CHANNEL_PHRASES, FACTORS_V4, load_results_csv, synthetic_facts
    from src.chatbot.templates import QTYPES

    rng = random.Random(a.seed)
    real = [f for path in sorted(a.results_dir.glob("*.csv")) for f in load_results_csv(path)] if a.results_dir else []
    if a.results_dir and not real:
        raise ValueError(f"no rows in {a.results_dir}")
    if real:
        rng.shuffle(real)
        n_test, n_dev = len(real)//10, len(real)//10
        pools = dict(test=real[:n_test], dev=real[n_test:n_test+n_dev], train=real[n_test+n_dev:])
    else:
        pools = {name: synthetic_facts(n, rng, id_prefix=name[0].upper(), factors=FACTORS_V4)
                 for name, n in PROVIDED_COUNTS.items()}

    base_manifest = json.loads((a.base/"manifest.json").read_text(encoding="utf-8"))
    merged, counts, dropped = {}, {}, {}
    for name, facts in pools.items():
        pairs = []
        for f in facts:
            ex = make_example(f, rng.choice(QTYPES), "test" if name == "test" else "train", rng)
            if ex is not None:
                pairs.append(dict(instruction=ex["question"], input=context(f, FACTORS_V4, CHANNEL_PHRASES),
                                  output=render(ex["answer"].split(), f, FACTORS_V4), source="fraudlens",
                                  qtype=ex["qtype"], facts=f.to_dict()))
        base = json.loads((a.base/f"{name}.json").read_text(encoding="utf-8"))
        kept = [dict(r, source="banking") for r in base
                if not DROP_QUESTION.search(r["instruction"]) and not DROP_ANSWER.search(r["output"])]
        rows = pairs + kept
        random.Random(a.seed+len(name)).shuffle(rows)
        merged[name] = rows
        counts[name] = dict(fraudlens=len(pairs), banking=len(kept))
        dropped[name] = len(base) - len(kept)

    # Self-check: held-out wording must stay out of training, and no slot may survive rendering.
    train_q = {r["instruction"] for r in merged["train"] if r["source"] == "fraudlens"}
    test_q = {r["instruction"] for r in merged["test"] if r["source"] == "fraudlens"}
    assert not train_q & test_q, f"held-out questions in train: {sorted(train_q & test_q)[:3]}"
    for rows in merged.values():
        for r in rows:
            if r["source"] == "fraudlens":
                assert not re.search(r"<\w+>|\bf_\w+|\bch_\w+|flag_(yes|no)", r["output"]), r["output"]

    a.out.mkdir(parents=True, exist_ok=True)
    hashes = {}
    for name, rows in merged.items():
        raw = json.dumps(rows, ensure_ascii=False, indent=2).encode()
        (a.out/f"{name}.json").write_bytes(raw)
        hashes[name] = hashlib.sha256(raw).hexdigest()
    phrases = {ch: sorted(x for pair in table.values() for x in pair) for ch, table in FACTORS_V4.items()}
    manifest = dict(
        source=base_manifest["source"], retail=base_manifest["retail"], seed=a.seed,
        fraudlens=dict(facts="classifier results" if real else "synthetic, with the frozen v4 factor names",
                       test_patterns="held out from training", factor_phrases=phrases),
        counts={k: sum(v.values()) for k, v in counts.items()}, counts_by_source=counts,
        dropped_from_banking=dict(dropped, rule="calculate/determine/compute questions; [placeholder] answers"),
        base_sha256=base_manifest["sha256"], sha256=hashes)
    (a.out/"manifest.json").write_bytes(json.dumps(manifest, indent=2).encode())
    print(json.dumps({k: manifest[k] for k in ("counts_by_source", "dropped_from_banking")}, indent=2))


if __name__ == "__main__":
    main()
