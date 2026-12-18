"""Build the v2 training data (data/prepared_v2/) for a new adapter trained from scratch.

It holds four parts, each tagged in "source" so its effect can be measured on its own:
  fraudlens, banking  Assignment 2's prepared rows, reused unchanged (hash-checked against their manifest)
  retail_v2           more Bitext retail banking rows, only from answer groups Assignment 2 did not use
  cyber               Trendyol cybersecurity rows whose whole answer fits in the context
  infosec             pAILabs threat-intelligence Q&A (phishing kits, attacks on banks), same filters
  finance             finance-alpaca rows about money (loans, cards, tax, investing), same filters
  sourced             questions about library passages: the context lists 3 passages, the answer quotes the
                      relevant one and cites it as [n]; some rows have no relevant passage and say so
Library documents are split between train/dev/test as whole documents, so dev and test measure passages the
model has never seen. Needs `datasets` and `tiktoken` (requirements-train.txt).

    python make_v2_data.py
"""
import argparse
import hashlib
import json
import random
import re
from pathlib import Path

import tiktoken

from src.fraudlens_llm.data import _flatten, _retail_split, clean, encode_row, key, response_key
from src.fraudlens_llm.library import load, sources_block, words

ROOT = Path(__file__).resolve().parent
A2_DATA = ROOT.parents[2]/"Assignment2"/"FraudLens-LLM"/"data"/"prepared_fraudlens"
NO_SOURCE = ("The sources I was given do not cover this, so I cannot give a cited answer. "
             "Try asking about a specific security or banking topic.")
GENERIC = re.compile(r"^(introduction|overview|summary|conclusions?|background|description|purpose|scope|"
                     r"related works?|discussion|results?|methodology|methods?|executive summary|"
                     r"full scope of papers|preface|foreword|notes?|other)$", re.I)
PREVENT = re.compile(r"prevent|mitigat|defen[cs]|protect|countermeasure|recommend|how to", re.I)
EXAMPLE = re.compile(r"example|scenario|case stud", re.I)
TRAIN_TEMPLATES = ["What is {t}?", "Can you explain {t}?", "What should I know about {t}?", "Tell me about {t}.",
                   "What do the guidelines say about {t}?"]
TEST_TEMPLATES = ["Could you summarise {t} for me?", "Give me an overview of {t}.",
                  "What does the guidance say regarding {t}?"]
PREVENT_TRAIN = ["How can {t} be prevented?", "How do I protect against {t}?", "What are the defences against {t}?"]
PREVENT_TEST = ["What steps reduce the risk of {t}?"]
EXAMPLE_TRAIN = ["Can you give an example of {t}?", "What does {t} look like in practice?"]
EXAMPLE_TEST = ["Describe a real case of {t}."]

# ---- Questions mined from the passage's own sentences (the answer is the sentence itself, so it fits exactly) ----
SENTENCE = re.compile(r"(?<=[.!?])\s+(?=[A-Z(\"'])")
# Words that show a "term" is not a thing being defined ("If they are ...", "This dataset is ...").
NOT_A_TERM = re.compile(r"\b(this|that|these|those|it|its|they|their|we|our|you|your|he|she|there|which|who|whose|if|"
                        r"because|although|when|while|since|once|unless|whether|ensure|examples?|leaders?|figure|table|"
                        r"section|appendix|step|following|result|results|goal|purpose|aim|reason|answer|problem|"
                        r"challenge|first|second|next|last|other|another|each|some|many|most|several|all|both|such|one)\b|\d",
                        re.I)
DEFINITION = re.compile(r"^(?:An? |The )?(?P<term>[A-Za-z][\w\-/&' ]{1,50}?)(?: \([A-Z][\w-]{1,10}\))? "
                        r"(?P<verb>is|are|refers to|means) (?P<pred>.+)$")
# The words after "is"/"are" must read like a definition: "is a/an/the ...", "are <things> that/which ...".
DEFINES_IS = re.compile(r"^(?:an?|the|one of the|any|defined as|known as|a type of|a form of|a kind of)\b", re.I)
DEFINES_ARE = re.compile(r"^(?:\w+ )?\w+s\b (?:that|which|in which|of|used|where|designed|for|with|whose|who)\b")
ABOUT_THE_PAPER = re.compile(r"\b(our|we|this paper|this section|this part|this study|in this|these experiments)\b", re.I)
ADVICE = re.compile(r"^(?:The |A |An )?(?P<subj>[A-Za-z][\w\-/' ]{2,50}?) (?:should|must|SHALL|SHOULD|MUST)"
                    r"(?P<neg> not| NOT)? be (?P<verb>\w+ed)\b")
