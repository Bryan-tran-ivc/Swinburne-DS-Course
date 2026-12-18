"""Tests for ``GET /api/predictions/export``."""

from __future__ import annotations

import csv
import io

from api_support import XENTE, client, error_of, isolated_db, record, score_payment  # noqa: F401
from app import db

URL = "/api/predictions/export"
FIXED = ["id", "created_at", "source", "dataset", "model_key", "model_name", "score", "threshold", "score_ratio",
         "flagged", "risk_level", "top_factors", "explanation", "review_status", "note", "reviewed_at", "entity_id",
         "batch_id", "actual_label"]


def read(response) -> list[dict[str, str]]:
    """Parse a CSV response with ``csv.reader`` and return its rows as dictionaries."""
    assert response.status_code == 200, response.text
    rows = list(csv.reader(io.StringIO(response.text, newline="")))
    header = rows[0]
    assert all(len(r) == len(header) for r in rows[1:]), "every row has the header's number of cells"
    return [dict(zip(header, r)) for r in rows[1:]]


def seed() -> dict[str, int]:
    """Five saved results with different filters' values; returns their ids by name."""
    ids = {}
    ids["a"] = db.insert_prediction(record(
        created_at="2026-11-12T08:00:00Z", source="form", risk_level="high", flagged=True, entity_id="ACC-A",
        score=0.91, score_ratio=1.56, amount=-250.0, actual_label="fraud",
        factors=[{"field": "amount", "label": "Amount", "direction": "raised", "delta": 0.62}],
        explanation={"text": "High risk: the score is above the threshold.", "source": "template"},
        inputs={"amount": -250.0, "hour": 14, "ProductCategory": "airtime"}))
    ids["b"] = db.insert_prediction(record(
        created_at="2026-11-12T08:01:00Z", source="batch", batch_id="b-1", risk_level="low", flagged=False,
        entity_id="-ACC-B", inputs={"amount": 10.0, "ProductCategory": "=HYPERLINK(\"http://x\")"}))
    ids["c"] = db.insert_prediction(record(
        created_at="2026-11-12T08:02:00Z", source="monitor", risk_level="medium", flagged=True, entity_id="ACC-C",
        inputs={"amount": 30.0, "hour": 3, "ProductCategory": "airtime"}))
    ids["d"] = db.insert_prediction(record(
        created_at="2026-11-12T08:03:00Z", dataset="banksim", model_key="xgboost", entity_id="ACC-D",
        risk_level="low", flagged=False,
        inputs={"amount": 75.25, "merchant": "M1", "category": "es_food"}))
    ids["e"] = db.insert_prediction(record(created_at="2026-11-12T08:04:00Z", entity_id="ACC-E",
                                           risk_level="low", flagged=False, inputs={"amount": 5.0}))
    db.update_review(ids["a"], "escalated", "+1 call the customer", "2026-11-12T09:00:00Z")
    return ids


# ----------------------------------------------------------------------------- success
def test_export_is_a_csv_attachment_with_the_documented_columns(client, isolated_db):
    seed()
    response = client.get(URL)
    assert response.headers["content-type"].startswith("text/csv")
    disposition = response.headers["content-disposition"]
    assert disposition.startswith("attachment; filename=\"fraudlens-predictions-all-") and disposition.endswith('.csv"')
    header = next(csv.reader(io.StringIO(response.text)))
    assert header[:len(FIXED)] == FIXED
    assert [c for c in header[len(FIXED):]] == ["input_amount", "input_hour", "input_ProductCategory",
                                                "input_merchant", "input_category"]
    rows = read(response)
    assert len(rows) == 5 and [int(r["id"]) for r in rows] == sorted((int(r["id"]) for r in rows), reverse=True)


def test_export_values_round_trip(client, isolated_db):
    ids = seed()
    rows = {int(r["id"]): r for r in read(client.get(URL))}
    a = rows[ids["a"]]
    assert a["dataset"] == "xente" and a["model_key"] == "tuned_random_forest"
    assert a["model_name"] == "Tuned Random Forest" and float(a["score"]) == 0.91
    assert float(a["threshold"]) == 0.4 and float(a["score_ratio"]) == 1.56 and a["flagged"] == "true"
    assert a["risk_level"] == "high" and a["top_factors"] == "Amount raised (+0.62)"
    assert a["explanation"].startswith("High risk") and a["review_status"] == "escalated"
    assert a["reviewed_at"] == "2026-11-12T09:00:00Z" and a["entity_id"] == "ACC-A" and a["batch_id"] == ""
    assert a["actual_label"] == "fraud" and a["created_at"] == "2026-11-12T08:00:00Z"
    assert a["input_amount"] == "-250.0" and a["input_hour"] == "14" and a["input_ProductCategory"] == "airtime"
    assert a["input_merchant"] == "" and a["input_category"] == ""            # an input of another dataset
    assert rows[ids["d"]]["input_merchant"] == "M1" and rows[ids["d"]]["input_amount"] == "75.25"


