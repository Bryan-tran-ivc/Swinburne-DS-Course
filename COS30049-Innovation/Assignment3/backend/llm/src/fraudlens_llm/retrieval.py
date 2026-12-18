"""Serving index. The v2 training pipeline keeps its frozen BM25 corpus and vocabulary."""
import json
import re
import unicodedata
from functools import lru_cache

from .library import CHUNKS, Library, MIN_COVERAGE, MIN_SCORE, load, words

BANKING = CHUNKS.with_name("consumer_banking.json")
APPROVED = re.compile(r"(?:US government work \(public domain in the US\)|US public domain \(agency-authored text\)|"
                      r"CC BY(?:-SA)? 4\.0|Open Government Licence v3\.0(?: \(UK National Cyber Security Centre\))?|"
                      r"https://creativecommons\.org/(?:licenses/by(?:-sa)?/[1-4]\.0|publicdomain/zero(?:/1\.0)?)/?)$")
ALIASES = (
    (r"\bauthoriz", "authoris"), (r"\bunauthoriz", "unauthoris"),
    (r"\b(?:checks|check)\b(?= (?:cleared|bounced|deposit))", "cheque"),
    (r"\b(?:rejected|refused|declined)\b", "decline"),
    (r"\b(?:overdrawn?|overdrawing|overdrafts)\b", "overdraft"),
    (r"\b(?:holds|held|blocking)\b", "hold"),
    (r"\b(?:tap[ -](?:to[ -]pay|and[ -]go))\b", "contactless"),
    (r"\bapp (?=(?:scam|fraud))", "authorised push payment "),
    (r"\b(?:two[ -]factor authentication|multi[ -]?factor authentication|2fa)\b", "mfa"),
    (r"\b(?:forwarded|forwarding)\b", "forward"),
    (r"\b(?:checks|cheques)\b", "cheque"),
    (r"\b(?:sending|sent)\b", "send"),
    (r"\b(?:ransom note|ransom demand)\b", "ransomware"),
    (r"\b(?:data leak|data breach|security breach)\b", "data breach"),
    (r"\b(?:junk mail|junk folder|spam folder)\b", "spam"),
    (r"\b(?:sign[ -]?in|log[ -]?in)\b", "login"),
    (r"\b(?:backups|back up|back ups)\b", "backup"),
)
LOW_VALUE = re.compile(r"^(?:scope|references|bibliography|table of contents|dataset description|navigation)$", re.I)
DEFINITION = re.compile(r"(?:(?:please )?(?:what (?:is|are)|what's|define|explain) (?:an? |the )?|what does (?:an? |the )?(.+) mean$)")
REGIONS = {"United States": r"\b(?:the us|us (?:bank|card|credit|debit|account)|usa|united states|american)\b",
           "United Kingdom": r"\b(?:uk|united kingdom|british)\b",
           "Australia": r"\b(?:australia|australian)\b"}
# Consumer intents with known confusers in research abstracts and dataset descriptions.
# Match evidence of BOTH the instrument and the event for broad terms like "card".
CONCEPTS = {
    "hold": (r"\b(?:hotel|rental|card|merchant)\b", r"\b(?:hold|block|deposit|reserve)\b"),
    "decline": (r"\b(?:card|checkout|payment)\b", r"\bdecline\b"),
    "pending": (r"\b(?:card|purchase|debit|transaction|balance)\b", r"\b(?:pending|posted|settlement)\b"),
    "mule": (r"\b(?:money|funds|cheque|job|recruiter)\b", r"\b(?:mule|forward|pass on)\b"),
}


def normalize(text):
    text = unicodedata.normalize("NFKC", text).casefold().replace("’", "'").replace("-", " ")
    for pattern, replacement in ALIASES:
        text = re.sub(pattern, replacement, text)
    return " ".join(text.split())


def question_terms(question):
    return set(words(normalize(question)))


def intent_text(text):
    """Remove a leading locale for intent detection, keeping it for source selection."""
    return re.sub(r"^in (?:the )?(?:us|usa|united states|uk|united kingdom|australia)[, ]+", "", text)


def concepts(text):
    return {name for name, patterns in CONCEPTS.items() if all(re.search(p, text) for p in patterns)}


def outside_banking(question):
    """Recognise an educational banking question even when a result is selected."""
    text = normalize(question)
    if re.search(r"\b(?:result|score|risky|risk|flagged|factor|prediction|threshold)\b", text):
        return False
    return bool(concepts(text) or re.search(
        r"\b(?:credit card|debit card|direct debit|standing order|chargeback|overdraft|money mule|"
        r"contactless|impersonation scam|safe account|authorised push payment)\b", text))


def compares_cards(question):
    text = normalize(question)
    return bool(re.search(r"\bdebit\b", text) and re.search(r"\bcredit\b", text) and re.search(
        r"\b(?:versus|vs|compare|compared|instead|difference|different|or)\b", text))


def account_limit(question):
    """Requests for private records or precise individual pricing need account access."""
    text = normalize(question)
    if (re.search(r"\b(?:ip address|login location)\b", text) and re.search(r"\b(?:my|last night|yesterday)\b", text)
            and re.search(r"\b(?:what (?:was|is)|show me|tell me|give me)\b", text)):
        return "I cannot see your account's sign-in history. Check the account provider's recent activity or security log for that login."
    if (re.search(r"\b(?:fee|charge)\b", text) and re.search(r"\b(?:my bank|my account)\b", text)
            and re.search(r"\b(?:exact|exactly|to the cent|how much)\b", text)):
        return "I cannot see your account terms. Your bank's fee schedule or account agreement gives the amount for your account."
    return None


