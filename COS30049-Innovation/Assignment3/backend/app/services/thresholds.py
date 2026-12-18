"""Threshold explorer: what would a different alert threshold have done on the validation payments?

Assignment 2 chose each model's threshold on the *validation* split. This module lets an analyst move the
threshold and see the counts, precision and recall at once. Rules it keeps:

* **Validation scores only.** Input is ``data_pack.validation_scores`` (the saved score of every validation
  payment). Test data and the predictions saved by the app are never read, so nothing here can leak the test set
  into a threshold choice, and nothing stored is ever changed.
* **Alert means ``score >= threshold``**, the rule Assignment 2 used. Scores are stored as float32, so the
  threshold is compared as a float32 as well; with float64 the count at a model's own threshold can differ by one
  from the catalogue, because that threshold is itself a float32 score.
* Works for every score kind: a higher probability, distance or anomaly score always means "more unusual".

Speed: the slider calls this on every move. Per model the scores are sorted once and cached; after that any
threshold costs two binary searches (``numpy.searchsorted``), far below the 100 ms target.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from typing import Any

import numpy as np

from app.errors import ApiError
from app.services import data_pack, feature_builder

CURVE_POINTS = 200            # most thresholds in the returned curve
HISTOGRAM_BINS = 40
_FLOAT32_MAX = float(np.finfo(np.float32).max)


# ----------------------------------------------------------------------------- pure functions
def to_score_type(threshold: float) -> np.float32:
    """Convert a threshold to the float32 scores are stored in; huge values become the largest float32."""
    return np.float32(min(max(float(threshold), -_FLOAT32_MAX), _FLOAT32_MAX))


def rates(tp: int, fp: int, fn: int, tn: int) -> dict[str, Any]:
    """Counts plus precision, recall and F1. A ratio with a zero denominator is 0.0 (never NaN)."""
    alerts = tp + fp
    precision = tp / alerts if alerts else 0.0
    recall = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) else 0.0
    return {"alerts": alerts, "tp": tp, "fp": fp, "fn": fn, "tn": tn, "precision": precision, "recall": recall,
            "f1": f1}


def confusion_at(scores: np.ndarray, labels: np.ndarray, threshold: float) -> dict[str, Any]:
    """Counts and rates of ``score >= threshold`` against the labels (1 = fraud). Direct and easy to check by hand.

    This is the reference definition; the cached explorer below gives the same numbers faster.
    """
    alert = np.asarray(scores) >= to_score_type(threshold)
    fraud = np.asarray(labels) == 1
    tp = int(np.sum(alert & fraud))
    fp = int(np.sum(alert & ~fraud))
    fn = int(np.sum(~alert & fraud))
    return rates(tp, fp, fn, int(len(fraud)) - tp - fp - fn)


# ----------------------------------------------------------------------------- one model's cached curve
@dataclass
class ModelCurve:
    """Everything about one model that does not depend on the chosen threshold (computed once, then cached)."""

    all_sorted: np.ndarray            # every validation score, ascending
    fraud_sorted: np.ndarray          # the scores of the fraud payments, ascending
    rows: int
    frauds: int
    curve: dict[str, list]
    histogram: dict[str, list]
    score_min: float
    score_max: float

    def at(self, threshold: float) -> dict[str, Any]:
        """Counts and rates at one threshold using two binary searches."""
        limit = to_score_type(threshold)
        alerts = self.rows - int(np.searchsorted(self.all_sorted, limit, side="left"))
        tp = self.frauds - int(np.searchsorted(self.fraud_sorted, limit, side="left"))
        return rates(tp, alerts - tp, self.frauds - tp, self.rows - alerts - (self.frauds - tp))


def _curve_thresholds(scores: np.ndarray, fraud_scores: np.ndarray) -> np.ndarray:
    """Up to ``CURVE_POINTS`` thresholds covering the useful range, as float32.

    Evenly spaced thresholds would waste almost every point on the empty middle of a skewed score. Instead:
    half come from quantiles of the fraud scores (so the region where recall changes is always covered) and half
    from quantiles of all scores whose levels bunch up towards the top, where the few alerts are.
    """
    half = CURVE_POINTS // 2
    parts = [np.quantile(scores, 1.0 - np.geomspace(1.0, 1.0 / len(scores), half))]
    if len(fraud_scores):
        parts.append(np.quantile(fraud_scores, np.linspace(0.0, 1.0, half)))
    chosen = np.unique(np.concatenate(parts).astype(np.float32))
    if len(chosen) > CURVE_POINTS:                               # ties can only shrink the list; this is a cap
        chosen = chosen[np.linspace(0, len(chosen) - 1, CURVE_POINTS).round().astype(int)]
    return chosen


def _histogram(scores: np.ndarray, is_fraud: np.ndarray) -> dict[str, list]:
    """Equal-width bins from the smallest score to a high quantile; larger scores go into the last bin.

    The top is the larger of the 99.9th percentile of all scores and the 99th of fraud scores: it keeps the
    bulk and the fraud visible without one extreme outlier (a distance score can be 20 times the typical one)
    squashing everything into the first bin.
    """
    low = float(scores.min())
    high = float(np.quantile(scores, 0.999))
    if is_fraud.any():
        high = max(high, float(np.quantile(scores[is_fraud], 0.99)))
    if high <= low:                                               # all scores equal: any width will do
        high = low + 1.0
    edges = np.linspace(low, high, HISTOGRAM_BINS + 1)
    index = np.clip(((scores.astype(np.float64) - low) / (high - low) * HISTOGRAM_BINS).astype(int), 0,
                    HISTOGRAM_BINS - 1)
    return {"bin_edges": [float(e) for e in edges],
            "legit": np.bincount(index[~is_fraud], minlength=HISTOGRAM_BINS).tolist(),
            "fraud": np.bincount(index[is_fraud], minlength=HISTOGRAM_BINS).tolist()}


def build_model_curve(scores: np.ndarray, labels: np.ndarray) -> ModelCurve:
    """Prepare the sorted scores, the curve and the histogram of one model from its validation scores."""
    scores = np.asarray(scores, dtype=np.float32)
    is_fraud = np.asarray(labels) == 1
    all_sorted = np.sort(scores)
    fraud_sorted = np.sort(scores[is_fraud])
    thresholds = _curve_thresholds(all_sorted, fraud_sorted)
    alerts = len(all_sorted) - np.searchsorted(all_sorted, thresholds, side="left")
    tp = len(fraud_sorted) - np.searchsorted(fraud_sorted, thresholds, side="left")
    precision = np.divide(tp, alerts, out=np.zeros(len(thresholds)), where=alerts > 0)
    recall = tp / len(fraud_sorted) if len(fraud_sorted) else np.zeros(len(thresholds))
    curve = {"thresholds": [float(t) for t in thresholds], "precision": [float(p) for p in precision],
             "recall": [float(r) for r in recall], "alerts": [int(a) for a in alerts]}
    return ModelCurve(all_sorted, fraud_sorted, int(len(scores)), int(is_fraud.sum()), curve,
                      _histogram(scores, is_fraud), float(all_sorted[0]), float(all_sorted[-1]))


@lru_cache(maxsize=64)
def _cached_curve(dataset: str, model_key: str) -> ModelCurve:
    """Build (once) the curve of one model from the data pack's validation scores."""
    arrays = data_pack.validation_scores(dataset)
    return build_model_curve(arrays[model_key], arrays["label"])


