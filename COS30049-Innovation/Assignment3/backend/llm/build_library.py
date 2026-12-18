"""Download the documents in library/sources.json and cut them into short passages (library/chunks.json).

The chatbot searches these passages and cites them, so only documents we may redistribute are kept:
US federal works, OWASP (CC BY-SA 4.0), MITRE ATT&CK (its terms of use) and arXiv papers whose arXiv
licence is CC BY, CC BY-SA or CC0 and whose title matches the one we expect.
Downloads are cached in library/.cache/, so a second run works offline. Needs pypdf (requirements-train.txt).

    python build_library.py
"""
import argparse
import datetime
import html
import io
import json
import re
import sys
import urllib.request
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
LIBRARY = ROOT/"library"
CHUNK_WORDS = 120
MIN_WORDS = 30
# Section headings whose text is not worth citing.
SKIP_HEADING = re.compile(r"\b(references|bibliography|acknowledg|table of contents|contents|index|glossary|acronyms|"
                          r"change log|errata|patent|authority|abstract of changes)\b", re.I)
CC_LICENCE = re.compile(r"creativecommons\.org/(licenses/(by|by-sa)/[\d.]+|publicdomain/zero)", re.I)


def fetch(url):
    """Bytes of a URL, cached on disk."""
    cache = LIBRARY/".cache"/re.sub(r"[^\w.-]", "_", url)[-150:]
    if cache.exists():
        return cache.read_bytes()
    request = urllib.request.Request(url, headers={"User-Agent": "FraudLens-library-builder/1.0"})
    with urllib.request.urlopen(request, timeout=120) as response:
        data = response.read()
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_bytes(data)
    return data


def norm(text):
    return re.sub(r"\s+", " ", text).strip()


# ----------------------------------------------------------------------------- turning a document into sections
HEADING = re.compile(r"^(?:(?:\d+(?:\.\d+){0,3}\.?|[A-Z]\.\d+(?:\.\d+)*\.?|Appendix [A-Z][.:]?)\s+([A-Z][^.]{2,90})"
                     r"|(REFERENCES|References|BIBLIOGRAPHY|Bibliography))$")
# The source's own citation marks ("[5]", "[3, 7]", "[12-14]") would clash with the [n] the model writes.
OWN_CITATION = re.compile(r"\s?\[\s*\d+(?:\s*[,–-]\s*\d+)*\s*\]")
# Signs of a reference list; a passage with many of them is not worth citing.
# Control and task codes ("SA-4", "RS.MA-01", "T0203", "PO.2") mark mapping tables, which read badly as answers.
CODE_TOKEN = re.compile(r"\b[A-Z]{1,6}[.-]?[A-Z]{0,3}-?\d[\w().-]*")
REFERENCE_SIGN = re.compile(r"\(\d{4}\)|\b(?:19|20)\d\d\.|et al\.|arXiv|doi|\bpp\.|\bVol\.|Proceedings|IEEE|ACM", re.I)


def pdf_sections(data):
    """(heading, text) pairs from a PDF. Running headers and footers (lines on many pages) are dropped."""
    from pypdf import PdfReader
    pages = [page.extract_text() or "" for page in PdfReader(io.BytesIO(data)).pages]
    counts = {}
    for page in pages:
        for line in set(x.strip() for x in page.splitlines()):
            counts[line] = counts.get(line, 0) + 1
    repeated = {line for line, n in counts.items() if len(pages) > 5 and n >= 0.3*len(pages)}
    sections, heading, lines = [], "", []
    for page in pages:
        for line in page.splitlines():
            line = line.strip()
            if not line or line in repeated or re.fullmatch(r"[\divxlc\s]+", line) or re.search(r"\.{4,}|…{2,}", line):
                continue
            match = HEADING.match(line)
            if match and len(line.split()) <= 12:
                sections.append((heading, " ".join(lines)))
                heading, lines = (match.group(1) or match.group(2)).strip(), []
            else:
                lines.append(line)
    sections.append((heading, " ".join(lines)))
    # Words split over a line end: "authenti- cation" -> "authentication". Some PDFs also split a capital off its
    # word ("P rofile"); "A" and "I" are left alone because they are words of their own.
    def mend(text):
        text = re.sub(r"(\w)- (\w)", r"\1\2", norm(text))
        return re.sub(r"\b([B-HJ-Z]) ([a-z]{2,})\b", r"\1\2", text)
    return [(mend(h), mend(t)) for h, t in sections]