class ServingLibrary(Library):
    def __init__(self, data):
        super().__init__(data, normalize=normalize)
        self.by_id = {chunk["id"]: chunk for chunk in self.chunks}
        self.glossary = {}
        self.phrases = []
        self.body_terms = []
        self.region = []
        self.concepts = []
        for chunk in self.chunks:
            heading = normalize(chunk["heading"])
            body = normalize(chunk["text"])
            self.phrases.append(" " + re.sub(r"[^\w]+", " ", heading + " " + body).strip() + " ")
            self.body_terms.append(set(words(heading + " " + body)))
            self.region.append(self.source(chunk).get("jurisdiction"))
            self.concepts.append(concepts(heading + " " + body) if self.region[-1] else set())
            for term in chunk.get("terms", ()):
                self.glossary[normalize(term)] = chunk

    def definition(self, question):
        text = normalize(question).strip(" .!?")
        match = DEFINITION.match(text)
        if match:
            text = match.group(1) or text[match.end():]
        return self.glossary.get(text) or self.glossary.get(text.removesuffix("s"))

    def search(self, question, k=3):
        if k < 1:
            return []
        if account_limit(question):
            return []
        direct = self.definition(question)
        if direct:
            return [(direct, 100.0)]
        if compares_cards(question) and not re.search(r"\b(?:dispute|chargeback|fraud|fee|declin|hold|reward|protection)", question, re.I):
            return [(self.glossary[term], 100.0) for term in ("debit card", "credit card")][:k]
        text = normalize(question)
        query = question_terms(question)
        if not query:
            return []
        region = next((name for name, pattern in REGIONS.items() if re.search(pattern, text)), None)
        intents = concepts(text)
        asking_definition = DEFINITION.match(intent_text(text))
        consumer_question = outside_banking(question)
        # Do not let contractions or unrecognised filler dominate a long scenario.
        weights = {w: self.idf.get(w, 5.0) for w in query}
        total = sum(weights.values())
        tokens = re.findall(r"[a-z0-9]+", text)
        pairs = {" " + a + " " + b + " " for a, b in zip(tokens, tokens[1:])
                 if words(a) and words(b)}
        ranked = []
        for i, raw in enumerate(self.scores(text)):
            chunk = self.chunks[i]
            if region and self.region[i] and self.region[i] != region:
                continue
            if consumer_question and not self.region[i] and self.source(chunk)["kind"] == "paper":
                # Fraud-model papers often name a payment instrument only to describe a dataset.
                if re.search(r"\b(?:dataset|scope|benchmark)\b", chunk["heading"], re.I):
                    continue
            common = query & self.body_terms[i]
            if not common:
                continue
            coverage = sum(weights[w] for w in common) / total
            pair_hits = sum(pair in self.phrases[i] for pair in pairs)
            topic_match = bool(intents & self.concepts[i])
            matched_terms = [term for term in chunk.get("terms", ())
                             if re.search(r"\b" + re.escape(normalize(term)) + r"\b", text)]
            # The name of an instrument alone cannot answer an event or account question.
            if matched_terms and not intents and not asking_definition:
                other = query.difference(*(question_terms(term) for term in matched_terms))
                if other and not other.intersection(common):
                    continue
            # Allow a long question to match a specific phrase plus independent detail.
            required = 0.32 if len(query) >= 4 and pair_hits and len(common) >= 3 else MIN_COVERAGE
            if topic_match or (matched_terms and asking_definition):
                required = 0.15
            if coverage < required:
                continue
            bonus = sum(weights[w] for w in common) / len(query)
            score = raw + 3 * pair_hits + bonus + 18 * topic_match + 8 * bool(matched_terms)
            if LOW_VALUE.fullmatch(chunk["heading"].strip()):
                score *= 0.35
            if score >= MIN_SCORE:
                ranked.append((score, i))
        best, seen = [], set()
        for score, i in sorted(ranked, reverse=True):
            signature = self.chunks[i]["text"].casefold().strip()
            if signature not in seen and all(
                len(self.body_terms[i] & self.body_terms[j]) < 0.88 * len(self.body_terms[i] | self.body_terms[j])
                for _, j in best
            ):
                best.append((score, i))
                seen.add(signature)
            if len(best) == k:
                break
        hits = [(self.chunks[i], score) for score, i in best]
        # Keep strong historical cyber matches when the vocabulary changes (e.g. MFA).
        # Fill empty slots with newly matched passages, ignoring duplicate text.
        if not consumer_question and re.search(
            r"\b(?:mfa|phishing|ransomware|malware|password|credential|breach|passkey|backup|login)\b", text
        ):
            original = [(c, s) for c, s in load().search(question, k=k) if c["id"] in self.by_id]
            unique = {}
            for chunk, score in original + hits:
                unique.setdefault(chunk["text"].casefold().strip(), (chunk, score))
            return list(unique.values())[:k]
        return hits


@lru_cache(maxsize=1)
def load_serving():
    data = json.loads(CHUNKS.read_text(encoding="utf-8"))
    supplement = json.loads(BANKING.read_text(encoding="utf-8"))
    sources = [s for s in data["sources"] + supplement["sources"] if APPROVED.fullmatch(s["licence"])]
    allowed = {s["id"] for s in sources}
    return ServingLibrary({"sources": sources, "chunks": [c for c in data["chunks"] + supplement["chunks"]
                                                          if c["doc"] in allowed]})
