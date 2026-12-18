"""Tests for the prediction endpoints: score, compare, list, get, review and delete."""

from __future__ import annotations

import numpy as np
import pytest

from api_support import (BANKSIM, ULB, XENTE, client, error_of, isolated_db, record,  # noqa: F401  (fixtures)
                         score_payment)
from app import db
from app.services import data_pack, feature_builder, model_registry

PREDICTION_KEYS = {"id", "created_at", "source", "dataset", "dataset_name", "model", "score", "score_kind",
                   "threshold", "high_threshold", "score_ratio", "flagged", "risk_level", "factors", "explanation",
                   "extras", "inputs", "warnings", "history_source", "entity_id", "base_sample_id", "actual_label",
                   "batch_id", "review", "latency_ms", "created_by"}


# ----------------------------------------------------------------------------- POST /api/predictions
def test_typed_xente_payment_end_to_end(client):
    prediction = score_payment(client, "xente", XENTE, entity_id="E2E-1")
    assert set(prediction) == PREDICTION_KEYS
    assert prediction["dataset_name"] == "Xente mobile money" and prediction["source"] == "form"
    assert prediction["model"] == {"key": "tuned_random_forest", "name": "Tuned Random Forest",
                                   "family": "classification", "is_final": True}
    # The score equals what the service layer gives for the same payment.
    tables = feature_builder.build_tables("xente", XENTE)
    expected = float(model_registry.score("xente", "tuned_random_forest", tables)[0])
    assert prediction["score"] == pytest.approx(expected, abs=1e-9)
    entry = next(m for m in data_pack.dataset("xente")["models"] if m["key"] == "tuned_random_forest")
    assert prediction["threshold"] == entry["threshold"] and prediction["high_threshold"] == entry["high_threshold"]
    assert prediction["score_ratio"] == pytest.approx(prediction["score"] / entry["threshold"])
    assert prediction["flagged"] == (prediction["score"] >= entry["threshold"])
    assert prediction["risk_level"] == model_registry.risk_level("xente", "tuned_random_forest", prediction["score"])
    assert prediction["history_source"] == "none" and prediction["actual_label"] is None
    assert prediction["review"] == {"status": "new", "note": "", "reviewed_at": None, "reviewed_by": None}
    assert prediction["entity_id"] == "E2E-1" and prediction["batch_id"] is None
    assert prediction["inputs"]["amount"] == 500000 and prediction["inputs"]["hour"] == 14
    assert prediction["latency_ms"] >= 0
    assert prediction["explanation"]["source"] == "template" and "fraud" not in prediction["explanation"]["text"].lower()
    assert {"expected_amount", "cluster"} <= set(prediction["extras"])
    assert prediction["extras"]["expected_amount"]["currency"] == "UGX"
    assert prediction["extras"]["cluster"]["group"] >= 1
    # It was saved: the GET endpoint returns the identical object.
    assert client.get(f"/api/predictions/{prediction['id']}").json() == prediction


def test_post_with_explicit_model_and_other_datasets(client):
    xgb = score_payment(client, "xente", XENTE, model="xgboost")
    assert xgb["model"]["key"] == "xgboost" and xgb["model"]["is_final"] is False
    bank = score_payment(client, "banksim", BANKSIM)
    assert bank["model"]["key"] == "xgboost" and bank["history_source"] == "none"
    ulb = score_payment(client, "ulb", ULB)
    assert "expected_amount" not in ulb["extras"] and ulb["history_source"] == "none"
    assert ulb["explanation"]["text"] and "earlier payments" not in ulb["explanation"]["text"]


def test_out_of_range_value_gives_a_warning_not_an_error(client):
    prediction = score_payment(client, "xente", {**XENTE, "amount": 9_000_000})
    assert [w["field"] for w in prediction["warnings"]] == ["amount"]


