"""Tests for the data pack (`backend/data/`) and its read-only access module `app/services/data_pack.py`."""

from __future__ import annotations

import hashlib
import json

import numpy as np
import pytest

from app.services import data_pack

DATASETS = ["ulb", "ieee_cis", "xente", "sparkov", "banksim", "baf"]
# models per dataset: six benchmark models for all, plus the extras below
EXTRA_MODELS = {
    "ieee_cis": {"boosted_blend", "blend_xgboost", "blend_lightgbm", "blend_catboost"},
    "xente": {"tuned_random_forest", "xgboost_with_amount_gap", "expected_amount"},
    "sparkov": {"xgboost_with_amount_gap", "expected_amount"},
    "banksim": {"xgboost_with_amount_gap", "expected_amount"},
}
BENCHMARK = {"logistic_regression", "random_forest", "xgboost", "lightgbm", "kmeans", "isolation_forest"}


def test_catalog_lists_the_six_datasets_and_every_model():
    catalog = data_pack.catalog()
    assert list(catalog["datasets"]) == DATASETS
    total = 0
    for key in DATASETS:
        keys = {m["key"] for m in catalog["datasets"][key]["models"]}
        assert keys == BENCHMARK | EXTRA_MODELS.get(key, set()), key
        total += len(keys)
    assert total == 47  # the work plan counts 47 Assignment 2 models (36 + 4 + 1 + 3 + 3)


def test_final_models_follow_the_design():
    expected = {"ulb": "xgboost", "ieee_cis": "boosted_blend", "xente": "tuned_random_forest",
                "sparkov": "xgboost", "banksim": "xgboost", "baf": "xgboost"}
    for key, final in expected.items():
        entry = data_pack.dataset(key)
        assert entry["final_model"] == final
        assert [m["key"] for m in entry["models"] if m["is_final"]] == [final]


def test_thresholds_and_high_thresholds_are_consistent():
    for key in DATASETS:
        for m in data_pack.dataset(key)["models"]:
            if m["family"] == "regression":
                assert m["threshold"] is None
                continue
            assert m["high_threshold"] >= m["threshold"]
            if m["score_kind"] == "probability":
                # high = threshold + (1 - threshold) / 2
                assert m["high_threshold"] == pytest.approx(m["threshold"] + (1 - m["threshold"]) / 2)
            else:
                assert m["high_threshold"] == pytest.approx((m["threshold"] + m["max_validation_score"]) / 2)


def test_final_model_metrics_match_assignment_2_final_models_csv():
    """The catalogue copies Assignment 2's logged test numbers; spot-check the three real final models."""
    f1 = {key: next(m for m in data_pack.dataset(key)["models"] if m["is_final"])["metrics"]["test"]["f1"]
          for key in ("ulb", "ieee_cis", "xente")}
    assert f1["ulb"] == pytest.approx(0.8201, abs=1e-4)
    assert f1["ieee_cis"] == pytest.approx(0.5357, abs=1e-4)
    assert f1["xente"] == pytest.approx(0.8421, abs=1e-4)


def test_unknown_dataset_raises_key_error():
    with pytest.raises(KeyError):
        data_pack.dataset("nope")
    with pytest.raises(KeyError):
        data_pack.schema("nope")
    with pytest.raises(KeyError):
        data_pack.samples("nope")


@pytest.mark.parametrize("key", DATASETS)
def test_samples_are_60_payments_with_20_frauds(key):
    samples = data_pack.samples(key)
    assert [s["sample_id"] for s in samples] == list(range(1, 61))
    assert {s["label"] for s in samples} <= {"fraud", "legit"}
    expected_tables = {"benchmark", "optimized"} if key in ("ieee_cis", "xente") else {"benchmark"}
    assert set(samples[0]["tables"]) == expected_tables
    assert data_pack.sample(key, 7)["sample_id"] == 7
    with pytest.raises(KeyError):
        data_pack.sample(key, 61)


