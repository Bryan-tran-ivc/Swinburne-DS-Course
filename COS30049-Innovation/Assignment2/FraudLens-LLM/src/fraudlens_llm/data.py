"""Prepare readable banking splits and response-only GPT labels."""
import argparse
import hashlib
import json
import random
import re
from pathlib import Path


def key(r):
    return re.sub(r"\s+", " ", r["instruction"] + " " + r.get("input", "")).strip().casefold()


def response_key(r):
    return re.sub(r"\s+", " ", r["output"]).strip().casefold()


def clean(rows, blocked=()):
    seen, out = set(blocked), []
    for x in rows:
        if not isinstance(x, dict):
            continue
        q, a, context = x.get("instruction"), x.get("output"), x.get("input", "")
        if not isinstance(q, str) or not q.strip() or not isinstance(a, str) or not a.strip() or not isinstance(context, str):
            continue
        r = dict(instruction=q.strip(), input=context.strip(), output=a.strip())
        if key(r) not in seen:
            seen.add(key(r))
            out.append(r)
    return out


def prompt(r):
    s = ("You are FraudLens Assistant. Explain risk results using only the values given; a score is not proof of fraud. "
         "Explain banking concepts clearly. Ask for the country and bank before giving local rules or fees. "
         "Never request full card numbers, PINs, passwords, or one-time codes.\n\n"
         "### Question:\n" + r["instruction"])
    if r.get("input"):
        s += "\n\n### Context:\n" + r["input"]
    return s + "\n\n### Answer:\n"


def _retail_split(rows, seed, cap):
    groups, rejected = {}, 0
    for x in rows:
        q, a = x.get("instruction"), x.get("response")
        if not isinstance(q, str) or not isinstance(a, str) or not q.strip() or not a.strip():
            continue
        if re.search(r"\{\{[^}]+\}\}|<[^>]+>|\[[^\]\n]{2,40}\]", q+a):
            rejected += 1
            continue
        r = dict(instruction=q.strip(), input="", output=a.strip())
        groups.setdefault(response_key(r), []).append((r, str(x.get("category", "unknown"))))
    values = list(groups.values())
    random.Random(seed).shuffle(values)
    chosen, count = [], 0
    for group in values:
        if count + len(group) <= cap:
            chosen.append(group)
            count += len(group)
    if len(chosen) < 10:
        raise ValueError("too few retail response groups after filtering")
    n = len(chosen)
    return (chosen[:int(.8*n)], chosen[int(.8*n):int(.9*n)], chosen[int(.9*n):]), rejected, count


def _flatten(groups, blocked):
    seen, out, cats = set(blocked), [], {}
    for group in groups:
        for r, cat in group:
            if key(r) in seen:
                continue
            seen.add(key(r))
            out.append(r)
            cats[cat] = cats.get(cat, 0) + 1
    return out, cats