def test_sample_scored_unchanged_reproduces_the_service_score_and_carries_the_label(client):
    sample = data_pack.sample("xente", 3)
    prediction = score_payment(client, "xente", {}, base_sample_id=3)
    tables = feature_builder.build_tables("xente", {}, base=sample)
    expected = float(model_registry.score("xente", "tuned_random_forest", tables)[0])
    assert prediction["score"] == pytest.approx(expected, abs=1e-9)
    assert prediction["actual_label"] == sample["label"] and prediction["base_sample_id"] == 3
    assert prediction["history_source"] == "sample"
    # Sending the sample's own values back changes nothing, so the label still applies.
    again = score_payment(client, "xente", {"hour": sample["tables"]["benchmark"]["hour"]}, base_sample_id=3)
    assert again["actual_label"] == sample["label"]


def test_changing_a_sample_field_hides_the_actual_label(client):
    sample = data_pack.sample("xente", 3)
    changed_hour = (int(sample["tables"]["benchmark"]["hour"]) + 5) % 24
    prediction = score_payment(client, "xente", {"hour": changed_hour}, base_sample_id=3)
    assert prediction["actual_label"] is None and prediction["base_sample_id"] == 3


def test_history_source_moves_from_none_to_server_for_the_same_entity(client):
    first = score_payment(client, "xente", XENTE, entity_id="HIST-1")
    assert first["history_source"] == "none"
    assert "no earlier payments were available for this account" in first["explanation"]["text"]
    second = score_payment(client, "xente", {**XENTE, "amount": 800}, entity_id="HIST-1")
    assert second["history_source"] == "server"
    assert second["inputs"]["acct_count_1D"] == 1
    assert second["inputs"]["acct_prev_mean_amt"] == pytest.approx(500000, rel=1e-6)
    assert "no earlier payments" not in second["explanation"]["text"]
    other = score_payment(client, "xente", XENTE, entity_id="HIST-OTHER")
    assert other["history_source"] == "none"  # history is per entity
    third = score_payment(client, "banksim", BANKSIM, entity_id="HIST-1")
    assert third["history_source"] == "none"  # and per dataset


def test_provided_history_wins_over_the_servers(client):
    score_payment(client, "xente", XENTE, entity_id="HIST-2")
    fields = {**XENTE, "acct_prev_mean_amt": 123.0, "acct_secs_since_prev": 77, "acct_count_1D": 9,
              "acct_amt_sum_1D": 4000}
    prediction = score_payment(client, "xente", fields, entity_id="HIST-2")
    assert prediction["history_source"] == "provided"
    assert prediction["inputs"]["acct_prev_mean_amt"] == 123.0 and prediction["inputs"]["acct_count_1D"] == 9


def test_factors_are_sorted_by_absolute_delta_and_at_most_three(client):
    prediction = score_payment(client, "xente", XENTE, entity_id="FACT-1")
    factors = prediction["factors"]
    assert 1 <= len(factors) <= 3
    deltas = [abs(f["delta"]) for f in factors]
    assert deltas == sorted(deltas, reverse=True) and min(deltas) > 1e-6
    for factor in factors:
        assert set(factor) == {"field", "label", "direction", "delta"}
        assert factor["direction"] == ("raised" if factor["delta"] > 0 else "lowered")
        assert factor["field"] in prediction["inputs"]
    assert "value" not in [f["field"] for f in factors]  # follows the amount, so it is not listed twice


def test_regressor_cannot_be_chosen_as_the_scoring_model(client):
    response = client.post("/api/predictions", json={"dataset": "xente", "model": "expected_amount",
                                                     "fields": XENTE})
    assert response.status_code == 422
    assert error_of(response)["fields"][0]["field"] == "model"


def test_post_errors(client):
    # 404: unknown dataset, model and sample
    assert error_of(client.post("/api/predictions", json={"dataset": "nope", "fields": {}}))["code"] == "not_found"
    missing_model = client.post("/api/predictions", json={"dataset": "xente", "model": "nope", "fields": XENTE})
    assert missing_model.status_code == 404 and error_of(missing_model)["code"] == "not_found"
    missing_sample = client.post("/api/predictions", json={"dataset": "xente", "base_sample_id": 999, "fields": {}})
    assert missing_sample.status_code == 404
    # 422: missing required fields (no base sample) and ieee_cis without a sample
    no_fields = client.post("/api/predictions", json={"dataset": "xente", "fields": {}})
    assert no_fields.status_code == 422 and len(error_of(no_fields)["fields"]) == 8
    ieee = client.post("/api/predictions", json={"dataset": "ieee_cis", "fields": {}})
    assert ieee.status_code == 422
    assert error_of(ieee)["fields"] == [{"field": "base_sample_id", "message":
                                         "IEEE-CIS payments can only be scored from a sample: choose a sample."}]
    # nothing was saved by the failed requests
    assert client.get("/api/predictions", params={"q": "nobody-uses-this-entity"}).json()["total"] == 0


