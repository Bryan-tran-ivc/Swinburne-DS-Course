"""Tests for ``GET /api/thresholds/{dataset}``."""

from __future__ import annotations

import math
import statistics
import time

import numpy as np
import pytest

from api_support import client, error_of, isolated_db, record  # noqa: F401  (client, isolated_db are fixtures)
from app import db
from app.services import data_pack

RESPONSE_KEYS = {"dataset", "model", "model_name", "score_kind", "default_threshold", "threshold", "at_threshold",
                 "at_default", "curve", "histogram", "score_range", "validation_rows", "validation_frauds"}
COUNT_KEYS = {"alerts", "tp", "fp", "fn", "tn", "precision", "recall", "f1"}


def scorers(dataset: str) -> list[dict]:
    """The catalogue entries of a dataset that have a threshold."""
    return [m for m in data_pack.dataset(dataset)["models"] if m.get("threshold") is not None]


# ----------------------------------------------------------------------------- success
def test_default_call_describes_the_final_model(client):
    response = client.get("/api/thresholds/xente")
    assert response.status_code == 200
    body = response.json()
    assert set(body) == RESPONSE_KEYS
    assert body["dataset"] == "xente" and body["model"] == "tuned_random_forest"
    assert body["model_name"] == "Tuned Random Forest" and body["score_kind"] == "probability"
    assert set(body["at_threshold"]) == COUNT_KEYS == set(body["at_default"])
    assert body["threshold"] == body["default_threshold"]
    facts = data_pack.dataset("xente")["facts"]
    assert body["validation_rows"] == facts["validation_rows"]
    assert body["validation_frauds"] == facts["validation_frauds"]
    counts = body["at_default"]
    assert counts["tp"] + counts["fp"] == counts["alerts"]
    assert counts["tp"] + counts["fn"] == body["validation_frauds"]
    assert sum(counts[k] for k in ("tp", "fp", "fn", "tn")) == body["validation_rows"]


@pytest.mark.parametrize("dataset", ["xente", "ulb", "banksim"])
def test_alerts_at_the_default_threshold_reproduce_the_catalogue(client, dataset):
    """Every model, every score kind: alerts at the model's own threshold equal the count of scores at or above it
    and, where Assignment 2 logged it, the catalogue's validation alerts, tp, fp and precision/recall."""
    arrays = data_pack.validation_scores(dataset)
    for model in scorers(dataset):
        body = client.get(f"/api/thresholds/{dataset}", params={"model": model["key"]}).json()
        scores = arrays[model["key"]]
        at_default = body["at_default"]
        assert at_default["alerts"] == int((scores >= np.float32(model["threshold"])).sum()), model["key"]
        assert body["at_threshold"] == at_default
        logged = model["metrics"]["validation"]
        if logged.get("alerts") is not None:
            assert at_default["alerts"] == logged["alerts"], model["key"]
            assert (at_default["tp"], at_default["fp"], at_default["fn"], at_default["tn"]) == (
                logged["tp"], logged["fp"], logged["fn"], logged["tn"]), model["key"]
            assert at_default["precision"] == pytest.approx(logged["precision"], abs=1e-4)
            assert at_default["recall"] == pytest.approx(logged["recall"], abs=1e-4)


def test_chosen_threshold_changes_the_counts_but_not_the_default(client):
    base = client.get("/api/thresholds/xente", params={"model": "xgboost"}).json()
    low = client.get("/api/thresholds/xente", params={"model": "xgboost", "threshold": 0.0005}).json()
    assert low["threshold"] == 0.0005 and low["default_threshold"] == base["default_threshold"]
    assert low["at_default"] == base["at_default"]
    assert low["at_threshold"]["alerts"] > base["at_default"]["alerts"]
    assert low["at_threshold"]["recall"] >= base["at_default"]["recall"]
    scores = data_pack.validation_scores("xente")["xgboost"]
    assert low["at_threshold"]["alerts"] == int((scores >= np.float32(0.0005)).sum())


def test_thresholds_outside_the_score_range_are_valid(client):
    everything = client.get("/api/thresholds/xente", params={"model": "xgboost", "threshold": -5}).json()
    assert everything["at_threshold"]["alerts"] == everything["validation_rows"]
    assert everything["at_threshold"]["recall"] == 1.0
    nothing = client.get("/api/thresholds/xente", params={"model": "xgboost", "threshold": 1e30}).json()
    assert nothing["at_threshold"]["alerts"] == 0 and nothing["at_threshold"]["precision"] == 0.0


def test_curve_and_histogram_shape(client):
    for dataset, model in (("xente", "logistic_regression"), ("ulb", "kmeans"), ("banksim", "isolation_forest")):
        body = client.get(f"/api/thresholds/{dataset}", params={"model": model}).json()
        curve = body["curve"]
        n = len(curve["thresholds"])
        assert 2 <= n <= 200 and all(len(curve[k]) == n for k in ("precision", "recall", "alerts"))
        assert curve["thresholds"] == sorted(curve["thresholds"])
        assert body["score_range"]["min"] <= curve["thresholds"][0]
        histogram = body["histogram"]
        assert len(histogram["bin_edges"]) == len(histogram["legit"]) + 1 == len(histogram["fraud"]) + 1
        assert sum(histogram["fraud"]) == body["validation_frauds"]
        assert sum(histogram["legit"]) + sum(histogram["fraud"]) == body["validation_rows"]
        assert all(math.isfinite(v) for v in curve["thresholds"] + histogram["bin_edges"])


def test_every_model_of_every_small_dataset_answers(client):
    for dataset in ("xente", "ulb", "banksim"):
        for model in scorers(dataset):
            assert client.get(f"/api/thresholds/{dataset}", params={"model": model["key"]}).status_code == 200


def test_the_endpoint_changes_nothing_that_is_stored(client, isolated_db):
    db.insert_prediction(record(entity_id="THRESH-1"))
    before = db.list_predictions()[0]
    for threshold in (None, 0.1, 0.9):
        params = {"model": "xgboost"} | ({} if threshold is None else {"threshold": threshold})
        assert client.get("/api/thresholds/xente", params=params).status_code == 200
    assert db.list_predictions()[0] == before


def test_warm_requests_are_fast(client):
    client.get("/api/thresholds/xente", params={"model": "xgboost"})          # builds the cache
    durations = []
    for i in range(20):
        started = time.perf_counter()
        assert client.get("/api/thresholds/xente", params={"model": "xgboost", "threshold": 0.001 * (i + 1)}
                          ).status_code == 200
        durations.append(time.perf_counter() - started)
    assert statistics.median(durations) < 0.1, durations


# ----------------------------------------------------------------------------- errors
def test_unknown_dataset_and_model_are_404(client):
    assert error_of(client.get("/api/thresholds/nope"))["code"] == "not_found"
    response = client.get("/api/thresholds/xente", params={"model": "nope"})
    assert response.status_code == 404 and error_of(response)["code"] == "not_found"


def test_regressor_has_no_threshold(client):
    response = client.get("/api/thresholds/xente", params={"model": "expected_amount"})
    assert response.status_code == 422
    assert error_of(response)["fields"][0]["field"] == "model"


@pytest.mark.parametrize("bad", ["nan", "NaN", "inf", "-inf", "Infinity", "abc", "1,5"])
def test_a_threshold_that_is_not_a_finite_number_is_422(client, bad):
    response = client.get("/api/thresholds/xente", params={"threshold": bad})
    assert response.status_code == 422, response.text
    error = error_of(response)
    assert error["code"] == "validation_error" and error["fields"][0]["field"] == "threshold"