DEFINE_TRAIN = ["What is {t}?", "What does {t} mean?", "Can you explain what {t} is?", "Define {t}.",
                "What is meant by {t}?"]
DEFINE_TEST = ["What exactly is {t}?", "I keep hearing about {t}. What is it?"]
DEFINE_PLURAL_TRAIN = ["What are {t}?", "Can you explain what {t} are?", "Define {t}.", "What is meant by {t}?"]
DEFINE_PLURAL_TEST = ["What exactly are {t}?"]
ADVICE_TRAIN = ["How should {s} be {v}?", "What is the guidance on how {s} should be {v}?"]
ADVICE_NOT_TRAIN = ["Should {s} be {v}?"]
ADVICE_TEST = ["In what way should {s} be {v}?"]
# Words the question templates add around the subject (used by the self-check to see the subject alone).
TEMPLATE_WORDS = set(words(re.sub(r"\{\w\}", " ", " ".join(
    DEFINE_TRAIN + DEFINE_TEST + DEFINE_PLURAL_TRAIN + DEFINE_PLURAL_TEST + ADVICE_TRAIN + ADVICE_NOT_TRAIN + ADVICE_TEST))))


def complete(encoded):
    """True when encode_row kept the whole answer: only then does it end the labels with the end token."""
    return encoded is not None and encoded[1][-1] == 50256


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def split_three(items, rng, dev_share=0.1, test_share=0.1):
    items = list(items)
    rng.shuffle(items)
    n_test = max(1, round(test_share*len(items))) if len(items) >= 5 else 0
    n_dev = max(1, round(dev_share*len(items))) if len(items) >= 5 else 0
    return items[n_test+n_dev:], items[n_test:n_test+n_dev], items[:n_test]


# ----------------------------------------------------------------------------- extra datasets
def retail_extra(config, base_rows, rng_seed):
    from datasets import load_dataset
    raw = load_dataset(config["retail_dataset"], revision=config["retail_revision"], split="train")
    used = {response_key(r) for r in base_rows}
    fresh = [x for x in raw if isinstance(x.get("response"), str)
             and response_key({"output": x["response"].strip()}) not in used]
    split, _, _ = _retail_split(fresh, rng_seed, config["retail_extra_rows"])
    blocked = {key(r) for r in base_rows}
    out = []
    for groups in split:
        rows, _ = _flatten(groups, blocked)
        blocked |= {key(r) for r in rows}
        out.append([dict(r, source="retail_v2") for r in rows])
    return out


# Question-and-answer sets answered from memory: config prefix -> (how a raw row becomes instruction/input/output).
QA_SETS = {
    "cyber": lambda x: {"instruction": x.get("user"), "input": "", "output": x.get("assistant")},
    "infosec": lambda x: {"instruction": x.get("question"), "input": "", "output": x.get("answer")},
    "finance": lambda x: {"instruction": x.get("instruction"), "input": x.get("input") or "", "output": x.get("output")},
}
# finance-alpaca mixes finance questions with general Alpaca tasks ("Give three tips for staying healthy");
# only rows that are about money are kept.
# Whole words or exact inflections only: a loose prefix such as "fee" also matches "feeling".
FINANCE_WORDS = re.compile(r"\b(bank(s|ing|er|ers)?|loans?|credit|debts?|mortgages?|interest rates?|invest(s|ed|ing|"
                           r"ment|ments|or|ors)?|stocks?|bonds?|funds?|funding|tax(es|ed|ation)?|money|cash|payments?|"
                           r"pay(s|ing)?|paid|(credit|debit|bank) cards?|accounts?|savings?|budget(s|ing)?|financ(e|es|"
                           r"ial|ing)|insurance|retire(d|ment)?|pensions?|dividends?|brokers?|brokerage|fees|income|"
                           r"wages?|salary|currenc(y|ies)|inflation|lend(s|ing|er|ers)?|borrow(s|ed|ing)?|fraud|scams?|"
                           r"IRA|401k|ETFs?|shares|equity|portfolio)\b", re.I)