class _HtmlText(HTMLParser):
    """Text of <main> (or <article>, or the whole body), split at h1-h4 headings."""
    SKIP = {"script", "style", "nav", "footer", "aside", "form", "noscript", "svg", "button"}

    def __init__(self):
        super().__init__()
        self.sections, self.heading, self.parts = [], "", []
        self.skip = 0
        self.in_main = 0
        self.in_heading = False
        self.saw_main = False

    def handle_starttag(self, tag, attrs):
        if tag in self.SKIP:
            self.skip += 1
        elif tag in ("main", "article"):
            self.in_main += 1
            self.saw_main = True
        elif tag in ("h1", "h2", "h3", "h4") and not self.skip:
            self.sections.append((self.heading, self.parts, self.in_main > 0))
            self.heading, self.parts, self.in_heading = "", [], True
        elif tag in ("p", "li", "br", "div", "td"):
            self.parts.append(" ")

    def handle_endtag(self, tag):
        if tag in self.SKIP:
            self.skip = max(0, self.skip - 1)
        elif tag in ("main", "article"):
            self.in_main = max(0, self.in_main - 1)
        elif tag in ("h1", "h2", "h3", "h4"):
            self.in_heading = False

    def handle_data(self, data):
        if self.skip:
            return
        if self.in_heading:
            self.heading += data
        else:
            self.parts.append(data)

    def result(self):
        self.sections.append((self.heading, self.parts, self.in_main > 0))
        keep = [s for s in self.sections if s[2]] if self.saw_main else self.sections
        return [(norm(h), norm("".join(p))) for h, p, _ in keep]


def html_sections(data):
    parser = _HtmlText()
    parser.feed(data.decode("utf-8", errors="replace"))
    return parser.result()


def markdown_sections(data):
    sections, heading, lines, fenced = [], "", [], False
    for line in data.decode("utf-8", errors="replace").splitlines():
        if line.lstrip().startswith("```"):
            fenced = not fenced
            continue
        if fenced:
            continue
        match = re.match(r"^#{1,4}\s+(.*)", line)
        if match:
            sections.append((heading, " ".join(lines)))
            heading, lines = clean_markup(match.group(1)), []
        else:
            lines.append(clean_markup(line.replace("|", " ")))
    sections.append((heading, " ".join(lines)))
    return [(h, norm(t)) for h, t in sections]


def clean_markup(text):
    """Strip Markdown and HTML markup, keeping the words."""
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", text)               # images
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)           # links -> their text
    text = re.sub(r"\(Citation: [^)]*\)", "", text)                # ATT&CK citations
    text = re.sub(r"<[^>]+>", "", text)
    text = re.sub(r"[*_`]{1,3}|^\s*[-+>]\s+|^\s*\d+\.\s+|^-{3,}$|^:?-{3,}:?$", " ", text)
    return html.unescape(text)


# ----------------------------------------------------------------------------- source types
def arxiv_document(source):
    """Check an arXiv paper's licence and title on its abstract page, then read its PDF."""
    page = fetch(source["url"]).decode("utf-8", errors="replace")
    title = re.search(r'<meta name="citation_title" content="([^"]+)"', page)
    licence = CC_LICENCE.search(page)
    simple = lambda s: re.sub(r"[^a-z0-9]", "", html.unescape(s).casefold())
    if not title or simple(source["title"]) not in simple(title.group(1)):
        raise ValueError(f"title on arXiv is {title.group(1) if title else 'missing'!r}")
    if not licence:
        raise ValueError("not under CC BY, CC BY-SA or CC0 on arXiv")
    source["licence"] = "https://" + licence.group(0)
    sections = pdf_sections(fetch(source["url"].replace("/abs/", "/pdf/")))
    # Everything from the reference list on is citations, not text.
    for i, (heading, _) in enumerate(sections):
        if re.fullmatch(r"(references|bibliography)", heading.strip(), re.I):
            return sections[:i]
    return sections


