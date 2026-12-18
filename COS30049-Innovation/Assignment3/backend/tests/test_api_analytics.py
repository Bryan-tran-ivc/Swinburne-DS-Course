"""Tests for ``GET /api/analytics/overview`` and ``GET /api/analytics/models``."""

from __future__ import annotations

import pytest

from api_support import XENTE, client, error_of, isolated_db, record, score_payment  # noqa: F401
from app import db
from app.services import data_pack

OVERVIEW_KEYS = {"dataset", "kpis", "timeseries", "by_category", "category_fields", "scatter", "score_histogram",
                 "by_risk_level"}


# ----------------------------------------------------------------------------- overview
def test_overview_on_an_empty_database_returns_zeros_not_an_error(client, isolated_db):
    response = client.get("/api/analytics/overview", params={"dataset": "xente"})
    assert response.status_code == 200
    body = response.json()
    assert set(body) == OVERVIEW_KEYS
    assert body["kpis"] == {"scored": 0, "flagged": 0, "flag_rate": 0.0, "unreviewed_high": 0,
                            "median_latency_ms": 0.0}
    assert body["timeseries"] == [] and body["scatter"] == []
    assert body["score_histogram"] == {"bin_edges": [], "counts": []}
    assert body["by_risk_level"] == {"low": 0, "medium": 0, "high": 0}
    assert body["by_category"]["field"] == "ProductCategory" and body["by_category"]["items"] == []


def test_overview_of_real_scored_payments(client, isolated_db):
    first = score_payment(client, "xente", XENTE, entity_id="OV-1")
    second = score_payment(client, "xente", {**XENTE, "amount": 20, "ProductCategory": "airtime"}, entity_id="OV-2")
    score_payment(client, "banksim", {"amount": 75.25, "weekday": 3, "age": "3", "gender": "M",
                                      "merchant": "M348934600", "category": "es_transportation"})
    body = client.get("/api/analytics/overview", params={"dataset": "xente"}).json()
    assert body["kpis"]["scored"] == 2                                 # banksim is a different dataset
    assert body["kpis"]["flagged"] == sum(p["flagged"] for p in (first, second))
    assert body["kpis"]["flag_rate"] == pytest.approx(body["kpis"]["flagged"] / 2)
    assert sum(body["by_risk_level"].values()) == 2
    assert sorted(p["id"] for p in body["scatter"]) == sorted([first["id"], second["id"]])
    point = next(p for p in body["scatter"] if p["id"] == first["id"])
    assert point["amount"] == 500000 and point["score_ratio"] == pytest.approx(first["score_ratio"])
    assert {c["value"] for c in body["by_category"]["items"]} == {"financial_services", "airtime"}
    assert sum(body["score_histogram"]["counts"]) == 2
    assert sum(t["scored"] for t in body["timeseries"]) == 2
    assert body["kpis"]["median_latency_ms"] > 0


def test_overview_filters_and_category_field(client, isolated_db):
    db.insert_prediction(record(created_at="2026-11-12T08:00:10Z", source="form",
                                inputs={"ProductCategory": "airtime", "ProviderId": "ProviderId_1"}))
    db.insert_prediction(record(created_at="2026-11-12T09:00:10Z", source="monitor",
                                inputs={"ProductCategory": "airtime", "ProviderId": "ProviderId_4"}))
    url = "/api/analytics/overview"
    assert client.get(url, params={"dataset": "xente", "source": "monitor"}).json()["kpis"]["scored"] == 1
    assert client.get(url, params={"dataset": "xente", "from": "2026-11-12T08:30:00Z"}).json()["kpis"]["scored"] == 1
    assert client.get(url, params={"dataset": "xente", "to": "2026-11-12T08:30:00+00:00"}
                      ).json()["kpis"]["scored"] == 1
    by_provider = client.get(url, params={"dataset": "xente", "category_field": "ProviderId"}).json()["by_category"]
    assert by_provider["field"] == "ProviderId" and len(by_provider["items"]) == 2


def test_overview_without_category_inputs_has_null_by_category(client, isolated_db):
    body = client.get("/api/analytics/overview", params={"dataset": "ulb"}).json()
    assert body["by_category"] is None and body["category_fields"] == []


