"""Tests for ``services/explanation.py``: wording rules and number formatting (no model needed)."""

from __future__ import annotations

import re

import pytest

from app.services import explanation

FACTORS = [{"field": "amount", "label": "Amount", "direction": "raised", "delta": 0.6},
           {"field": "hour", "label": "Hour of day", "direction": "lowered", "delta": -0.2}]


def build(**overrides) -> dict:
    values = {"risk_level": "high", "score": 0.91, "threshold": 0.5824, "flagged": True, "factors": FACTORS,
              "history_missing": False, "entity_label": "account"}
    values.update(overrides)
    return explanation.build_explanation(**values)


def test_flagged_text_says_review_and_names_the_factors():
    result = build()
    assert result["source"] == "template"
    assert result["text"] == ("High risk: the score 91.00% is at or above the review threshold 58.24%, so this payment "
                              'is flagged for review. "Amount" raised the score, while "Hour of day" lowered it.')


def test_not_flagged_text():
    text = build(risk_level="low", score=0.01, threshold=0.5, flagged=False, factors=[])["text"]
    assert text == "Low risk: the score 1.00% is below the review threshold 50.00%, so this payment is not flagged."


def test_missing_history_is_mentioned_with_and_without_factors():
    with_factors = build(history_missing=True)["text"]
    assert with_factors.endswith("and no earlier payments were available for this account, so its history was "
                                 "not used.")
    alone = build(history_missing=True, factors=[], entity_label="card")["text"]
    assert alone.endswith("No earlier payments were available for this card, so its history was not used.")
    assert "history" not in build(history_missing=False)["text"]


@pytest.mark.parametrize("flagged,level", [(True, "high"), (True, "medium"), (False, "low")])
def test_wording_rules_hold(flagged, level):
    for history_missing in (True, False):
        text = build(flagged=flagged, risk_level=level, history_missing=history_missing)["text"]
        lowered = text.lower()
        assert "fraud" not in lowered and "guilty" not in lowered and "criminal" not in lowered
        assert len(re.findall(r"[.!?](?:\s|$)", text)) <= 2  # one or two sentences
        assert flagged == ("review" in lowered and "not flagged" not in lowered)


def test_several_factors_in_one_direction_are_joined_readably():
    factors = [{"field": f, "label": label, "direction": "raised", "delta": 0.1}
               for f, label in (("a", "Amount"), ("b", "Product"), ("c", "V14"))]
    assert '"Amount", "Product" and "V14" raised the score.' in build(factors=factors)["text"]


@pytest.mark.parametrize("label,phrase", [("Amount", '"Amount"'), ("Kept the session alive", '"Kept the session alive"'),
                                          ("V14", '"V14"'), ("input V258", "the input V258"),
                                          ("payment amount", "the payment amount")])
def test_label_phrase(label, phrase):
    assert explanation.label_phrase(label) == phrase


@pytest.mark.parametrize("value,text", [(0.91, "0.91"), (0.0131, "0.0131"), (0.58236, "0.582"), (51.23, "51.2"),
                                        (1234.5, "1,234"), (1.0, "1.0"), (0.0, "0"),
                                        (0.0000212, "0.000021")])
def test_number_formatting(value, text):
    assert explanation.format_number(value) == text


@pytest.mark.parametrize("value,kind,text", [(0.9263, "probability", "92.63%"), (6.032e-36, "probability", "0.00%"),
                                             (1.0, "probability", "100.00%"), (0.58236, "probability", "58.24%"),
                                             (1.4298, "distance", "1.4"), (-0.0312, "anomaly", "-0.0312")])
def test_score_formatting(value, kind, text):
    assert explanation.format_score(value, kind) == text


def test_a_distance_score_is_not_written_as_a_percentage():
    text = build(score=51.23, threshold=42.7852, score_kind="distance")["text"]
    assert "51.2" in text and "42.8" in text and "%" not in text