# General writing tasks from Alpaca that mention money in passing ("Rewrite this sentence about a bank ...").
GENERAL_TASK = re.compile(r"^(rewrite|edit|write a (poem|story|song|haiku)|generate a (poem|story|list|title)|translate|"
                          r"classify|categori[sz]e|name (three|five|two)|give three|summari[sz]e the (following|text)|"
                          r"share your opinion|create a (poem|story|slogan))", re.I)
QA_LICENCES = {"cyber": "Apache-2.0", "infosec": "Apache-2.0",
               "finance": "MIT per the dataset card; built from Stack Exchange answers (CC BY-SA) and Stanford "
                          "Alpaca (CC BY-NC 4.0), so non-commercial use with attribution"}
# Numbered marks like "[1]" in a from-memory answer would teach the model to cite without a source.
CITATION_MARK = re.compile(r"\[\d{1,3}\]")


def qa_set(config, name, enc, blocked, rng):
    """Rows of one question-and-answer set: cleaned, deduplicated against `blocked`, whole answers only, capped,
    then split 80/10/10. Returns (train, dev, test, clean_count, fitting_count)."""
    from datasets import load_dataset
    raw = load_dataset(config[f"{name}_dataset"], revision=config[f"{name}_revision"], split="train")
    rows = clean((QA_SETS[name](x) for x in raw), blocked)
    if name == "finance":
        rows = [r for r in rows if FINANCE_WORDS.search(r["instruction"]) and not GENERAL_TASK.search(r["instruction"])]
    rows = [r for r in rows if not CITATION_MARK.search(r["output"])]
    limit = config["context_length"]
    # Only answers that fit whole: a cut answer would teach the model to stop mid-sentence.
    fits = [r for r in rows if complete(encode_row(r, enc, limit))]
    rng.shuffle(fits)
    chosen = [dict(r, source=name) for r in fits[:config[f"{name}_max_rows"]]]
    n = len(chosen)
    return chosen[:int(.8*n)], chosen[int(.8*n):int(.9*n)], chosen[int(.9*n):], len(rows), len(fits)


# ----------------------------------------------------------------------------- source-cited rows
def topic(lib, chunk):
    """What a passage is about: its heading, or the document's subject when the heading is generic."""
    title = lib.source(chunk)["title"]
    subject = title.split(": ", 1)[-1] if ": " in title else title
    heading = re.sub(r"\s+", " ", chunk["heading"]).strip(" :.")
    if (not heading or GENERIC.match(heading) or len(heading.split()) > 7 or ":" in heading
            or (heading.isupper() and len(heading) > 20)):
        return subject, ""
    return heading, heading


def lower_words(text):
    """Lower-case a heading for use mid-sentence, keeping acronyms such as MFA or NIST."""
    return " ".join(w if (w.isupper() and len(w) > 1) or any(c.isdigit() for c in w) else w.lower() for w in text.split())


def question(lib, chunk, rng, held_out):
    """A question from the passage's heading, or None when the heading says nothing about the passage.

    (Questions about a whole document, such as "What does NIST SP 800-30 say?", were dropped: one passage cannot
    answer them, and the audit showed their answers were close to random sentences.)
    """
    subject, heading = topic(lib, chunk)
    t = lower_words(subject)
    if not heading:
        return None
    # Only OWASP documents are each about one threat, so "How to Prevent" there means preventing that threat.
    threat = lib.source(chunk)["publisher"] == "OWASP"
    if threat and PREVENT.search(heading):
        t = lower_words(topic(lib, dict(chunk, heading=""))[0])
        pool = PREVENT_TEST if held_out else PREVENT_TRAIN
    elif threat and EXAMPLE.search(heading):
        t = lower_words(topic(lib, dict(chunk, heading=""))[0])
        pool = EXAMPLE_TEST if held_out else EXAMPLE_TRAIN
    else:
        pool = TEST_TEMPLATES if held_out else TRAIN_TEMPLATES
    return rng.choice(pool).format(t=t)