def attack_documents(bundle_url, wanted):
    """One document per ATT&CK technique, from the official STIX bundle."""
    bundle = json.loads(fetch(bundle_url))
    found = {}
    for item in bundle["objects"]:
        if item.get("type") != "attack-pattern" or item.get("revoked") or item.get("x_mitre_deprecated"):
            continue
        ref = next((r for r in item.get("external_references", []) if r.get("source_name") == "mitre-attack"), None)
        if ref and ref.get("external_id") in wanted:
            found[ref["external_id"]] = (item, ref)
    docs = []
    for tid in wanted:
        if tid not in found:
            print(f"  skipped ATT&CK {tid}: not in the bundle", file=sys.stderr)
            continue
        item, ref = found[tid]
        source = dict(id=f"attack-{tid.lower()}", kind="guide", format="attack", publisher="MITRE ATT&CK",
                      year=int(item.get("modified", "2024")[:4]), title=f"MITRE ATT&CK {tid}: {item['name']}",
                      url=ref["url"], licence="© The MITRE Corporation. Reproduced and distributed with the "
                                              "permission of The MITRE Corporation (ATT&CK terms of use).")
        text = " ".join(clean_markup(line) for line in item.get("description", "").splitlines())
        docs.append((source, [(item["name"], norm(text))]))
    return docs


# ----------------------------------------------------------------------------- passages
SENTENCE = re.compile(r"(?<=[.!?])\s+(?=[A-Z(\"'])")


def chunks(doc_id, sections):
    """Passages of about CHUNK_WORDS words that do not cross a section heading."""
    out = []
    for heading, text in sections:
        heading = re.sub(r"^(?:\d+(?:\.\d+)*\.?|[A-Z]\.\d+(?:\.\d+)*\.?)\s+", "", heading)  # "6.5 Usability" -> "Usability"
        if not text or SKIP_HEADING.search(heading):
            continue
        current = []
        for sentence in SENTENCE.split(OWN_CITATION.sub("", text)):
            current.append(sentence)
            if sum(len(s.split()) for s in current) >= CHUNK_WORDS:
                out.append((heading, " ".join(current)))
                current = []
        if current:
            tail = " ".join(current)
            if len(tail.split()) < MIN_WORDS and out and out[-1][0] == heading:
                out[-1] = (heading, out[-1][1] + " " + tail)
            else:
                out.append((heading, tail))
    good = [(h, t) for h, t in out if len(t.split()) >= MIN_WORDS
            and sum(c.isalpha() for c in t) >= 0.6*len(t) and len(REFERENCE_SIGN.findall(t)) < 4
            and len(CODE_TOKEN.findall(t)) <= 0.05*len(t.split())
            and not re.search(r"[\U0001D400-\U0001D7FF]", t)  # maths letters from PDF formulas read as garble
            and not re.search(r"(?:\b[A-Z] ){6,}", t)]  # cover-page lettering such as "C O M P U T E R"
    return [dict(id=f"{doc_id}#{i}", doc=doc_id, heading=h, text=t) for i, (h, t) in enumerate(good)]


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--sources", type=Path, default=LIBRARY/"sources.json")
    parser.add_argument("--out", type=Path, default=LIBRARY/"chunks.json")
    args = parser.parse_args()
    spec = json.loads(args.sources.read_text(encoding="utf-8"))
    readers = dict(pdf=pdf_sections, html=html_sections, markdown=markdown_sections)
    documents, failed = [], {}
    for source in spec["sources"]:
        source = dict(source)
        try:
            sections = arxiv_document(source) if source["format"] == "arxiv" else readers[source["format"]](fetch(source["url"]))
            documents.append((source, sections))
        except Exception as error:  # one bad source must not stop the build; it is reported instead
            failed[source["id"]] = f"{type(error).__name__}: {error}"
    try:
        documents += attack_documents(spec["attack_bundle"], spec["attack_techniques"])
    except Exception as error:
        failed["attack"] = f"{type(error).__name__}: {error}"
    sources, passages = [], []
    for source, sections in documents:
        made = chunks(source["id"], sections)
        if not made:
            failed[source["id"]] = "no usable text"
            continue
        record = {k: source[k] for k in ("id", "kind", "publisher", "year", "title", "url", "licence")}
        record["url"] = source.get("page", source["url"])  # readers get the web page, not the raw download
        sources.append(record)
        passages += made
    assert len({p["id"] for p in passages}) == len(passages), "duplicate passage ids"
    out = dict(built=datetime.date.today().isoformat(), sources=sources, failed=failed, chunks=passages)
    args.out.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(sources)} documents, {len(passages)} passages -> {args.out}")
    for doc_id, reason in failed.items():
        print(f"  FAILED {doc_id}: {reason}")


if __name__ == "__main__":
    main()