def test_null_field_values_count_as_not_sent(client):
    prediction = score_payment(client, "xente", {**XENTE, "value": None, "acct_prev_mean_amt": None})
    assert prediction["history_source"] == "none"


# ----------------------------------------------------------------------------- POST /api/predictions/compare
def test_compare_scores_every_model_and_saves_nothing(client):
    before = client.get("/api/predictions", params={"dataset": "xente"}).json()["total"]
    response = client.post("/api/predictions/compare", json={"dataset": "xente", "fields": XENTE})
    assert response.status_code == 200
    body = response.json()
    keys = [r["model"]["key"] for r in body["results"]]
    expected_keys = [m["key"] for m in data_pack.dataset("xente")["models"] if m["family"] != "regression"]
    assert sorted(keys) == sorted(expected_keys) and keys[0] == "tuned_random_forest"
    assert "expected_amount" not in keys
    for result in body["results"]:
        assert set(result) == {"model", "score", "score_kind", "threshold", "score_ratio", "flagged", "risk_level"}
        assert result["score_ratio"] == pytest.approx(result["score"] / result["threshold"])
        assert result["flagged"] == (result["risk_level"] != "low")
    assert {"expected_amount", "cluster"} <= set(body["extras"]) and body["latency_ms"] >= 0
    assert body["warnings"] == [] and body["dataset"] == "xente"
    assert client.get("/api/predictions", params={"dataset": "xente"}).json()["total"] == before


def test_compare_errors(client):
    assert client.post("/api/predictions/compare", json={"dataset": "nope", "fields": {}}).status_code == 404
    assert client.post("/api/predictions/compare", json={"dataset": "xente", "fields": {}}).status_code == 422
    with_model = client.post("/api/predictions/compare", json={"dataset": "xente", "model": "xgboost",
                                                               "fields": XENTE})
    assert with_model.status_code == 422 and error_of(with_model)["fields"][0]["field"] == "model"
    bad = client.post("/api/predictions/compare", content="[", headers={"Content-Type": "application/json"})
    assert bad.status_code == 400


# ----------------------------------------------------------------------------- GET /api/predictions
def make_listing(client, tag: str) -> list[dict]:
    """Save three predictions of two datasets under entity IDs that start with ``tag`` and return them."""
    return [score_payment(client, "xente", XENTE, entity_id=f"{tag}-a"),
            score_payment(client, "xente", {**XENTE, "amount": 20}, entity_id=f"{tag}-b"),
            score_payment(client, "banksim", BANKSIM, entity_id=f"{tag}-c")]


def test_list_filters(client):
    saved = make_listing(client, "LF")
    page = client.get("/api/predictions", params={"q": "LF-"}).json()
    assert page["total"] == 3 and {i["id"] for i in page["items"]} == {p["id"] for p in saved}
    assert set(page) == {"items", "total", "page", "page_size"} and page["page"] == 1 and page["page_size"] == 25
    only_bank = client.get("/api/predictions", params={"q": "LF-", "dataset": "banksim"}).json()
    assert [i["dataset"] for i in only_bank["items"]] == ["banksim"]
    for level in ("low", "medium", "high"):
        items = client.get("/api/predictions", params={"q": "LF-", "risk_level": level}).json()["items"]
        assert [i["id"] for i in items] == [p["id"] for p in reversed(saved) if p["risk_level"] == level]
    flagged = client.get("/api/predictions", params={"q": "LF-", "flagged": "true"}).json()["items"]
    assert {i["id"] for i in flagged} == {p["id"] for p in saved if p["flagged"]}
    unflagged = client.get("/api/predictions", params={"q": "LF-", "flagged": "false"}).json()["items"]
    assert {i["id"] for i in unflagged} == {p["id"] for p in saved if not p["flagged"]}
    assert client.get("/api/predictions", params={"q": "LF-", "source": "batch"}).json()["total"] == 0
    assert client.get("/api/predictions", params={"q": "LF-", "source": "form"}).json()["total"] == 3
    assert client.get("/api/predictions", params={"q": "LF-", "status": "cleared"}).json()["total"] == 0
    assert client.get("/api/predictions", params={"batch_id": "no-such-batch"}).json()["total"] == 0