def prepare(config, output, local_data=None):
    seed = config["seed"]
    retail_report = {"enabled": False}
    if local_data:
        raw = Path(local_data).read_text(encoding="utf-8")
        rows = json.loads(raw) if str(local_data).endswith(".json") else [json.loads(x) for x in raw.splitlines() if x.strip()]
        rows = clean(rows)
        random.Random(seed).shuffle(rows)
        if len(rows) < 30:
            raise ValueError("need at least 30 unique local records")
        n = len(rows)
        train, dev, test = rows[:int(.8*n)], rows[int(.8*n):int(.9*n)], rows[int(.9*n):]
        source = {"local_path": str(Path(local_data).resolve()), "sha256": hashlib.sha256(raw.encode()).hexdigest()}
    else:
        from datasets import load_dataset
        from huggingface_hub import HfApi
        api = HfApi()
        rev = api.dataset_info(config["dataset"], revision=config["dataset_revision"]).sha
        ds = load_dataset(config["dataset"], revision=rev)
        held = clean(ds["validation"])
        random.Random(seed).shuffle(held)
        mid = len(held)//2
        primary_dev, primary_test = held[:mid], held[mid:]
        if not primary_dev or not primary_test:
            raise ValueError("published validation too small")
        retail_train = retail_dev = retail_test = []
        if config.get("retail_dataset") and config.get("retail_max_rows", 0):
            rrev = api.dataset_info(config["retail_dataset"], revision=config["retail_revision"]).sha
            retail_raw = load_dataset(config["retail_dataset"], revision=rrev, split="train")
            split, rejected, sampled = _retail_split(retail_raw, seed, config["retail_max_rows"])
            blocked = {key(x) for x in held}
            retail_dev, dev_cats = _flatten(split[1], blocked)
            retail_test, test_cats = _flatten(split[2], blocked | {key(x) for x in retail_dev})
            blocked |= {key(x) for x in retail_dev + retail_test}
            primary_train = clean(ds["train"], blocked)
            retail_train, train_cats = _flatten(split[0], blocked | {key(x) for x in primary_train})
            train = primary_train + retail_train
            retail_report = dict(enabled=True, dataset=config["retail_dataset"], revision=rrev,
                                 license="CDLA-Sharing-1.0", available=len(retail_raw), sampled=sampled,
                                 rejected_placeholders=rejected,
                                 split_counts=dict(train=len(retail_train), dev=len(retail_dev), test=len(retail_test)),
                                 categories=dict(train=train_cats, dev=dev_cats, test=test_cats),
                                 grouping="identical normalized retail responses assigned to one split")
        else:
            train = clean(ds["train"], {key(x) for x in held})
        dev, test = primary_dev + retail_dev, primary_test + retail_test
        for offset, rows in enumerate((train, dev, test)):
            random.Random(seed+offset).shuffle(rows)
        source = {"dataset": config["dataset"], "revision": rev}
    sets = [set(map(key, x)) for x in (train, dev, test)]
    if not train or not dev or not test or sets[0]&sets[1] or sets[0]&sets[2] or sets[1]&sets[2]:
        raise ValueError("empty or overlapping splits")
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    if any(output.iterdir()):
        raise FileExistsError("prepared directory must be empty")
    hashes = {}
    for name, rows in (("train", train), ("dev", dev), ("test", test)):
        raw = json.dumps(rows, ensure_ascii=False, indent=2)
        # Bytes, because write_text would turn \n into \r\n on Windows and break the hash.
        (output/f"{name}.json").write_bytes(raw.encode())
        hashes[name] = hashlib.sha256(raw.encode()).hexdigest()
    manifest = dict(source=source, retail=retail_report, seed=seed,
                    counts=dict(train=len(train), dev=len(dev), test=len(test)), sha256=hashes,
                    caveat="Exact prompt duplicates and identical retail responses isolated; semantic paraphrases not audited.")
    (output/"manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


def encode_row(row, enc, limit):
    prefix, answer = enc.encode(prompt(row)), enc.encode(row["output"])
    if len(prefix) >= limit-2 or not answer:
        return None
    room = limit - len(prefix)
    # EOS only on complete answers, otherwise cut answers teach stopping mid-sentence.
    ids = prefix + (answer + [50256] if len(answer) < room else answer[:room])
    return ids[:-1], [-100]*(len(prefix)-1) + ids[len(prefix):]


def load_encoded(data_dir, name, limit, source=None):
    import tiktoken
    enc = tiktoken.get_encoding("gpt2")
    rows = json.loads((Path(data_dir)/f"{name}.json").read_text(encoding="utf-8"))
    return [x for r in rows if (source is None or r.get("source") == source)
            and (x := encode_row(r, enc, limit)) is not None]


def fact_problems(answer, row, phrases):
    """Check a generated answer against its risk result (plan 2.8.4).

    Returns (wrong facts, missing parts); both empty means correct. Phrases are the channel's
    factor sentences from the prepared manifest.
    """
    f, low, qtype = row["facts"], answer.lower(), row["qtype"]
    score, threshold = f"{f['score']:.2f}", f"{f['threshold']:.2f}"
    wrong, missing = [], []
    if set(re.findall(r"\b(low|medium|high)\b", low)) - {f["level"]}:
        wrong.append("wrong risk level")
    if set(re.findall(r"\b\d\.\d+\b", low)) - {score, threshold}:
        wrong.append("wrong number")
    named = sorted((low.index(x), x) for x in phrases if x in low)
    allowed = [line[2:].lower() for line in row["input"].splitlines() if line.startswith("- ")]
    if any(x not in allowed for _, x in named):
        wrong.append("factor not in the result")
    elif [x for _, x in named] != allowed[:len(named)]:
        wrong.append("factors out of order")
    flag = "was flagged for review" in low, "was not flagged for review" in low
    if flag[0 if not f["flagged"] else 1]:
        wrong.append("wrong review flag")
    main = allowed[0] if allowed else None
    refused = "only answer questions about" in low
    needs = {
        "why": [f["level"] in low, main is None or main in low],
        "score": [score in low, f["level"] in low],
        "top_factor": [main is None or (bool(named) and named[0][1] == main)],
        "threshold": [threshold in low, flag[0 if f["flagged"] else 1]],
        "next_step": [main is None or main in low] if f["flagged"] else [f["level"] in low],
        "cluster": [f["cluster"].lower() in low] if f.get("cluster") else ["only" in low and "card" in low],
        "proof": ["proof" in low or "prove" in low],
        "offtopic": [refused],
    }[qtype]
    if not all(needs) or (refused and qtype != "offtopic"):
        missing.append(f"does not answer the {qtype} question")
    return wrong, missing


def result_phrases(results):
    """Every factor sentence that exported risk results can show, in both directions, for fact_problems."""
    lines = {line[2:].lower() for r in results for line in r["input"].splitlines() if line.startswith("- ")}
    return sorted(lines | {x.replace(" raised ", " lowered ") for x in lines} | {x.replace(" lowered ", " raised ") for x in lines})


def result_questions(results, prepared_rows, seed=42):
    """Ask each exported result one question, using the prepared rows' wording and taking question types in turn.

    The behaviour-group type is left out because exported results have no behaviour group.
    """
    wordings = {}
    for r in prepared_rows:
        if r.get("source") == "fraudlens" and r["qtype"] != "cluster":
            wordings.setdefault(r["qtype"], set()).add(r["instruction"])
    qtypes, rng = sorted(wordings), random.Random(seed)
    return [dict(r, qtype=qtypes[i % len(qtypes)], instruction=rng.choice(sorted(wordings[qtypes[i % len(qtypes)]])))
            for i, r in enumerate(results)]


def batch(rows):
    import torch
    n = max(len(x[0]) for x in rows)
    ids = torch.tensor([x[0]+[50256]*(n-len(x[0])) for x in rows])
    labels = torch.tensor([x[1]+[-100]*(n-len(x[1])) for x in rows])
    return ids, labels


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--config", default="configs/kaggle_t4.json")
    p.add_argument("--out", default="/kaggle/working/fraudlens_data")
    p.add_argument("--local-data")
    a = p.parse_args()
    print(json.dumps(prepare(json.loads(Path(a.config).read_text()), a.out, a.local_data), indent=2))


if __name__ == "__main__":
    main()