def test_overview_errors(client):
    url = "/api/analytics/overview"
    assert client.get(url, params={"dataset": "nope"}).status_code == 404
    assert error_of(client.get(url, params={"dataset": "nope"}))["code"] == "not_found"
    missing = client.get(url)
    assert missing.status_code == 422 and error_of(missing)["fields"][0]["field"] == "dataset"
    bad_time = client.get(url, params={"dataset": "xente", "from": "yesterday"})
    assert bad_time.status_code == 422 and error_of(bad_time)["fields"][0]["field"] == "from"
    backwards = client.get(url, params={"dataset": "xente", "from": "2026-11-13T00:00:00Z",
                                        "to": "2026-11-12T00:00:00Z"})
    assert backwards.status_code == 422
    bad_field = client.get(url, params={"dataset": "xente", "category_field": "amount"})
    assert bad_field.status_code == 422 and error_of(bad_field)["fields"][0]["field"] == "category_field"
    assert client.get(url, params={"dataset": "xente", "source": "fax"}).status_code == 422


# ----------------------------------------------------------------------------- models
def test_models_of_one_dataset(client):
    response = client.get("/api/analytics/models", params={"dataset": "xente"})
    assert response.status_code == 200
    body = response.json()
    assert body["dataset"] == "xente" and body["dataset_name"] == "Xente mobile money"
    entry = data_pack.dataset("xente")
    assert len(body["models"]) == len(entry["models"])
    first = body["models"][0]
    assert first["key"] == "tuned_random_forest" and first["is_final"] is True
    assert set(first) == {"key", "name", "family", "is_final", "score_kind", "threshold", "description",
                          "validation", "test"}
    assert {"precision", "recall", "f1", "pr_auc"} <= set(first["test"])
    assert first["validation"]["f1"] is None                           # not logged by Assignment 2: null, not 0
    catalogue = {m["key"]: m for m in entry["models"]}
    for model in body["models"]:
        assert model["test"] == catalogue[model["key"]]["metrics"]["test"]
        assert model["threshold"] == catalogue[model["key"]].get("threshold")
    regressor = next(m for m in body["models"] if m["family"] == "regression")
    assert regressor["key"] == "expected_amount" and regressor["threshold"] is None
    assert {"mae_amount", "r2_log"} <= set(regressor["test"])
    assert {m["family"] for m in body["models"]} == {"classification", "clustering", "anomaly", "regression"}


def test_models_of_every_dataset_when_dataset_is_omitted(client):
    body = client.get("/api/analytics/models").json()
    keys = [d["dataset"] for d in body["datasets"]]
    assert sorted(keys) == sorted(data_pack.catalog()["datasets"]) and len(keys) == 6
    assert keys[:3] == ["ulb", "ieee_cis", "xente"]                    # real datasets first
    for dataset in body["datasets"]:
        assert dataset["models"][0]["is_final"] is True
        assert all("f1" in m["test"] for m in dataset["models"] if m["family"] != "regression")


def test_models_unknown_dataset_is_404(client):
    response = client.get("/api/analytics/models", params={"dataset": "nope"})
    assert response.status_code == 404 and error_of(response)["code"] == "not_found"


# ----------------------------------------------------------------------------- scatter category (package FX)
def test_scatter_points_carry_the_value_of_the_chosen_category_field(client, isolated_db):
    db.insert_prediction(record(inputs={"ProductCategory": "airtime", "ProviderId": "ProviderId_1"}))
    db.insert_prediction(record(inputs={"ProductCategory": "tv", "ProviderId": "ProviderId_4"}))
    db.insert_prediction(record(inputs={"ProviderId": "ProviderId_4"}))                # no ProductCategory saved
    url = "/api/analytics/overview"
    default = client.get(url, params={"dataset": "xente"}).json()
    assert [p["category"] for p in default["scatter"]] == ["airtime", "tv", None]
    by_provider = client.get(url, params={"dataset": "xente", "category_field": "ProviderId"}).json()
    assert [p["category"] for p in by_provider["scatter"]] == ["ProviderId_1", "ProviderId_4", "ProviderId_4"]
    # The value is the same text that by_category.items[].value uses, so the page can match them directly.
    assert {p["category"] for p in default["scatter"]} - {None} == {c["value"] for c in default["by_category"]["items"]}


def test_scatter_category_is_null_for_a_dataset_without_category_inputs(client, isolated_db):
    db.insert_prediction(record(dataset="ulb", inputs={"V1": 0.5}))
    point = client.get("/api/analytics/overview", params={"dataset": "ulb"}).json()["scatter"][0]
    assert "category" in point and point["category"] is None