def test_list_search_matches_notes_and_treats_wildcards_literally(client):
    saved = make_listing(client, "LQ")
    client.put(f"/api/predictions/{saved[0]['id']}/review", json={"status": "escalated",
                                                                  "note": "Call back about sale_100%"})
    by_note = client.get("/api/predictions", params={"q": "sale_100%"}).json()
    assert [i["id"] for i in by_note["items"]] == [saved[0]["id"]]
    assert client.get("/api/predictions", params={"q": "%"}).json()["total"] == 1  # only the note with a "%"
    by_status = client.get("/api/predictions", params={"q": "LQ-", "status": "escalated"}).json()
    assert [i["id"] for i in by_status["items"]] == [saved[0]["id"]]


def test_list_sorting_and_default_order(client):
    saved = make_listing(client, "LS")
    default = client.get("/api/predictions", params={"q": "LS-"}).json()["items"]
    assert [i["id"] for i in default] == sorted((p["id"] for p in saved), reverse=True)  # newest first
    for sort in ("score", "score_ratio"):
        for order in ("asc", "desc"):
            items = client.get("/api/predictions", params={"q": "LS-", "sort": sort, "order": order}).json()["items"]
            values = [i[sort] for i in items]
            assert values == sorted(values, reverse=order == "desc")
    oldest = client.get("/api/predictions", params={"q": "LS-", "sort": "created_at", "order": "asc"}).json()
    assert [i["id"] for i in oldest["items"]] == sorted(p["id"] for p in saved)


def test_list_paging_and_bounds(client):
    make_listing(client, "LP")
    first = client.get("/api/predictions", params={"q": "LP-", "page_size": 2, "page": 1}).json()
    second = client.get("/api/predictions", params={"q": "LP-", "page_size": 2, "page": 2}).json()
    assert first["total"] == second["total"] == 3 and len(first["items"]) == 2 and len(second["items"]) == 1
    assert not {i["id"] for i in first["items"]} & {i["id"] for i in second["items"]}
    beyond = client.get("/api/predictions", params={"q": "LP-", "page": 9}).json()
    assert beyond["items"] == [] and beyond["total"] == 3
    assert client.get("/api/predictions", params={"page_size": 200}).status_code == 200
    for params in ({"page_size": 0}, {"page_size": 201}, {"page": 0}, {"sort": "id"}, {"order": "up"},
                   {"risk_level": "severe"}, {"status": "done"}, {"flagged": "maybe"}, {"source": "fax"}):
        response = client.get("/api/predictions", params=params)
        assert response.status_code == 422, params
        assert error_of(response)["code"] == "validation_error"


def test_list_unknown_dataset_is_404(client):
    response = client.get("/api/predictions", params={"dataset": "nope"})
    assert response.status_code == 404 and error_of(response)["code"] == "not_found"


def test_list_sql_injection_attempt_is_just_text(client):
    make_listing(client, "LI")
    response = client.get("/api/predictions", params={"q": "x' OR '1'='1", "batch_id": "'; DROP TABLE predictions;--"})
    assert response.status_code == 200 and response.json()["total"] == 0
    assert client.get("/api/predictions", params={"q": "LI-"}).json()["total"] == 3


# ----------------------------------------------------------------------------- GET one, review, delete
def test_get_unknown_id_is_404_and_id_zero_is_422(client):
    response = client.get("/api/predictions/987654321")
    assert response.status_code == 404 and error_of(response)["code"] == "not_found"
    assert client.get("/api/predictions/0").status_code == 422
    assert client.get(f"/api/predictions/{2 ** 70}").status_code == 422  # beyond PostgreSQL's BIGINT range


