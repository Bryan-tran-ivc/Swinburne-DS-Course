"""Tests for `app/services/model_registry.py`: parity with Assignment 2, every model, extras and errors."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from app.services import data_pack, feature_builder as fb, model_registry as mr

ALL_DATASETS = ["ulb", "ieee_cis", "xente", "sparkov", "banksim", "baf"]
ML_DIR = Path(__file__).resolve().parents[1] / "ml"
BENCHMARK = ["logistic_regression", "random_forest", "xgboost", "lightgbm", "kmeans", "isolation_forest"]


@pytest.fixture(autouse=True)
def free_models():
    """Drop the cached models after each test: the Random Forests are large and the machine has little memory."""
    yield
    mr.unload_all()


def sample_tables(key: str) -> dict[str, pd.DataFrame]:
    """All 60 sample payments of a dataset as model tables (built through the feature builder, no changes)."""
    return fb.build_tables_many(key, [{"fields": {}, "base": s} for s in data_pack.samples(key)])


def stored_tables(key: str) -> dict[str, pd.DataFrame]:
    """The same 60 payments read straight from the pack's CSV files with Assignment 2's typed reader."""
    from utils.tables import read_csv_typed
    tables = {}
    for name, info in data_pack.schema(key)["tables"].items():
        suffix = "" if name == "benchmark" else f"__{name}"
        frame = read_csv_typed(data_pack.DATA_DIR / "samples" / f"{key}{suffix}.csv", info["dtypes"])
        tables[name] = frame[info["columns"]]
    return tables


# ----------------------------------------------------------------------------- parity with Assignment 2
@pytest.mark.parametrize("key", ALL_DATASETS)
def test_final_model_scores_equal_predict_py_on_sample_inputs(key):
    """Scores on Assignment 2's evaluation/sample_inputs equal predict.py's load_scorer to 1e-9."""
    from training_model.predict import load_scorer, read_input
    score_fn, threshold, info = load_scorer(key)
    rows = read_input(ML_DIR / "evaluation" / "sample_inputs" / f"{key}.csv", info["table"])
    table = "optimized" if info["table"].endswith("_optimized") else "benchmark"
    final = data_pack.dataset(key)["final_model"]
    ours = mr.score(key, final, {table: rows})
    np.testing.assert_allclose(ours, score_fn(rows), rtol=0, atol=1e-9)
    assert len(ours) == 50
    assert mr.threshold(key, final) == pytest.approx(float(threshold), abs=1e-12)


@pytest.mark.parametrize("key", ALL_DATASETS)
def test_benchmark_models_equal_predict_py_on_sample_rows(key):
    """All six benchmark models also match load_scorer(dataset, model) on the sample payments."""
    from training_model.predict import load_scorer
    tables = stored_tables(key)
    for model_key in BENCHMARK:
        score_fn, threshold, _ = load_scorer(key, model_key)
        np.testing.assert_allclose(mr.score(key, model_key, tables), score_fn(tables["benchmark"]), rtol=0, atol=1e-9)
        assert mr.threshold(key, model_key) == pytest.approx(float(threshold), abs=1e-12)


def test_ieee_blend_members_match_predict_py_member_scoring():
    """The blend's members use the thresholds saved in the checkpoint, and the blend is their mean."""
    tables = stored_tables("ieee_cis")
    parts = [mr.score("ieee_cis", k, tables) for k in ("blend_xgboost", "blend_lightgbm", "blend_catboost")]
    np.testing.assert_allclose(mr.score("ieee_cis", "boosted_blend", tables), np.mean(parts, axis=0), atol=1e-12)
    thresholds = {m["key"]: m["threshold"] for m in mr.models("ieee_cis")}
    assert thresholds["blend_xgboost"] != thresholds["boosted_blend"]


# ----------------------------------------------------------------------------- every model, every sample
@pytest.mark.parametrize("key", ALL_DATASETS)
def test_every_model_scores_every_sample(key):
    tables = sample_tables(key)
    scores = mr.score_all(key, tables)
    classifiers = {m["key"] for m in mr.models(key) if m["family"] != "regression"}
    assert set(scores) == classifiers
    for model_key, values in scores.items():
        assert values.shape == (60,) and values.dtype == np.float64, model_key
        assert np.isfinite(values).all(), model_key
        if next(m for m in mr.models(key) if m["key"] == model_key)["score_kind"] == "probability":
            assert ((values >= 0) & (values <= 1)).all(), model_key