@pytest.mark.parametrize("key", DATASETS)
def test_sample_split_is_20_fraud_and_40_legit(key):
    labels = [s["label"] for s in data_pack.samples(key)]
    assert labels.count("fraud") == 20 and labels.count("legit") == 40


@pytest.mark.parametrize("key", DATASETS)
def test_replay_is_3000_payments_in_row_order(key):
    replay = data_pack.replay(key)
    facts = data_pack.dataset(key)
    assert len(replay) == 3000
    rows = [r["row"] for r in replay]
    assert rows == sorted(rows) and len(set(rows)) == 3000  # time order, no payment twice
    frauds = sum(r["label"] == "fraud" for r in replay)
    assert frauds == facts["replay"]["fraud_rows"] == min(150, facts["facts"]["test_frauds"])


@pytest.mark.parametrize("key", DATASETS)
def test_validation_scores_cover_the_whole_validation_split(key):
    scores = data_pack.validation_scores(key)
    facts = data_pack.dataset(key)["facts"]
    assert len(scores["label"]) == facts["validation_rows"]
    assert int(scores["label"].sum()) == facts["validation_frauds"]
    classifiers = {m["key"] for m in data_pack.dataset(key)["models"] if m["family"] != "regression"}
    assert set(scores) == classifiers | {"label"}
    for name in classifiers:
        assert scores[name].dtype == np.float32 and len(scores[name]) == len(scores["label"])
        assert np.isfinite(scores[name]).all()
        assert not scores[name].flags.writeable  # shared between callers, so read-only


def test_cached_results_cannot_be_changed_by_callers():
    first = data_pack.catalog()
    first["datasets"]["ulb"]["name"] = "changed"
    assert data_pack.catalog()["datasets"]["ulb"]["name"] == "ULB card payments"


@pytest.mark.parametrize("key", DATASETS)
def test_schema_fields_have_the_documented_shape(key):
    schema = data_pack.schema(key)
    if key == "ieee_cis":
        assert schema["fields"] == []  # sample only
    for field in schema["fields"]:
        assert {"name", "label", "type", "group", "required", "min", "max", "unit", "options", "default",
                "help"} <= set(field)
        assert field["type"] in ("number", "integer", "category", "boolean")
        assert field["group"] in ("main", "history", "advanced")
        if field["type"] == "category":
            assert field["options"] and field["default"] in field["options"]
        if field["group"] == "history":
            assert field["default"] is None  # a pre-filled history would hide the server's own history
    for table, info in schema["tables"].items():
        assert list(info["dtypes"])[:-1] == info["columns"] and "_label" in info["dtypes"]
        assert list(schema["typical"][table]) == info["columns"]


def test_cluster_profiles_are_numbered_from_one():
    profiles = data_pack.cluster_profiles()
    assert [g["group"] for g in profiles["xente"]] == [1, 2, 3]
    assert len(profiles["sparkov"]) == 10 and len(profiles["baf"]) == 10


def test_manifest_hashes_match_the_files():
    manifest = data_pack.manifest()
    assert manifest["seed"] == 42 and manifest["source_commit"]
    for name in ("catalog.json", "schema/xente.json", "samples/xente.csv"):
        content = (data_pack.DATA_DIR / name).read_bytes()
        # The pack was built on Windows, so the JSON files were hashed with CRLF line endings, but git checks them
        # out with LF on macOS and Linux. Accept either form; the CSV files are byte-exact (-text in .gitattributes).
        lf = content.replace(b"\r\n", b"\n")
        digests = {hashlib.sha256(form).hexdigest() for form in (content, lf, lf.replace(b"\n", b"\r\n"))}
        assert manifest["files"][name]["sha256"] in digests, name
    # the catalogue must be valid JSON without NaN
    json.loads((data_pack.DATA_DIR / "catalog.json").read_text(encoding="utf-8"),
               parse_constant=lambda c: pytest.fail(f"{c} in catalog.json"))