def test_review_saves_status_note_and_time(client):
    prediction = score_payment(client, "xente", XENTE, entity_id="REV-1")
    response = client.put(f"/api/predictions/{prediction['id']}/review",
                          json={"status": "cleared", "note": "  Customer confirmed by phone.  "})
    assert response.status_code == 200
    body = response.json()
    assert body["review"]["status"] == "cleared" and body["review"]["note"] == "Customer confirmed by phone."
    assert body["review"]["reviewed_at"] and body["actual_label"] == prediction["actual_label"]
    assert body["score"] == prediction["score"]  # a review changes the decision, nothing about the score
    assert client.get(f"/api/predictions/{prediction['id']}").json()["review"] == body["review"]
    # status alone is enough; the note then becomes empty
    again = client.put(f"/api/predictions/{prediction['id']}/review", json={"status": "confirmed_fraud"}).json()
    assert again["review"]["status"] == "confirmed_fraud" and again["review"]["note"] == ""


def test_review_validation(client):
    prediction = score_payment(client, "xente", XENTE, entity_id="REV-2")
    url = f"/api/predictions/{prediction['id']}/review"
    bad_status = client.put(url, json={"status": "guilty"})
    assert bad_status.status_code == 422 and error_of(bad_status)["fields"][0]["field"] == "status"
    long_note = client.put(url, json={"status": "cleared", "note": "x" * 501})
    assert long_note.status_code == 422
    assert error_of(long_note)["fields"] == [{"field": "note", "message": "Use at most 500 characters."}]
    assert client.put(url, json={"status": "cleared", "note": "x" * 500}).status_code == 200
    padded = client.put(url, json={"status": "cleared", "note": " " * 400 + "ok" + " " * 400})  # trimmed first
    assert padded.status_code == 200 and padded.json()["review"]["note"] == "ok"
    assert client.put(url, json={"note": "no status"}).status_code == 422
    assert client.put(url, json={"status": "cleared", "extra": 1}).status_code == 422
    assert client.put(url, content="{", headers={"Content-Type": "application/json"}).status_code == 400
    assert client.get(f"/api/predictions/{prediction['id']}").json()["review"]["status"] == "cleared"


def test_review_unknown_id_is_404(client):
    response = client.put("/api/predictions/987654321/review", json={"status": "cleared"})
    assert response.status_code == 404 and error_of(response)["code"] == "not_found"


def test_delete_then_404(client):
    prediction = score_payment(client, "xente", XENTE, entity_id="DEL-1")
    url = f"/api/predictions/{prediction['id']}"
    response = client.delete(url)
    assert response.status_code == 204 and response.content == b""
    assert client.get(url).status_code == 404
    assert client.get("/api/predictions", params={"q": "DEL-1"}).json()["total"] == 0
    again = client.delete(url)
    assert again.status_code == 404 and error_of(again)["code"] == "not_found"
    assert client.delete("/api/predictions/0").status_code == 422


def test_scores_of_float_inputs_are_json_safe(client):
    # NaN and infinity are not valid JSON numbers; they must be refused as input, never produced as output.
    response = client.post("/api/predictions", content='{"dataset": "xente", "fields": {"amount": NaN}}',
                           headers={"Content-Type": "application/json"})
    assert response.status_code == 422
    body = client.get("/api/predictions", params={"q": "FACT-"}).json()
    assert all(np.isfinite(i["score"]) for i in body["items"])


# ----------------------------------------------------------------------------- time and category filters (package FX)
def seed_filter_rows() -> dict[str, int]:
    """Four saved Xente results and one BankSim result with known times and categories (needs ``isolated_db``)."""
    ids = {}
    ids["early"] = db.insert_prediction(record(created_at="2026-11-12T08:00:00Z",
                                               inputs={"ProductCategory": "airtime", "PricingStrategy": 2}))
    ids["mid"] = db.insert_prediction(record(created_at="2026-11-12T09:00:00Z",
                                             inputs={"ProductCategory": "airtime", "PricingStrategy": "4"}))
    ids["late"] = db.insert_prediction(record(created_at="2026-11-12T10:00:00Z",
                                              inputs={"ProductCategory": "tv"}))
    ids["bare"] = db.insert_prediction(record(created_at="2026-11-12T11:00:00Z", inputs={}))
    ids["bank"] = db.insert_prediction(record(created_at="2026-11-12T09:00:00Z", dataset="banksim",
                                              inputs={"category": "es_food"}))
    return ids


