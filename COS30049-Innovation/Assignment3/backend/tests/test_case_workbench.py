import csv
import io

import pytest

from api_support import client, isolated_db, record, score_payment
from app import db


@pytest.mark.parametrize("dataset", ["xente", "ulb", "ieee_cis", "baf", "sparkov", "banksim"])
def test_saved_sample_waterfall_reconciles_without_writing(client, isolated_db, dataset):
    case = score_payment(client, dataset, {}, base_sample_id=1)
    url = f"/api/predictions/{case['id']}/scenario"
    response = client.post(url, json={"fields": {}})
    assert response.status_code == 200, response.text
    scenario = response.json()
    assert scenario["score"] == pytest.approx(case["score"])
    assert scenario["reference_score"] + sum(s["delta"] for s in scenario["steps"]) == pytest.approx(case["score"])
    if dataset == "xente":
        alternate = client.post(url, json={"fields": {"hour": 3}})
        assert alternate.status_code == 200, alternate.text
        assert alternate.json()["dataset"] == dataset
        assert client.post(url, json={"fields": {"wrong": 1}}).status_code == 422
    assert client.get("/api/predictions", params={"dataset": dataset}).json()["total"] == 1
    assert client.get(f"/api/predictions/{case['id']}").json() == case


def test_disjoint_bands_match_kpis_queue_and_csv(client, isolated_db):
    ids = [db.insert_prediction(record(score_ratio=r)) for r in (0.09, 0.1, 0.25, 10, 11)]
    query = {"dataset": "xente", "score_bins": "1,10"}
    scope = client.get("/api/analytics/overview", params=query).json()
    assert scope["kpis"]["scored"] == 3 and sum(scope["brush_histogram"]["counts"]) == 5
    assert client.get("/api/predictions", params=query).json()["total"] == 3
    def exported(params):
        data = client.get("/api/predictions/export", params=params)
        return {int(row["id"]) for row in csv.DictReader(io.StringIO(data.text))}
    assert exported(query) == {ids[1], ids[3], ids[4]}
    assert exported({"dataset": "xente", "prediction_id": ids[1]}) == {ids[1]}
    assert client.get("/api/analytics/overview", params={**query, "score_bins": "55"}).status_code == 422


def test_min_ratio_filters_queue_and_csv_alike(client, isolated_db):
    ids = [db.insert_prediction(record(score_ratio=r)) for r in (0.2, 0.75, 1.0, 3.5)]
    query = {"dataset": "xente", "min_ratio": 0.75}
    listed = client.get("/api/predictions", params=query).json()
    assert {item["id"] for item in listed["items"]} == set(ids[1:])
    data = client.get("/api/predictions/export", params=query)
    assert {int(row["id"]) for row in csv.DictReader(io.StringIO(data.text))} == set(ids[1:])
    for bad in ("-1", "nan", "inf", "abc"):
        assert client.get("/api/predictions", params={**query, "min_ratio": bad}).status_code == 422


def test_review_flow_and_utc_queue_match(client, isolated_db):
    db.insert_prediction(record())
    db.insert_prediction(record(flagged=False, risk_level="low"))
    db.insert_prediction(record(dataset="baf"))
    scope = {"dataset": "xente"}
    patterns = client.get("/api/analytics/review-patterns", params=scope).json()
    assert sum(f["count"] for f in patterns["flows"]) == 2
    assert patterns["cells"] == [{"slot": 80, "count": 1}]  # Thursday 08:00 UTC
    result = client.get("/api/predictions", params={**scope, "flagged": "true", "utc_slot": 80})
    assert result.json()["total"] == 1


def test_profiles_agreement_and_stale_undo(client, isolated_db):
    case = score_payment(client, "xente", {}, base_sample_id=1)
    url = f"/api/predictions/{case['id']}"
    profiles = client.get(url + "/profiles").json()
    assert profiles["dataset"] == "xente" and 0 < len(profiles["peers"]) <= 6
    assert all(len(row["values"]) == len(profiles["case"]) for row in profiles["peers"])
    agreement = client.get(url + "/agreement").json()
    saved_model = next(r for r in agreement["results"] if r["model"]["key"] == case["model"]["key"])
    assert saved_model["score"] == pytest.approx(case["score"])
    draft = {"status": "cleared", "note": "Reviewed", "expected": case["review"]}
    saved = client.put(url + "/review", json=draft)
    assert saved.status_code == 200
    assert client.put(url + "/review", json=draft).status_code == 409
    restored = client.put(url + "/review", json={"status": "new", "note": "", "expected": saved.json()["review"]})
    assert restored.json()["review"]["status"] == "new"


def test_missing_context_preserves_old_monitor_assessment(client, isolated_db):
    identifier = db.insert_prediction(record(source="monitor"))
    url = f"/api/predictions/{identifier}"
    assert client.post(url + "/scenario", json={"fields": {}}).status_code == 409
    assert client.get(url + "/agreement").status_code == 409
    assert client.get(url).status_code == 200
