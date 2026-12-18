"""Search the source library (library/chunks.json) and write the passages the model may cite.

Plain BM25 over words, so no extra packages are needed. The same search builds the training data
(make_v2_data.py) and answers chat questions (app/services/assistant.py), so the model always sees
the kind of passages it was trained on.
"""
import json
import math
import re
from collections import Counter
from functools import lru_cache
from pathlib import Path

CHUNKS = Path(__file__).resolve().parents[2]/"library"/"chunks.json"
# A passage counts as related only with a BM25 score of at least MIN_SCORE and at least MIN_COVERAGE of the
# question's word weight. Set by hand on the built library: "what is phishing" (one common word, score ~6) must
# match, "what is the weather in Paris" (one rare word that happens to appear) must not.
MIN_SCORE = 4.0
MIN_COVERAGE = 0.6
K1, B = 1.5, 0.75
# What a v2 answer says when no passage fits (make_v2_data.py writes it into the training rows).
NOT_COVERED = "do not cover"
# A reference the model wrote itself (URL, DOI, "et al.", arXiv number) instead of citing a numbered passage.
INVENTED = re.compile(r"https?://|\bdoi\b|et al\.|arxiv:\s*\d", re.I)
STOP = set("""a an and are as at be been being but by can could did do does doing for from had has have how i if in
into is it its me my no not of on or our should so than that the their them then there these they this those to
up was we were what when where which who why will with would you your about any after also all more most other
some such only own same just very tell explain please give""".split())


def stem(word):
    """A light suffix trim so "emails" matches "email" and "stored" matches "store" (no stemming package)."""
    for suffix in ("ing", "ed", "es", "s", "e"):  # "e" too, so "store" and "stored" both become "stor"
        if len(word) > len(suffix) + 3 and word.endswith(suffix) and not word.endswith("ss"):
            return word[:-len(suffix)]
    return word


def words(text):
    return [stem(w) for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in STOP and len(w) > 1]


class Library:
    """Passages, their sources and a BM25 index over title + heading + text."""

    def __init__(self, data, normalize=str):
        self.sources = {s["id"]: s for s in data["sources"]}
        self.chunks = data["chunks"]
        self.terms = [Counter(words(normalize(f"{self.sources[c['doc']]['title']} {c['heading']} {c['text']}"))) for c in self.chunks]
        self.lengths = [sum(t.values()) for t in self.terms]
        self.average = sum(self.lengths)/max(1, len(self.lengths))
        df = Counter(w for t in self.terms for w in t)
        n = len(self.chunks)
        self.idf = {w: math.log(1 + (n - d + 0.5)/(d + 0.5)) for w, d in df.items()}

    def scores(self, question):
        query = set(words(question))
        out = []
        for terms, length in zip(self.terms, self.lengths):
            score = 0.0
            for w in query & terms.keys():
                tf = terms[w]
                score += self.idf[w]*tf*(K1 + 1)/(tf + K1*(1 - B + B*length/self.average))
            out.append(score)
        return out

    def coverage(self, question, i):
        """Share of the question's word weight (IDF) that passage i contains."""
        query = {w: self.idf.get(w, math.log(len(self.chunks) + 1)) for w in words(question)}
        total = sum(query.values())
        return sum(v for w, v in query.items() if w in self.terms[i])/total if total else 0.0

    def search(self, question, k=3, min_score=MIN_SCORE, min_coverage=MIN_COVERAGE, exclude_docs=()):
        """The k best passages, best first, as (chunk, score). A passage must score at least min_score and
        contain at least min_coverage of the question's word weight, so one rare word cannot match alone."""
        ranked = sorted(((s, i) for i, s in enumerate(self.scores(question))
                         if s >= min_score and self.chunks[i]["doc"] not in exclude_docs), reverse=True)
        ranked = [(s, i) for s, i in ranked if self.coverage(question, i) >= min_coverage]
        return [(self.chunks[i], s) for s, i in ranked[:k]]

    def source(self, chunk):
        return self.sources[chunk["doc"]]


@lru_cache(maxsize=1)
def load(path=CHUNKS):
    return Library(json.loads(Path(path).read_text(encoding="utf-8")))


def sources_block(library, chunks):
    """The context the model reads: numbered passages with their source titles."""
    lines = ["Sources:"]
    for n, chunk in enumerate(chunks, 1):
        heading = f" ({chunk['heading']})" if chunk["heading"] else ""
        source = library.source(chunk)
        location = f" — {source['jurisdiction']}" if source.get("jurisdiction") else ""
        lines.append(f"[{n}] {source['title']}{location}{heading}: {chunk['text']}")
    return "\n".join(lines)


def cited(answer):
    """The source numbers an answer cites, in order of first use."""
    return list(dict.fromkeys(int(n) for n in re.findall(r"\[(\d{1,2})\]", answer)))