def clear_cache() -> None:
    """Forget the cached curves (used by tests)."""
    _cached_curve.cache_clear()


# ----------------------------------------------------------------------------- the endpoint's function
def explore(dataset: str, model: str | None = None, threshold: float | None = None) -> dict[str, Any]:
    """The explorer answer for one model: counts at the chosen and the default threshold, curve and histogram.

    ``model`` defaults to the dataset's final model and ``threshold`` to the model's own. Raises ``KeyError``
    (404) for an unknown dataset, ``ApiError`` 404 for an unknown model or one without validation scores, and
    ``InputError`` (422) for the regressor or a threshold that is not a finite number.
    """
    entry = data_pack.dataset(dataset)
    key = model or entry["final_model"]
    models = {m["key"]: m for m in entry["models"]}
    if key not in models:
        raise ApiError(404, "not_found", f"dataset '{dataset}' has no model '{key}'")
    chosen = models[key]
    if chosen["family"] == "regression" or chosen.get("threshold") is None:
        raise feature_builder.InputError([{"field": "model", "message": "This model predicts an amount and has no "
                                                                         "alert threshold. Choose a classifier, "
                                                                         "clustering or anomaly model."}])
    if threshold is not None and not np.isfinite(threshold):
        raise feature_builder.InputError([{"field": "threshold", "message": "Enter a finite number."}])
    if key not in data_pack.validation_scores(dataset):
        raise ApiError(404, "not_found", f"There are no validation scores for model '{key}' of dataset '{dataset}'.")

    model_curve = _cached_curve(dataset, key)
    default = float(chosen["threshold"])
    used = default if threshold is None else float(threshold)
    return {
        "dataset": dataset, "model": key, "model_name": chosen["name"], "score_kind": chosen["score_kind"],
        "default_threshold": default, "threshold": used,
        "at_threshold": model_curve.at(used), "at_default": model_curve.at(default),
        "curve": model_curve.curve, "histogram": model_curve.histogram,
        "score_range": {"min": model_curve.score_min, "max": model_curve.score_max},
        "validation_rows": model_curve.rows, "validation_frauds": model_curve.frauds,
    }
