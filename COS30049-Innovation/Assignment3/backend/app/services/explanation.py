"""The plain-English explanation shown with a risk result.

This is the single place that writes the explanation text, so a later package (the chatbot) can replace the
template by changing only ``build_explanation``. The template follows the spirit of Assignment 2's ``context()``
(risk level, score, review threshold, factors) but reads as sentences for the analyst.

Rules the wording keeps:

* a flag means "review this", never "this is fraud";
* nothing says or suggests that a person did something wrong;
* one or two sentences;
* history that was not available is mentioned, because it limits what the score can reflect.
"""

from __future__ import annotations

import numpy as np


def format_number(value: float) -> str:
    """Format a plain number with about three significant digits (0.0131, 0.91, 51.2, 1,234, 0.000021).

    Never scientific notation: "2.1e-05" is not something an analyst should have to decode.
    """
    if value == 0:
        return "0"
    if abs(value) < 0.001:
        return np.format_float_positional(float(f"{value:.2g}"), trim="-")
    if abs(value) >= 100:
        return f"{value:,.0f}"
    if abs(value) >= 1:
        return f"{value:.1f}"
    return np.format_float_positional(float(f"{value:.3g}"), trim="-")


def format_score(value: float, score_kind: str) -> str:
    """Format a model score or threshold for people to read.

    A probability score (between 0 and 1) is written as a percentage with two decimals: 0.9263 -> "92.63%",
    and a tiny score such as 6.0e-36 -> "0.00%". Other kinds of score (a KMeans distance, an Isolation Forest
    anomaly score) are not shares of anything, so they stay plain numbers.
    """
    if score_kind == "probability":
        return f"{value * 100:.2f}%"
    return format_number(value)


def label_phrase(label: str) -> str:
    """Make a factor label read inside a sentence.

    Form labels are names of fields as the analyst sees them ("Amount", "Hour of day", "Kept the session alive"),
    and not all of them are nouns, so they are quoted instead of given an article: ``"Amount"``. The IEEE-CIS
    column names are written as phrases that start in lower case ("payment amount", "input V258") and read
    naturally after "the".
    """
    return f"the {label}" if label[:1].islower() else f'"{label}"'


def _join(items: list[str]) -> str:
    """'a', 'a and b', 'a, b and c'."""
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


def _sentence(text: str) -> str:
    """Start a sentence with a capital letter."""
    return text[:1].upper() + text[1:]


def build_explanation(*, risk_level: str, score: float, threshold: float, flagged: bool, factors: list[dict],
                      history_missing: bool, entity_label: str | None,
                      score_kind: str = "probability") -> dict[str, str]:
    """Write the explanation of one result as ``{"text": ..., "source": "template"}``.

    ``factors`` are the dictionaries from ``factors.top_factors`` (strongest first). ``history_missing`` is true
    when the dataset has history but none was available; ``entity_label`` names the entity ("account", "card",
    "customer") for that remark. ``score_kind`` decides how the score is written (see ``format_score``).
    """
    score_text, threshold_text = format_score(score, score_kind), format_score(threshold, score_kind)
    if flagged:
        first = (f"{risk_level.capitalize()} risk: the score {score_text} is at or above the review threshold "
                 f"{threshold_text}, so this payment is flagged for review.")
    else:
        first = (f"{risk_level.capitalize()} risk: the score {score_text} is below the review threshold "
                 f"{threshold_text}, so this payment is not flagged.")

    # Second sentence: what moved the score, and the missing-history remark when it applies. Factors are grouped
    # by direction so the sentence reads "A and B raised the score, while C lowered it".
    raised = [label_phrase(f["label"]) for f in factors if f["direction"] == "raised"]
    lowered = [label_phrase(f["label"]) for f in factors if f["direction"] == "lowered"]
    clauses = []
    if raised:
        clauses.append(f"{_join(raised)} raised the score")
    if lowered:
        clauses.append(f"{_join(lowered)} lowered {'it' if raised else 'the score'}")
    influence = ", while ".join(clauses)
    note = (f"no earlier payments were available for this {entity_label}, so its history was not used"
            if history_missing and entity_label else "")
    if influence and note:
        second = f"{_sentence(influence)}, and {note}."
    elif influence:
        second = f"{_sentence(influence)}."
    elif note:
        second = f"{_sentence(note)}."
    else:
        second = ""
    return {"text": f"{first} {second}".strip(), "source": "template"}
