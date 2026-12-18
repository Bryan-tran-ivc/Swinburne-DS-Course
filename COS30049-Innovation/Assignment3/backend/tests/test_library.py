"""Tests of the source library search (``backend/llm/src/fraudlens_llm/library.py``) on a tiny made-up library,
plus one check that the committed ``library/chunks.json`` loads and finds obvious topics."""

from __future__ import annotations

from app.services.assistant import _ensure_llm_on_path

_ensure_llm_on_path()
from src.fraudlens_llm import library  # noqa: E402

DATA = {
    "sources": [
        {"id": "a", "title": "Phishing Guide", "url": "https://example.org/a", "publisher": "X", "year": 2024},
        {"id": "b", "title": "Password Storage", "url": "https://example.org/b", "publisher": "Y", "year": 2023},
        {"id": "c", "title": "Travel Notes", "url": "https://example.org/c", "publisher": "Z", "year": 2020},
    ],
    "chunks": [
        {"id": "a#0", "doc": "a", "heading": "Spotting phishing",
         "text": "Phishing emails pretend to come from your bank and ask you to click a link and enter a password."},
        {"id": "b#0", "doc": "b", "heading": "Hashing",
         "text": "Store passwords with a slow salted hash such as Argon2id, never in plain text."},
        {"id": "c#0", "doc": "c", "heading": "Paris",
         "text": "Paris in spring is pleasant and the museums are busy. Bring an umbrella."},
    ],
}


def test_search_ranks_the_matching_passage_first():
    lib = library.Library(DATA)
    hits = lib.search("How do I spot a phishing email from my bank?", min_score=0.5)
    assert hits[0][0]["id"] == "a#0"
    assert lib.search("How should passwords be stored?", min_score=0.5)[0][0]["id"] == "b#0"


def test_a_single_rare_word_does_not_match_alone():
    lib = library.Library(DATA)
    # "paris" matches but "weather" does not, so coverage stays under the minimum
    assert lib.search("What is the weather in Paris today?", min_score=0.5) == []
    assert lib.search("hello", min_score=0) == []


def test_excluded_documents_are_skipped():
    lib = library.Library(DATA)
    hits = lib.search("phishing password bank", min_score=0.1, min_coverage=0.1, exclude_docs={"a"})
    assert all(chunk["doc"] != "a" for chunk, _ in hits)


def test_sources_block_numbers_passages_with_titles():
    lib = library.Library(DATA)
    block = library.sources_block(lib, DATA["chunks"][:2])
    assert block.splitlines()[0] == "Sources:"
    assert block.splitlines()[1].startswith("[1] Phishing Guide (Spotting phishing): Phishing emails")
    assert block.splitlines()[2].startswith("[2] Password Storage (Hashing): Store passwords")


def test_cited_reads_numbers_in_order_without_repeats():
    assert library.cited("Use MFA [2]. Phishing is common [1][2]. Not a citation: [x], [123].") == [2, 1]
    assert library.cited("No sources here.") == []


def test_the_committed_library_loads_and_finds_obvious_topics():
    lib = library.load()
    assert len(lib.chunks) > 1000 and all(c["doc"] in lib.sources for c in lib.chunks)
    assert lib.search("What is credential stuffing?")[0][0]["doc"].startswith("owasp")
    assert lib.search("What is zero trust architecture?")[0][0]["doc"] == "nist-sp800-207"
    assert lib.search("Who won the world cup?") == []


def test_serving_index_resolves_banking_confusers_and_licences():
    from src.fraudlens_llm.retrieval import load_serving
    lib = load_serving()
    assert lib.search("What is a debit card?")[0][0]["id"] == "rba-glossary#0"
    assert lib.search("My hotel held a deposit on my card. Why?")[0][0]["doc"] == "ftc-declines"
    assert lib.search("What is a direct debit?")[0][0]["doc"] == "ofgem-direct-debit"
    assert not lib.definition("Why was my debit card purchase declined?")
    assert not lib.definition("What is debit card fraud?")
    assert not lib.search("What was the IP address of my last login?")
    assert not any(s["publisher"] == "MITRE ATT&CK" for s in lib.sources.values())