def test_export_guards_text_cells_but_not_numbers(client, isolated_db):
    ids = seed()
    rows = {int(r["id"]): r for r in read(client.get(URL))}
    assert rows[ids["a"]]["note"] == "'+1 call the customer"               # note starting with +
    assert rows[ids["b"]]["entity_id"] == "'-ACC-B"                          # entity starting with -
    assert rows[ids["b"]]["input_ProductCategory"] == "'=HYPERLINK(\"http://x\")"
    assert rows[ids["a"]]["input_amount"] == "-250.0"                        # a negative number is not touched
    assert rows[ids["a"]]["score"] == "0.91"
    # Every text cell that comes back starts with something other than a formula character.
    for row in rows.values():
        for column in ("note", "entity_id", "top_factors", "explanation", "input_ProductCategory"):
            assert not row[column].startswith(("=", "+", "-", "@")), (column, row[column])


def test_export_applies_the_prediction_filters(client, isolated_db):
    ids = seed()

    def exported(**params) -> set[int]:
        return {int(r["id"]) for r in read(client.get(URL, params=params))}

    assert exported(dataset="banksim") == {ids["d"]}
    assert exported(dataset="xente", risk_level="high") == {ids["a"]}
    assert exported(risk_level="medium") == {ids["c"]}
    assert exported(flagged="true") == {ids["a"], ids["c"]}
    assert exported(flagged="false") == {ids["b"], ids["d"], ids["e"]}
    assert exported(status="escalated") == {ids["a"]}
    assert exported(source="batch") == {ids["b"]}
    assert exported(source="monitor") == {ids["c"]}
    assert exported(batch_id="b-1") == {ids["b"]}
    assert exported(q="ACC-C") == {ids["c"]}
    assert exported(q="call the customer") == {ids["a"]}                     # matches the note
    assert exported(dataset="xente", source="form", flagged="true") == {ids["a"]}
    assert exported(q="no-such-entity") == set()


def test_export_matches_the_listing_for_the_same_filters(client, isolated_db):
    seed()
    for params in ({"dataset": "xente"}, {"risk_level": "high"}, {"source": "batch"}, {"q": "ACC"}):
        listing = client.get("/api/predictions", params={**params, "page_size": 200}).json()
        assert {int(r["id"]) for r in read(client.get(URL, params=params))} == {i["id"] for i in listing["items"]}


def test_export_of_nothing_is_just_the_header(client, isolated_db):
    response = client.get(URL, params={"dataset": "xente"})
    assert response.status_code == 200
    rows = list(csv.reader(io.StringIO(response.text)))
    assert rows == [FIXED]


def test_export_of_a_real_scored_payment(client, isolated_db):
    saved = score_payment(client, "xente", XENTE, entity_id="EXP-REAL")
    [row] = read(client.get(URL, params={"q": "EXP-REAL"}))
    assert int(row["id"]) == saved["id"] and float(row["score"]) == saved["score"]
    assert row["model_name"] == saved["model"]["name"] and row["flagged"] == str(saved["flagged"]).lower()
    assert float(row["input_amount"]) == 500000 and row["input_ProductCategory"] == "financial_services"
    assert row["top_factors"].count(";") == len(saved["factors"]) - 1


# ----------------------------------------------------------------------------- errors
def test_export_errors(client, isolated_db):
    unknown = client.get(URL, params={"dataset": "nope"})
    assert unknown.status_code == 404 and error_of(unknown)["code"] == "not_found"
    for params in ({"risk_level": "extreme"}, {"status": "maybe"}, {"source": "fax"}, {"flagged": "perhaps"}):
        response = client.get(URL, params=params)
        assert response.status_code == 422, params
        assert error_of(response)["code"] == "validation_error"
    assert client.post(URL).status_code == 405


# ----------------------------------------------------------------------------- time and category filters (package FX)
def test_export_time_range_and_category_filters(client, isolated_db):
    ids = seed()
    in_range = read(client.get(URL, params={"from": "2026-11-12T08:01:00Z", "to": "2026-11-12T08:02:00Z"}))
    assert {int(r["id"]) for r in in_range} == {ids["b"], ids["c"]}
    airtime = read(client.get(URL, params={"dataset": "xente", "category_field": "ProductCategory",
                                           "category_value": "airtime", "from": "2026-11-12T08:01:00Z"}))
    assert [int(r["id"]) for r in airtime] == [ids["c"]]


def test_export_new_filter_errors_come_before_the_download_starts(client, isolated_db):
    seed()
    for params, field in (({"from": "soon"}, "from"),
                          ({"from": "2026-11-13T00:00:00Z", "to": "2026-11-12T00:00:00Z"}, "from"),
                          ({"dataset": "xente", "category_field": "ProductCategory"}, "category_value"),
                          ({"dataset": "xente", "category_value": "airtime"}, "category_field"),
                          ({"category_field": "ProductCategory", "category_value": "airtime"}, "dataset"),
                          ({"dataset": "xente", "category_field": "hour", "category_value": "1"}, "category_field")):
        response = client.get(URL, params=params)
        assert response.status_code == 422, params
        assert error_of(response)["fields"][0]["field"] == field
    assert client.get(URL, params={"dataset": "nope", "category_field": "a", "category_value": "b"}).status_code == 404