def answer_sentences(chunk, q, max_words=60):
    """The 1-2 passage sentences that share most words with the question and heading, in passage order."""
    # Stray list numbers ("... real-time performance. 5.") are dropped from both ends of a sentence.
    sentences = [re.sub(r"^\d+\.\s+|\s+\d+\.$", "", s.strip())
                 for s in re.split(r"(?<=[.!?])\s+(?=[A-Z(\"'])", chunk["text"])]
    sentences = [s for s in sentences if len(s.split()) >= 5]
    want = set(words(q + " " + chunk["heading"]))
    ranked = sorted(range(len(sentences)), key=lambda i: (-len(want & set(words(sentences[i]))), i))
    picked, total = [], 0
    for i in ranked:
        n = len(sentences[i].split())
        if picked and total + n > max_words:
            continue
        picked.append(i)
        total += n
        if len(picked) == 2 or total >= max_words:
            break
    text = " ".join(sentences[i] for i in sorted(picked)) if picked else chunk["text"]
    return text if text.endswith((".", "!", "?")) else text + "."


def with_follow_on(sentences, i, max_words=60):
    """Sentence i, plus the next one when it carries on the same point ("It ...", "This ...")."""
    text = sentences[i]
    if i + 1 < len(sentences) and re.match(r"(It|This|They|These|For example|However|In addition)\b", sentences[i + 1]):
        if len((text + " " + sentences[i + 1]).split()) <= max_words:
            text += " " + sentences[i + 1]
    return text


def mined_pairs(chunk, rng, held_out):
    """(kind, question, answer) pairs from the passage's definition and advice sentences.

    A definition gets two differently worded questions, so the model learns to answer whatever the wording.
    """
    sentences = [s.strip() for s in SENTENCE.split(chunk["text"])]
    pairs = []
    for i, s in enumerate(sentences):
        if not 8 <= len(s.split()) <= 60 or s.endswith("?"):
            continue
        m = DEFINITION.match(s)
        if m and len(m["term"].split()) <= 5 and not NOT_A_TERM.search(m["term"]) and not ABOUT_THE_PAPER.search(m["pred"]):
            plural = m["verb"] == "are"
            if (m["verb"] in ("refers to", "means") or DEFINES_IS.match(m["pred"])
                    or (plural and DEFINES_ARE.match(m["pred"]))):
                t = lower_words(m["term"].strip())
                pool = (DEFINE_PLURAL_TEST if held_out else DEFINE_PLURAL_TRAIN) if plural else \
                       (DEFINE_TEST if held_out else DEFINE_TRAIN)
                for template in rng.sample(pool, min(2, len(pool))):
                    pairs.append(("definition", template.format(t=t), with_follow_on(sentences, i)))
                continue
        m = ADVICE.match(s)
        if m and len(m["subj"].split()) <= 6 and not NOT_A_TERM.search(m["subj"]):
            subj, verb = lower_words(m["subj"].strip()), m["verb"]
            pool = ADVICE_TEST if held_out else (ADVICE_NOT_TRAIN if m["neg"] else ADVICE_TRAIN)
            pairs.append(("advice", rng.choice(pool).format(s=subj, v=verb), with_follow_on(sentences, i)))
    return pairs


def heading_pair(lib, chunk, rng, held_out):
    """The fallback question from the passage's heading, kept only when the answer really is about it."""
    q = question(lib, chunk, rng, held_out)
    if q is None:
        return []
    answer = answer_sentences(chunk, q)
    subject = set(words(topic(lib, chunk)[0]))
    # Every word of the topic must appear in the answer (otherwise the passage only sits under the heading), and
    # a paper talking about itself ("our group designed ...") is not an answer to a general question.
    if not subject or not subject <= set(words(answer)) or ABOUT_THE_PAPER.search(answer):
        return []
    return [("heading", q, answer)]