def listed_ids(client, **params) -> set[int]:
    """The ids returned by ``GET /api/predictions`` for the parameters (asserts a 200)."""
    response = client.get("/api/predictions", params={"page_size": 200, **params})
    assert response.status_code == 200, response.text
    return {item["id"] for item in response.json()["items"]}


def test_list_time_range_is_inclusive_and_defaults_to_utc(client, isolated_db):
    ids = seed_filter_rows()
    base = {"dataset": "xente"}
    assert listed_ids(client, **base, **{"from": "2026-11-12T09:00:00Z"}) == {ids["mid"], ids["late"], ids["bare"]}
    assert listed_ids(client, **base, to="2026-11-12T09:00:00") == {ids["early"], ids["mid"]}   # no zone = UTC
    assert listed_ids(client, **base, **{"from": "2026-11-12T10:00:00+01:00", "to": "2026-11-12T10:00:00+01:00"}
                      ) == {ids["mid"]}                                                         # 09:00 UTC
    assert listed_ids(client, **{"from": "2026-11-12T09:00:00Z", "to": "2026-11-12T09:00:00Z"}
                      ) == {ids["mid"], ids["bank"]}                                            # works without dataset


def test_list_category_filter_matches_text_and_numbers(client, isolated_db):
    ids = seed_filter_rows()
    base = {"dataset": "xente", "category_field": "ProductCategory"}
    assert listed_ids(client, **base, category_value="airtime") == {ids["early"], ids["mid"]}
    assert listed_ids(client, **base, category_value="nothing") == set()
    # A numeric category may have been saved as a number or as a string; both match the text "2" / "4".
    by_pricing = {"dataset": "xente", "category_field": "PricingStrategy"}
    assert listed_ids(client, **by_pricing, category_value="2") == {ids["early"]}
    assert listed_ids(client, **by_pricing, category_value="4") == {ids["mid"]}
    both = listed_ids(client, **base, category_value="airtime", **{"from": "2026-11-12T08:30:00Z"})
    assert both == {ids["mid"]}                                                                 # filters combine


def test_list_category_value_is_data_not_sql(client, isolated_db):
    seed_filter_rows()
    assert listed_ids(client, dataset="xente", category_field="ProductCategory",
                      category_value="x' OR '1'='1") == set()


def test_list_new_filter_errors(client, isolated_db):
    seed_filter_rows()
    url = "/api/predictions"

    def field_of(response) -> str:
        assert response.status_code == 422, response.text
        return error_of(response)["fields"][0]["field"]

    assert field_of(client.get(url, params={"from": "yesterday"})) == "from"
    assert field_of(client.get(url, params={"to": "2026-13-45"})) == "to"
    assert field_of(client.get(url, params={"from": "2026-11-13T00:00:00Z", "to": "2026-11-12T00:00:00Z"})) == "from"
    assert field_of(client.get(url, params={"dataset": "xente", "category_field": "ProductCategory"})
                    ) == "category_value"
    assert field_of(client.get(url, params={"dataset": "xente", "category_value": "airtime"})) == "category_field"
    assert field_of(client.get(url, params={"category_field": "ProductCategory", "category_value": "airtime"})
                    ) == "dataset"
    assert field_of(client.get(url, params={"dataset": "xente", "category_field": "amount",
                                            "category_value": "1"})) == "category_field"     # not a category input
    assert field_of(client.get(url, params={"dataset": "xente", "category_field": 'x"; DROP TABLE predictions;--',
                                            "category_value": "1"})) == "category_field"
    assert field_of(client.get(url, params={"dataset": "ulb", "category_field": "V1", "category_value": "1"})
                    ) == "category_field"                                                    # dataset has none
    assert client.get(url, params={"dataset": "nope", "category_field": "a", "category_value": "b"}
                      ).status_code == 404                                                   # 404 before 422
    assert client.get(url, params={"dataset": "xente", "category_field": "ProductCategory",
                                   "category_value": ""}).status_code == 422