@pytest.mark.parametrize("key", ALL_DATASETS)
def test_sample_through_build_tables_scores_like_its_stored_rows(key):
    """A sample built with no changed fields gives the same scores as the rows read from the CSV."""
    built, stored = mr.score_all(key, sample_tables(key)), mr.score_all(key, stored_tables(key))
    for model_key in stored:
        # The frames are identical (test_ml_feature_builder checks that exactly). Random Forests add the trees'
        # votes in a thread-dependent order, so repeated runs differ by about 1e-16.
        np.testing.assert_allclose(built[model_key], stored[model_key], rtol=0, atol=1e-12, err_msg=model_key)


@pytest.mark.parametrize("key", ["xente", "sparkov", "banksim", "baf", "ulb"])
def test_scores_after_the_round_trip_stay_close(key):
    """Inputs -> tables reproduces the stored row closely enough that the final model's score barely moves."""
    final = data_pack.dataset(key)["final_model"]
    payments = [p for p in data_pack.samples(key)
                if key not in ("ulb", "sparkov", "banksim") or fb.inputs_from_tables(key, p["tables"])["amount"] > 0]
    rows = [{"fields": {k: v for k, v in fb.inputs_from_tables(key, p["tables"]).items() if v is not None}}
            for p in payments]
    rebuilt = mr.score(key, final, fb.build_tables_many(key, rows))
    stored = mr.score(key, final, fb.build_tables_many(key, [{"fields": {}, "base": p} for p in payments]))
    np.testing.assert_allclose(rebuilt, stored, atol=1e-4)


# ----------------------------------------------------------------------------- validation scores in the pack
@pytest.mark.parametrize("key", ["xente", "ulb"])
def test_pack_validation_scores_match_a_fresh_scoring(key):
    """The stored validation arrays are what the registry computes: re-score the validation rows of ULB/Xente."""
    from utils.tables import read_csv_typed
    import json
    scores = data_pack.validation_scores(key)
    tables = {}
    for name, info in data_pack.schema(key)["tables"].items():
        meta = json.loads((ML_DIR / "preprocessed_df" / info["source_table"] / "meta.json").read_text())
        source = Path(__file__).resolve().parents[3] / "Assignment2" / "FraudLens-ML" / "preprocessed_df" / info["source_table"]
        if not (source / "val.csv").exists():
            pytest.skip("Assignment 2's validation CSV files are not next to this project")
        tables[name] = read_csv_typed(source / "val.csv", meta["dtypes"])
    for model_key in ("xgboost", "kmeans", data_pack.dataset(key)["final_model"]):
        fresh = mr.score(key, model_key, tables)
        # Not bit-exact: the pack was built with several OpenMP threads, and the server runs with
        # OMP_NUM_THREADS=1 on macOS, which sums the trees in another order (differences of about 1e-10).
        np.testing.assert_allclose(scores[model_key], fresh.astype("float32"), rtol=1e-6, atol=1e-9)


# ----------------------------------------------------------------------------- extras
@pytest.mark.parametrize("key", ["xente", "sparkov", "banksim"])
def test_expected_amount_is_money(key):
    tables = sample_tables(key)
    expected = mr.expected_amount(key, tables)
    assert expected.shape == (60,) and (expected > 0).all()
    # same as the regressor's expm1 of the expected log amount, checked against Assignment 2's file
    import joblib
    saved = joblib.load(mr.CHECKPOINT_DIR / key / "rf_regressor_expected_amount.joblib")
    frame = tables["benchmark"][saved["num_cols"] + saved["cat_cols"]]
    np.testing.assert_allclose(expected, np.expm1(saved["model"].predict(frame)), rtol=1e-12)
    assert np.median(expected) < 1e7  # a plausible size in the dataset's currency


@pytest.mark.parametrize("key", ["ulb", "ieee_cis", "baf"])
def test_expected_amount_is_none_without_a_regressor(key):
    assert mr.expected_amount(key, sample_tables(key)) is None


def test_amount_gap_model_uses_the_regressor_gap():
    """xgboost_with_amount_gap = XGBoost on the benchmark columns plus (actual - expected) log amount."""
    import joblib
    key = "sparkov"
    tables = sample_tables(key)
    saved = joblib.load(mr.CHECKPOINT_DIR / key / "xgboost_with_amount_gap.joblib")
    reg = joblib.load(mr.CHECKPOINT_DIR / key / "rf_regressor_expected_amount.joblib")
    frame = tables["benchmark"]
    gap = frame[reg["target"]].to_numpy(dtype="float64") - reg["model"].predict(frame[reg["num_cols"] + reg["cat_cols"]])
    expected = saved["model"].score(frame.assign(amount_gap=gap)[saved["num_cols"] + saved["cat_cols"]])
    np.testing.assert_allclose(mr.score(key, "xgboost_with_amount_gap", tables), expected, atol=1e-12)
    # and the gap matters: a payment 100 times larger gets a higher score
    bigger = fb.build_tables(key, {"amount": 12000.0}, base=data_pack.sample(key, 1))
    smaller = fb.build_tables(key, {}, base=data_pack.sample(key, 1))
    assert mr.score(key, "xgboost_with_amount_gap", bigger)[0] != mr.score(key, "xgboost_with_amount_gap", smaller)[0]