def sourced_rows(lib, docs, allowed, rng, negative_share, held_out, enc, limit, copies=1):
    """Cited rows for the passages of the given documents; distractors come only from `allowed` documents.

    Each passage gives its mined definition/advice pairs, or else one heading question. About negative_share of
    the rows get no fitting passage and must decline: half of those use passages from the same publisher (similar
    style, different subject), so the model cannot decline just because the source looks unfamiliar. With
    copies=2 (training only) each answered question appears twice, with other distractors and the right passage
    in another position, so the model learns to choose by content, not by position.
    """
    blocked_docs = set(lib.sources) - allowed
    publisher = {d: lib.sources[d]["publisher"] for d in lib.sources}
    pool = [c for c in lib.chunks if c["doc"] in allowed]
    position = {c["id"]: i for i, c in enumerate(lib.chunks)}
    # Answered questions appear `copies` times, so declines are drawn more often to stay negative_share of the rows.
    decline = copies*negative_share/(1 + (copies - 1)*negative_share)
    rows = []
    for chunk in (c for c in lib.chunks if c["doc"] in docs):
        for kind, q, answer in mined_pairs(chunk, rng, held_out) or heading_pair(lib, chunk, rng, held_out):
            if rng.random() < decline:
                same = rng.random() < 0.5
                others = [c for c in pool if c["doc"] != chunk["doc"]
                          and (publisher[c["doc"]] == publisher[chunk["doc"]]) == same] or \
                         [c for c in pool if c["doc"] != chunk["doc"]]
                picks, tries = [], 0
                while len(picks) < 3 and tries < 500:
                    tries += 1
                    c = rng.choice(others)
                    if c not in picks and lib.coverage(q, position[c["id"]]) < 0.2:
                        picks.append(c)
                if len(picks) < 3:
                    continue
                contexts = [(picks, 0)]
            else:
                ranked = [c for c, _ in lib.search(q, k=8, min_score=0, min_coverage=0, exclude_docs=blocked_docs)
                          if c["id"] != chunk["id"]]
                slots = rng.sample([1, 2, 3], copies)
                contexts = []
                for copy, gold in enumerate(slots):
                    hits = ranked[2*copy:2*copy + 2]  # the first copy gets the two best distractors, the next two after
                    while len(hits) < 2:
                        c = rng.choice(pool)
                        if c["id"] != chunk["id"] and c not in hits:
                            hits.append(c)
                    contexts.append((hits[:gold-1] + [chunk] + hits[gold-1:], gold))
            for context, gold in contexts:
                output = f"{answer} [{gold}]" if gold else NO_SOURCE
                row = dict(instruction=q, input=sources_block(lib, context), output=output, source="sourced",
                           qtype="sourced" if gold else "no_source", kind=kind if gold else "no_source", gold=gold,
                           passages=[c["id"] for c in context])
                if complete(encode_row(row, enc, limit)):
                    rows.append(row)
    return rows


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--config", type=Path, default=ROOT/"configs"/"kaggle_t4_v2.json")
    p.add_argument("--base", type=Path, default=A2_DATA, help="Assignment 2's data/prepared_fraudlens")
    p.add_argument("--out", type=Path, default=ROOT/"data"/"prepared_v2")
    a = p.parse_args()
    if a.out.exists() and any(a.out.iterdir()):
        raise FileExistsError(f"{a.out} must be empty")
    config = json.loads(a.config.read_text(encoding="utf-8"))
    seed, limit = config["seed"], config["context_length"]
    enc = tiktoken.get_encoding("gpt2")

    base_manifest = json.loads((a.base/"manifest.json").read_text(encoding="utf-8"))
    base = {}
    for name in ("train", "dev", "test"):
        if sha(a.base/f"{name}.json") != base_manifest["sha256"][name]:
            raise ValueError(f"{name}.json does not match Assignment 2's manifest")
        base[name] = json.loads((a.base/f"{name}.json").read_text(encoding="utf-8"))
    every_base = [r for rows in base.values() for r in rows]

    retail = retail_extra(config, every_base, seed)
    blocked = {key(r) for r in every_base} | {key(r) for rows in retail for r in rows}
    qa = {}
    for name in QA_SETS:  # each set is deduplicated against everything loaded before it
        qa[name] = qa_set(config, name, enc, blocked, random.Random(seed))
        blocked |= {key(r) for part in qa[name][:3] for r in part}

    lib = load()
    rng = random.Random(seed)
    by_publisher = {}
    for doc, s in sorted(lib.sources.items()):
        by_publisher.setdefault(s["publisher"], []).append(doc)
    doc_split = {"train": set(), "dev": set(), "test": set()}
    for docs in by_publisher.values():
        # 70/10/20: the test share is larger than usual so the cited-answer test has enough rows to measure.
        for name, part in zip(("train", "dev", "test"), split_three(docs, rng, dev_share=0.1, test_share=0.2)):
            doc_split[name] |= set(part)
    share = config["sourced_negative_share"]
    sourced = {name: sourced_rows(lib, doc_split[name], doc_split[name] | (doc_split["train"] if name != "train" else set()),
                                  rng, share, name == "test", enc, limit, copies=2 if name == "train" else 1)
               for name in doc_split}

    merged = {}
    for i, name in enumerate(("train", "dev", "test")):
        rows = base[name] + retail[i] + [r for parts in qa.values() for r in parts[i]] + sourced[name]
        random.Random(seed + i).shuffle(rows)
        merged[name] = rows

    # Self-checks
    keys = [{key(r) for r in merged[n]} for n in ("train", "dev", "test")]
    assert not keys[0] & keys[1] and not keys[0] & keys[2] and not keys[1] & keys[2], "a row is in two splits"
    test_docs = doc_split["dev"] | doc_split["test"]
    for r in merged["train"]:
        if r["source"] == "sourced":
            assert not {pid.split("#")[0] for pid in r["passages"]} & test_docs, "held-out passage in train"
    for rows in merged.values():
        for r in rows:
            assert encode_row(r, enc, limit) is not None, "a row does not fit the context"
            if r["source"] == "sourced":
                n = len(r["passages"])
                cites = [int(x) for x in re.findall(r"\[(\d+)\]", r["output"])]
                assert all(1 <= c <= n for c in cites), "cites a passage that is not there"
                assert (cites == [r["gold"]]) if r["gold"] else not cites, "wrong citation"
                if r["kind"] in ("definition", "advice"):
                    asked = set(words(r["instruction"])) - TEMPLATE_WORDS  # the subject, not "keep hearing about"
                    assert len(asked & set(words(r["output"]))) >= len(asked)/2, f"answer off the question: {r}"

    a.out.mkdir(parents=True, exist_ok=True)
    hashes = {}
    for name, rows in merged.items():
        raw = json.dumps(rows, ensure_ascii=False, indent=1).encode()
        (a.out/f"{name}.json").write_bytes(raw)
        hashes[name] = hashlib.sha256(raw).hexdigest()
    counts = {n: {} for n in merged}
    for n, rows in merged.items():
        for r in rows:
            counts[n][r["source"]] = counts[n].get(r["source"], 0) + 1
    manifest = dict(
        source=base_manifest["source"], retail=base_manifest["retail"], fraudlens=base_manifest["fraudlens"], seed=seed,
        base=dict(path="Assignment2/FraudLens-LLM/data/prepared_fraudlens", sha256=base_manifest["sha256"]),
        retail_v2=dict(dataset=config["retail_dataset"], revision=config["retail_revision"], licence="CDLA-Sharing-1.0",
                       rule="only answer groups not used by Assignment 2", cap=config["retail_extra_rows"]),
        **{name: dict(dataset=config[f"{name}_dataset"], revision=config[f"{name}_revision"], licence=QA_LICENCES[name],
                      clean_rows=qa[name][3], fitting_rows=qa[name][4], cap=config[f"{name}_max_rows"],
                      rule=f"whole answer fits in {limit} tokens; no [n] marks in the answer"
                           + ("; finance questions only" if name == "finance" else ""))
           for name in QA_SETS},
        sourced=dict(library_built=json.loads((ROOT/"library"/"chunks.json").read_text(encoding="utf-8"))["built"],
                     documents={n: sorted(d) for n, d in doc_split.items()}, negative_share=share,
                     answers="extractive: 1-2 passage sentences + [n]; written by this script, no AI-written text",
                     questions="mined definitions (2 wordings each) and should/must advice, else the passage "
                               "heading when the answer contains every topic word; training rows appear twice "
                               "with other distractors and another position",
                     documents_split="70/10/20 by publisher",
                     test_templates="held out from training"),
        counts={n: len(r) for n, r in merged.items()}, counts_by_source=counts, sha256=hashes)
    (a.out/"manifest.json").write_bytes(json.dumps(manifest, indent=2).encode())
    print(json.dumps(dict(counts_by_source=counts, **{n: manifest[n] for n in QA_SETS}), indent=2))


if __name__ == "__main__":
    main()
