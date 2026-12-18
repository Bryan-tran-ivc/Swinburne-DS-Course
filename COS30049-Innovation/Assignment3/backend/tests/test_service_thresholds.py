"""Tests for ``services/thresholds.py``: the pure counting functions and the cached curve."""

from __future__ import annotations

import numpy as np
import pytest

from app.errors import ApiError
from app.services import data_pack, feature_builder, thresholds

# Five payments scored by a model; the last three are fraud.
SCORES = np.array([0.10, 0.40, 0.35, 0.80, 0.90], dtype=np.float32)
LABELS = np.array([0, 0, 1, 1, 1], dtype=np.int8)


# ----------------------------------------------------------------------------- hand-made arrays
def test_confusion_at_matches_a_hand_count():
    # Threshold 0.5 alerts on 0.80 and 0.90 (both fraud); the fraud scored 0.35 is missed.
    result = thresholds.confusion_at(SCORES, LABELS, 0.5)
    assert (result["alerts"], result["tp"], result["fp"], result["fn"], result["tn"]) == (2, 2, 0, 1, 2)
    assert result["precision"] == pytest.approx(1.0)
    assert result["recall"] == pytest.approx(2 / 3)
    assert result["f1"] == pytest.approx(0.8)


def test_a_score_equal_to_the_threshold_alerts():
    # The rule is "score >= threshold": the payment scored exactly 0.40 is included.
    result = thresholds.confusion_at(SCORES, LABELS, 0.40)
    assert result["alerts"] == 3 and result["tp"] == 2 and result["fp"] == 1
    assert result["precision"] == pytest.approx(2 / 3) and result["recall"] == pytest.approx(2 / 3)


def test_threshold_below_everything_alerts_on_all_and_above_everything_on_none():
    everything = thresholds.confusion_at(SCORES, LABELS, -1.0)
    assert everything["alerts"] == 5 and everything["tp"] == 3 and everything["fp"] == 2
    assert everything["precision"] == pytest.approx(0.6) and everything["recall"] == 1.0
    nothing = thresholds.confusion_at(SCORES, LABELS, 5.0)
    assert nothing["alerts"] == 0 and nothing["fn"] == 3 and nothing["tn"] == 2
    assert nothing["precision"] == 0.0 and nothing["recall"] == 0.0 and nothing["f1"] == 0.0   # no NaN


def test_no_fraud_at_all_gives_zero_recall_not_nan():
    result = thresholds.confusion_at(SCORES, np.zeros(5, dtype=np.int8), 0.5)
    assert result["tp"] == 0 and result["fp"] == 2 and result["recall"] == 0.0 and result["f1"] == 0.0


def test_rates_handles_zero_denominators():
    assert thresholds.rates(0, 0, 0, 10) == {"alerts": 0, "tp": 0, "fp": 0, "fn": 0, "tn": 10,
                                             "precision": 0.0, "recall": 0.0, "f1": 0.0}
    assert thresholds.rates(1, 1, 1, 0)["f1"] == pytest.approx(0.5)


def test_huge_thresholds_do_not_overflow():
    assert thresholds.confusion_at(SCORES, LABELS, 1e300)["alerts"] == 0
    assert thresholds.confusion_at(SCORES, LABELS, -1e300)["alerts"] == 5


# ----------------------------------------------------------------------------- the cached curve
def test_cached_curve_agrees_with_the_reference_function_everywhere():
    rng = np.random.default_rng(7)
    scores = rng.random(3000).astype(np.float32) ** 3          # skewed, like a fraud score
    labels = (rng.random(3000) < scores * 0.2).astype(np.int8)
    curve = thresholds.build_model_curve(scores, labels)
    for threshold in [-1.0, 0.0, 0.001, 0.05, 0.3, 0.5, 0.99, 1.0, 2.0, float(scores[10]), float(scores.max())]:
        assert curve.at(threshold) == thresholds.confusion_at(scores, labels, threshold)
    assert curve.rows == 3000 and curve.frauds == int(labels.sum())


