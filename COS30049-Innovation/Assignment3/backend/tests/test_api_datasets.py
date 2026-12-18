"""Tests for the dataset endpoints: catalogue, schema, samples."""

from __future__ import annotations

from api_support import client, error_of  # noqa: F401  (client is a fixture)
from app.services import data_pack, feature_builder


def test_datasets_lists_all_six_with_real_ones_first(client):
    response = client.get("/api/datasets")
    assert response.status_code == 200
    datasets = response.json()["datasets"]
    assert [d["key"] for d in datasets] == ["ulb", "ieee_cis", "xente", "sparkov", "banksim", "baf"]
    assert [d["kind"] for d in datasets] == ["real"] * 3 + ["synthetic"] * 3
    xente = next(d for d in datasets if d["key"] == "xente")
    assert xente["final_model"] == "tuned_random_forest"
    final = [m for m in xente["models"] if m["is_final"]]
    assert [m["key"] for m in final] == ["tuned_random_forest"]
    assert final[0]["threshold"] > 0 and final[0]["high_threshold"] > final[0]["threshold"]
    assert "validation" in final[0]["metrics"]


def test_datasets_includes_the_regressor_without_threshold(client):
    xente = next(d for d in client.get("/api/datasets").json()["datasets"] if d["key"] == "xente")
    regressor = next(m for m in xente["models"] if m["key"] == "expected_amount")
    assert regressor["family"] == "regression" and regressor["threshold"] is None


def test_schema_returns_fields_and_entity_label(client):
    body = client.get("/api/datasets/xente/schema").json()
    assert body["dataset"] == "xente"
    assert body["input_mode"] == "form"
    assert body["entity_label"] == "account"
    names = [f["name"] for f in body["fields"]]
    assert names[:3] == ["amount", "hour", "weekday"] and "acct_prev_mean_amt" in names
    amount = body["fields"][0]
    assert amount["required"] is True and amount["group"] == "main" and amount["type"] == "number"
    assert "typical" not in body  # the typical rows stay on the server


def test_schema_of_sample_only_dataset_has_no_fields(client):
    body = client.get("/api/datasets/ieee_cis/schema").json()
    assert body["input_mode"] == "sample" and body["fields"] == [] and body["entity_label"] is None


def test_schema_unknown_dataset_is_404(client):
    response = client.get("/api/datasets/nope/schema")
    assert response.status_code == 404
    assert error_of(response)["code"] == "not_found"


def test_samples_list_and_filter_by_label(client):
    everything = client.get("/api/datasets/xente/samples").json()["items"]
    assert len(everything) == 60
    first = everything[0]
    assert set(first) == {"sample_id", "actual_label", "summary"} and first["summary"]
    fraud = client.get("/api/datasets/xente/samples", params={"label": "fraud"}).json()["items"]
    assert len(fraud) == 20 and {s["actual_label"] for s in fraud} == {"fraud"}
    limited = client.get("/api/datasets/xente/samples", params={"label": "legit", "limit": 5}).json()["items"]
    assert len(limited) == 5


def test_samples_summary_of_a_dataset_without_amount_field_is_not_empty(client):
    for dataset in ("ieee_cis", "baf"):
        items = client.get(f"/api/datasets/{dataset}/samples", params={"limit": 3}).json()["items"]
        assert all(item["summary"] for item in items)


def test_samples_errors(client):
    assert client.get("/api/datasets/nope/samples").status_code == 404
    for params in ({"label": "maybe"}, {"limit": 0}, {"limit": 61}):
        response = client.get("/api/datasets/xente/samples", params=params)
        assert response.status_code == 422
        assert error_of(response)["code"] == "validation_error"
        assert error_of(response)["fields"][0]["field"] in ("label", "limit")


def test_sample_detail_returns_form_inputs(client):
    body = client.get("/api/datasets/xente/samples/1").json()
    expected = feature_builder.inputs_from_tables("xente", data_pack.sample("xente", 1)["tables"])
    assert body == {"sample_id": 1, "actual_label": data_pack.sample("xente", 1)["label"], "inputs": expected}


def test_sample_detail_errors(client):
    assert error_of(client.get("/api/datasets/xente/samples/9999"))["code"] == "not_found"
    assert client.get("/api/datasets/nope/samples/1").status_code == 404
    response = client.get("/api/datasets/xente/samples/0")
    assert response.status_code == 422
    assert error_of(response)["fields"][0] == {"field": "sample_id", "message": "Must be at least 1."}
