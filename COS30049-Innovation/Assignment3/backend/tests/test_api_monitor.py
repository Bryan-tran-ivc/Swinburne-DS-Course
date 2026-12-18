"""Tests for ``GET /api/monitor/stream`` and ``GET /api/monitor/status``.

The test client can only read a stream that ends, so these tests start near the end of the replay. Stopping on
disconnect is tested on the generator in ``test_service_replay.py`` and by hand against a real server.
"""

from __future__ import annotations

import json

import pytest

from api_support import client, error_of, isolated_db  # noqa: F401  (client, isolated_db are fixtures)
from app import db
from app.services import data_pack

STREAM = "/api/monitor/stream"
STATUS = "/api/monitor/status"


def read_stream(client, **params) -> tuple[object, list[dict]]:
    """Open the stream, read it to the end and return the response and its parsed events."""
    with client.stream("GET", STREAM, params=params) as response:
        text = "".join(response.iter_text())
    events = []
    for block in text.strip("\n").split("\n\n"):
        if block.startswith(":"):
            events.append({"comment": block[1:].strip()})
        else:
            fields = dict(line.split(": ", 1) for line in block.split("\n"))
            events.append({"event": fields["event"], "id": fields.get("id"), "data": json.loads(fields["data"])})
    return response, events


# ----------------------------------------------------------------------------- status
def test_status_gives_the_replay_facts_and_the_over_representation_note(client):
    response = client.get(STATUS, params={"dataset": "xente"})
    assert response.status_code == 200
    body = response.json()
    facts = data_pack.dataset("xente")["replay"]
    assert set(body) == {"dataset", "rows", "frauds", "replay_fraud_rate", "true_test_fraud_rate", "note"}
    assert body["dataset"] == "xente" and body["rows"] == 3000 and body["frauds"] == facts["fraud_rows"]
    assert body["replay_fraud_rate"] == pytest.approx(facts["fraud_rows"] / 3000)
    assert body["true_test_fraud_rate"] == pytest.approx(facts["true_test_fraud_rate"])
    assert body["replay_fraud_rate"] > body["true_test_fraud_rate"]
    assert "over-represented" in body["note"]


def test_status_of_every_dataset_answers(client):
    for key in data_pack.catalog()["datasets"]:
        assert client.get(STATUS, params={"dataset": key}).json()["rows"] > 0


def test_status_errors(client):
    assert error_of(client.get(STATUS, params={"dataset": "nope"}))["code"] == "not_found"
    missing = client.get(STATUS)
    assert missing.status_code == 422 and error_of(missing)["fields"][0]["field"] == "dataset"


# ----------------------------------------------------------------------------- stream
def test_stream_sends_ordered_events_with_ids_and_ends(client, isolated_db):
    total = data_pack.dataset("xente")["replay"]["rows"]
    response, events = read_stream(client, dataset="xente", interval_ms=200, start_row=total - 3)
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    assert response.headers["cache-control"] == "no-cache"
    real = [e for e in events if "event" in e]
    assert [e["event"] for e in real] == ["prediction", "prediction", "prediction", "end"]
    assert [e["id"] for e in real[:3]] == [str(total - 3), str(total - 2), str(total - 1)]
    assert real[3]["data"] == {"rows_sent": 3, "total_rows": total}
    replayed = data_pack.replay("xente")[-3:]
    for event, payment in zip(real[:3], replayed):
        prediction = event["data"]
        assert prediction["source"] == "monitor" and prediction["dataset"] == "xente"
        assert prediction["model"]["key"] == "tuned_random_forest" and prediction["batch_id"] is None
        assert prediction["actual_label"] == payment["label"]
        assert {"id", "score", "threshold", "risk_level", "flagged", "factors", "explanation"} <= set(prediction)


def test_stream_predictions_are_saved_with_source_monitor(client, isolated_db):
    total = data_pack.dataset("xente")["replay"]["rows"]
    _, events = read_stream(client, dataset="xente", interval_ms=200, start_row=total - 2)
    ids = [e["data"]["id"] for e in events if e.get("event") == "prediction"]
    assert len(ids) == 2
    for prediction_id in ids:
        saved = client.get(f"/api/predictions/{prediction_id}").json()
        assert saved["source"] == "monitor"
    assert client.get("/api/predictions", params={"source": "monitor"}).json()["total"] == 2
    assert client.get("/api/analytics/overview", params={"dataset": "xente", "source": "monitor"}
                      ).json()["kpis"]["scored"] == 2


def test_stream_start_row_is_honoured_and_resuming_continues_where_it_stopped(client, isolated_db):
    total = data_pack.dataset("xente")["replay"]["rows"]
    _, first = read_stream(client, dataset="xente", interval_ms=200, start_row=total - 4)
    last_seen = int([e for e in first if e.get("event") == "prediction"][1]["id"])
    _, resumed = read_stream(client, dataset="xente", interval_ms=200, start_row=last_seen + 1)
    assert [e["id"] for e in resumed if e.get("event") == "prediction"] == [str(total - 2), str(total - 1)]


def test_stream_at_the_very_end_only_says_end(client, isolated_db):
    total = data_pack.dataset("xente")["replay"]["rows"]
    _, events = read_stream(client, dataset="xente", interval_ms=200, start_row=total)
    assert [e["event"] for e in events if "event" in e] == ["end"]
    assert db.list_predictions()[1] == 0


def test_stream_with_another_model(client, isolated_db):
    total = data_pack.dataset("xente")["replay"]["rows"]
    _, events = read_stream(client, dataset="xente", model="logistic_regression", interval_ms=200,
                            start_row=total - 1)
    prediction = [e for e in events if e.get("event") == "prediction"][0]["data"]
    assert prediction["model"]["key"] == "logistic_regression" and prediction["score_kind"] == "probability"


def test_stream_works_for_another_dataset(client, isolated_db):
    total = data_pack.dataset("banksim")["replay"]["rows"]
    _, events = read_stream(client, dataset="banksim", interval_ms=200, start_row=total - 1)
    prediction = [e for e in events if e.get("event") == "prediction"][0]["data"]
    assert prediction["dataset"] == "banksim" and prediction["source"] == "monitor"


# ----------------------------------------------------------------------------- errors come back as JSON
def test_bad_parameters_are_normal_json_errors_before_the_stream_starts(client, isolated_db):
    def get(**params):
        return client.get(STREAM, params=params)

    unknown = get(dataset="nope")
    assert unknown.status_code == 404 and unknown.headers["content-type"].startswith("application/json")
    assert error_of(unknown)["code"] == "not_found"
    assert get(dataset="xente", model="nope").status_code == 404
    regressor = get(dataset="xente", model="expected_amount")
    assert regressor.status_code == 422 and error_of(regressor)["fields"][0]["field"] == "model"
    assert error_of(get())["fields"][0]["field"] == "dataset"
    for bad in (100, 199, 5001, "fast"):
        response = get(dataset="xente", interval_ms=bad)
        assert response.status_code == 422, bad
        assert error_of(response)["fields"][0]["field"] == "interval_ms"
    for bad in (-1, "x"):
        assert error_of(get(dataset="xente", start_row=bad))["fields"][0]["field"] == "start_row"
    too_far = get(dataset="xente", start_row=3001)
    assert too_far.status_code == 422 and error_of(too_far)["fields"][0]["field"] == "start_row"
    assert db.list_predictions()[1] == 0                      # none of the failed requests scored anything
    assert client.post(STREAM).status_code == 405