def test_curve_has_at_most_200_ascending_points_with_consistent_values():
    rng = np.random.default_rng(1)
    scores = rng.random(50_000).astype(np.float32)
    labels = (rng.random(50_000) < 0.01).astype(np.int8)
    built = thresholds.build_model_curve(scores, labels).curve
    n = len(built["thresholds"])
    assert 2 <= n <= thresholds.CURVE_POINTS
    assert built["thresholds"] == sorted(built["thresholds"])
    assert all(len(built[k]) == n for k in ("precision", "recall", "alerts"))
    assert built["alerts"] == sorted(built["alerts"], reverse=True)       # raising the threshold never adds alerts
    assert built["recall"] == sorted(built["recall"], reverse=True)
    assert all(0 <= p <= 1 for p in built["precision"]) and all(0 <= r <= 1 for r in built["recall"])
    # A point of the curve equals the reference calculation at that threshold.
    middle = n // 2
    reference = thresholds.confusion_at(scores, labels, built["thresholds"][middle])
    assert built["alerts"][middle] == reference["alerts"]
    assert built["precision"][middle] == pytest.approx(reference["precision"])


def test_curve_keeps_detail_in_the_rare_fraud_region():
    # 1 fraud in 10,000 payments, all scored in the top 0.1%: an evenly spaced curve would miss it.
    rng = np.random.default_rng(3)
    scores = (rng.random(10_000) * 0.01).astype(np.float32)
    labels = np.zeros(10_000, dtype=np.int8)
    labels[:8] = 1
    scores[:8] = np.linspace(0.9, 0.99, 8)
    built = thresholds.build_model_curve(scores, labels).curve
    in_fraud_region = [t for t in built["thresholds"] if 0.89 < t <= 0.99]
    assert len(in_fraud_region) >= 6
    assert min(built["recall"]) <= 0.125 and max(built["recall"]) == 1.0   # full range of recall is covered


def test_degenerate_inputs_still_work():
    same = thresholds.build_model_curve(np.full(100, 0.5, dtype=np.float32), np.array([1] * 5 + [0] * 95))
    assert same.at(0.5)["alerts"] == 100 and same.at(0.6)["alerts"] == 0
    assert len(same.histogram["bin_edges"]) == thresholds.HISTOGRAM_BINS + 1
    no_fraud = thresholds.build_model_curve(np.linspace(0, 1, 100, dtype=np.float32), np.zeros(100, dtype=np.int8))
    assert no_fraud.frauds == 0 and set(no_fraud.curve["recall"]) == {0.0} and sum(no_fraud.histogram["fraud"]) == 0


def test_histogram_counts_every_payment_once_split_by_label():
    rng = np.random.default_rng(5)
    scores = (rng.random(2000) ** 4).astype(np.float32)
    scores[0] = 50.0                                            # one extreme outlier must not squash the rest
    labels = (rng.random(2000) < 0.05).astype(np.int8)
    histogram = thresholds.build_model_curve(scores, labels).histogram
    assert sum(histogram["legit"]) + sum(histogram["fraud"]) == 2000
    assert sum(histogram["fraud"]) == int(labels.sum())
    assert len(histogram["legit"]) == len(histogram["fraud"]) == thresholds.HISTOGRAM_BINS
    assert histogram["bin_edges"][-1] < 50.0 and histogram["legit"][-1] + histogram["fraud"][-1] >= 1


# ----------------------------------------------------------------------------- explore() on the data pack
def test_explore_defaults_to_the_final_model_and_its_threshold():
    result = thresholds.explore("xente")
    entry = data_pack.dataset("xente")
    final = next(m for m in entry["models"] if m["is_final"])
    assert result["model"] == final["key"] == "tuned_random_forest"
    assert result["threshold"] == result["default_threshold"] == final["threshold"]
    assert result["at_threshold"] == result["at_default"]


def test_explore_error_cases():
    with pytest.raises(KeyError):
        thresholds.explore("nope")
    with pytest.raises(ApiError) as unknown:
        thresholds.explore("xente", "nope")
    assert unknown.value.status == 404
    with pytest.raises(feature_builder.InputError) as regressor:
        thresholds.explore("xente", "expected_amount")
    assert regressor.value.errors[0]["field"] == "model"
    for bad in (float("nan"), float("inf"), float("-inf")):
        with pytest.raises(feature_builder.InputError) as error:
            thresholds.explore("xente", None, bad)
        assert error.value.errors[0]["field"] == "threshold"


def test_explore_is_cached_per_model():
    thresholds.clear_cache()
    thresholds.explore("banksim", "xgboost")
    first = thresholds._cached_curve.cache_info()
    thresholds.explore("banksim", "xgboost", 0.2)
    second = thresholds._cached_curve.cache_info()
    assert second.hits == first.hits + 1 and second.misses == first.misses