@pytest.mark.parametrize("key", ALL_DATASETS)
def test_cluster_group_is_the_nearest_centre_numbered_from_one(key):
    """Group = KMeans centre index + 1, exactly as Assignment 2's cluster_profiles.csv numbers them."""
    tables = sample_tables(key)
    groups = mr.cluster_group(key, tables)
    k = len(data_pack.cluster_profiles()[key])
    assert groups.shape == (60,) and groups.min() >= 1 and groups.max() <= k
    saved = mr.load_checkpoint(f"{key}/kmeans.joblib")
    model = saved["model"]
    features = np.asarray(model.prep.transform(tables["benchmark"][saved["num_cols"] + saved["cat_cols"]]),
                          dtype=np.float32)
    np.testing.assert_array_equal(groups, model.est.km_.predict(features) + 1)  # cluster_analysis.py uses predict()
    assert model.est.km_.n_clusters == k


# ----------------------------------------------------------------------------- risk level and catalogue
def test_risk_level_boundaries():
    m = next(x for x in mr.models("xente") if x["key"] == "tuned_random_forest")
    thr, high = m["threshold"], m["high_threshold"]
    assert mr.risk_level("xente", "tuned_random_forest", thr - 1e-9) == "low"
    assert mr.risk_level("xente", "tuned_random_forest", thr) == "medium"   # at the threshold: flagged
    assert mr.risk_level("xente", "tuned_random_forest", high - 1e-9) == "medium"
    assert mr.risk_level("xente", "tuned_random_forest", high) == "high"
    assert mr.risk_level("xente", "tuned_random_forest", 1.0) == "high"
    # distance scores use the midpoint to the largest validation score
    km = next(x for x in mr.models("xente") if x["key"] == "kmeans")
    assert mr.risk_level("xente", "kmeans", km["threshold"] + 1) == "medium"
    assert mr.risk_level("xente", "kmeans", km["max_validation_score"]) == "high"


def test_risk_level_matches_assignment_2_for_probability_scores():
    from training_model.export_risk_results import risk_level as a2_risk_level
    for key in ("ulb", "sparkov"):
        m = next(x for x in mr.models(key) if x["key"] == "xgboost")
        for s in (0.0, m["threshold"] - 0.01, m["threshold"], (m["threshold"] + 1) / 2, 0.999):
            assert mr.risk_level(key, "xgboost", s) == a2_risk_level(s, m["threshold"])


def test_models_returns_catalogue_entries():
    entries = mr.models("xente")
    assert [m["key"] for m in entries][:2] == ["logistic_regression", "random_forest"]
    assert all({"key", "name", "family", "score_kind", "threshold", "metrics", "is_final"} <= set(m) for m in entries)


def test_models_are_loaded_lazily_and_cached():
    mr.unload_all()
    assert mr.loaded() == []
    tables = sample_tables("ulb")
    mr.score("ulb", "xgboost", tables)
    assert mr.loaded() == ["ulb/xgboost"]
    first = mr._scorer("ulb", "xgboost")
    mr.score("ulb", "xgboost", tables)
    assert mr._scorer("ulb", "xgboost") is first  # not loaded a second time


# ----------------------------------------------------------------------------- errors
def test_unknown_dataset_or_model_raises_key_error():
    tables = sample_tables("ulb")
    with pytest.raises(KeyError):
        mr.score("ulb", "no_such_model", tables)
    with pytest.raises(KeyError):
        mr.score("nope", "xgboost", tables)
    with pytest.raises(KeyError):
        mr.risk_level("ulb", "no_such_model", 0.5)
    with pytest.raises(KeyError):
        mr.score("xente", "expected_amount", sample_tables("xente"))  # a regressor has no fraud score


def test_missing_table_or_column_is_a_clear_error():
    tables = sample_tables("xente")
    with pytest.raises(KeyError, match="optimized"):
        mr.score("xente", "tuned_random_forest", {"benchmark": tables["benchmark"]})
    broken = tables["benchmark"].drop(columns=["hour"])
    with pytest.raises(KeyError, match="hour"):
        mr.score("xente", "xgboost", {"benchmark": broken})


def test_missing_model_file_raises_model_unavailable(monkeypatch, tmp_path):
    monkeypatch.setattr(mr, "CHECKPOINT_DIR", tmp_path)
    mr.unload_all()
    with pytest.raises(mr.ModelUnavailable, match="missing"):
        mr.score("ulb", "xgboost", sample_tables("ulb"))
