"""Tests for ``services/replay.py``: the status facts, SSE formatting, ordering, resuming, heartbeats and stopping.

Most tests replace ``data_pack.replay_view`` and the scoring step with small fakes, so they need no model and run in
milliseconds; two use the real Xente scorer to prove that a monitor prediction is really saved.
"""

from __future__ import annotations

import asyncio
import json

import pytest

from api_support import isolated_db, record  # noqa: F401  (isolated_db is a fixture)
from app import db
from app.services import data_pack, feature_builder, model_registry, replay


def run(coro):
    """Run one coroutine to completion (the project does not use pytest-asyncio)."""
    return asyncio.run(coro)


def parse(text: str) -> list[dict]:
    """Split SSE text into events: ``{"event", "id", "data"}`` for events, ``{"comment"}`` for comment lines."""
    events = []
    for block in text.strip("\n").split("\n\n"):
        if block.startswith(":"):
            events.append({"comment": block[1:].strip()})
            continue
        fields = dict(line.split(": ", 1) for line in block.split("\n"))
        events.append({"event": fields["event"], "id": fields.get("id"), "data": json.loads(fields["data"])})
    return events


async def collect(**kwargs) -> str:
    """Run the stream to its end with a client that never disconnects; return all text."""
    async def never() -> bool:
        return False
    parts = [part async for part in replay.stream(is_disconnected=never, **kwargs)]
    return "".join(parts)


@pytest.fixture()
def fake_replay(monkeypatch):
    """Five fake replay payments, a fake scorer that records its calls and saves nothing."""
    monkeypatch.setattr(data_pack, "replay_view", lambda dataset: [{"row": 100 + i, "label": "legit", "tables": {}}
                                                              for i in range(5)])
    calls: list[int] = []

    def fake_score(dataset, model, payment, saved):
        calls.append(payment["row"])
        return {"id": 1000 + payment["row"], "source": "monitor", "dataset": dataset, "row": payment["row"]}

    monkeypatch.setattr(replay, "_score_one", fake_score)
    return calls


# ----------------------------------------------------------------------------- status and formatting
def test_status_comes_from_the_catalogue():
    result = replay.status("xente")
    facts = data_pack.dataset("xente")["replay"]
    assert result["rows"] == facts["rows"] == 3000 and result["frauds"] == facts["fraud_rows"]
    assert result["replay_fraud_rate"] == pytest.approx(facts["fraud_rows"] / facts["rows"])
    assert result["true_test_fraud_rate"] == facts["true_test_fraud_rate"]
    assert "over-represented" in result["note"] and "demonstration" in result["note"]
    assert "2.2%" in result["note"] and "0.345%" in result["note"]
    with pytest.raises(KeyError):
        replay.status("nope")


def test_sse_format():
    assert replay.sse("prediction", {"a": 1}, event_id=7) == 'event: prediction\nid: 7\ndata: {"a":1}\n\n'
    assert replay.sse("end", {"rows_sent": 2}) == 'event: end\ndata: {"rows_sent":2}\n\n'


def test_check_stream_request_rules():
    assert replay.check_stream_request("xente", None, 0) == 3000
    assert replay.check_stream_request("xente", "xgboost", 3000) == 3000            # resume after the last row
    with pytest.raises(feature_builder.InputError) as error:
        replay.check_stream_request("xente", None, 3001)
    assert error.value.errors[0]["field"] == "start_row"
    with pytest.raises(KeyError):
        replay.check_stream_request("nope", None, 0)
    with pytest.raises(Exception) as unknown_model:
        replay.check_stream_request("xente", "nope", 0)
    assert unknown_model.value.status == 404
    with pytest.raises(feature_builder.InputError):
        replay.check_stream_request("xente", "expected_amount", 0)


# ----------------------------------------------------------------------------- order, ids, start_row, end
def test_events_come_in_replay_order_with_ids_and_end_last(fake_replay):
    events = parse(run(collect(dataset="xente", model=None, interval_ms=0, start_row=0)))
    assert events[0] == {"comment": "stream open"}
    predictions = [e for e in events if e.get("event") == "prediction"]
    assert [e["id"] for e in predictions] == ["0", "1", "2", "3", "4"]
    assert [e["data"]["row"] for e in predictions] == [100, 101, 102, 103, 104]
    assert events[-1] == {"event": "end", "id": None, "data": {"rows_sent": 5, "total_rows": 5}}
    assert fake_replay == [100, 101, 102, 103, 104]


def test_start_row_skips_earlier_payments_and_keeps_replay_positions_as_ids(fake_replay):
    events = parse(run(collect(dataset="xente", model=None, interval_ms=0, start_row=3)))
    predictions = [e for e in events if e.get("event") == "prediction"]
    assert [e["id"] for e in predictions] == ["3", "4"] and fake_replay == [103, 104]
    assert events[-1]["data"] == {"rows_sent": 2, "total_rows": 5}


def test_start_row_at_the_end_sends_only_the_end_event(fake_replay):
    events = parse(run(collect(dataset="xente", model=None, interval_ms=0, start_row=5)))
    assert [e.get("event") for e in events if "event" in e] == ["end"] and fake_replay == []
    assert events[-1]["data"]["rows_sent"] == 0


def test_the_interval_spaces_the_events(fake_replay):
    async def timed() -> list[float]:
        loop = asyncio.get_running_loop()
        stamps = []

        async def never() -> bool:
            return False
        async for part in replay.stream("xente", None, 200, 0, never):
            if part.startswith("event: prediction"):
                stamps.append(loop.time())
        return stamps

    stamps = run(timed())
    gaps = [b - a for a, b in zip(stamps, stamps[1:])]
    assert len(stamps) == 5 and all(0.17 <= g <= 0.45 for g in gaps), gaps


# ----------------------------------------------------------------------------- heartbeat
def test_a_heartbeat_comment_is_sent_during_long_silences(fake_replay):
    text = run(collect(dataset="xente", model=None, interval_ms=300, start_row=3, heartbeat_seconds=0.05))
    comments = [e["comment"] for e in parse(text) if "comment" in e]
    assert comments.count("heartbeat") >= 2 and comments[0] == "stream open"


# ----------------------------------------------------------------------------- stopping
def test_a_client_that_is_already_gone_gets_nothing_and_nothing_is_scored(fake_replay):
    async def gone() -> bool:
        return True

    async def go() -> list[str]:
        return [part async for part in replay.stream("xente", None, 200, 0, gone)]

    assert run(go()) == [": stream open\n\n"] and fake_replay == []


def test_the_stream_stops_when_the_client_disconnects_between_events(fake_replay):
    state = {"gone": False}

    async def is_gone() -> bool:
        return state["gone"]

    async def go() -> list[str]:
        received = []
        async for part in replay.stream("xente", None, 200, 0, is_gone):
            received.append(part)
            if part.startswith("event: prediction") and len(fake_replay) == 2:
                state["gone"] = True                      # the browser closes the tab after the second event
        return received

    received = run(go())
    assert fake_replay == [100, 101]                      # nothing was scored after the disconnect
    assert not any(part.startswith("event: end") for part in received)


def test_cancelling_the_stream_while_it_waits_stops_it_promptly(fake_replay):
    async def go() -> float:
        async def never() -> bool:
            return False

        first_event = asyncio.Event()

        async def consume() -> None:
            async for part in replay.stream("xente", None, 5000, 0, never):
                if part.startswith("event: prediction"):
                    first_event.set()

        task = asyncio.ensure_future(consume())
        # Wait for the first event itself instead of sleeping a fixed time: scoring runs in a worker thread, and on
        # a busy machine a fixed 0.3 s was sometimes not enough (the test then saw no payment scored at all).
        await asyncio.wait_for(first_event.wait(), 30)    # first event sent, now waiting 5 s for the next
        loop = asyncio.get_running_loop()
        started = loop.time()
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        return loop.time() - started

    # "Promptly" means far less than the 5 s the stream was waiting; 2 s leaves room for a slow machine.
    assert run(go()) < 2 and fake_replay == [100]


def test_a_payment_scored_while_the_client_leaves_is_deleted_again(isolated_db, monkeypatch):
    monkeypatch.setattr(data_pack, "replay_view", lambda dataset: [{"row": 1, "label": "legit", "tables": {}}] * 3)
    state = {"gone": False}

    def slow_score(dataset, model, payment, saved):
        """Saves a row (like the real scorer) and the client disconnects during the call."""
        saved["id"] = db.insert_prediction(record(source="monitor"))
        state["gone"] = True
        return {"id": saved["id"]}

    monkeypatch.setattr(replay, "_score_one", slow_score)

    async def is_gone() -> bool:
        return state["gone"]

    async def go() -> list[str]:
        return [part async for part in replay.stream("xente", None, 200, 0, is_gone)]

    assert run(go()) == [": stream open\n\n"]             # nothing was delivered ...
    assert db.list_predictions()[1] == 0                   # ... and nothing stays saved


# ----------------------------------------------------------------------------- failures
def test_a_scoring_failure_becomes_an_error_event_and_closes_the_stream(fake_replay, monkeypatch):
    def broken(dataset, model, payment, saved):
        raise model_registry.ModelUnavailable("C:/secret/path/model.joblib is missing")

    monkeypatch.setattr(replay, "_score_one", broken)
    text = run(collect(dataset="xente", model=None, interval_ms=0, start_row=0))
    events = [e for e in parse(text) if "event" in e]
    assert len(events) == 1 and events[0]["event"] == "error"
    assert events[0]["data"]["code"] == "model_unavailable" and "secret" not in text


def test_an_unexpected_failure_hides_its_details(fake_replay, monkeypatch):
    monkeypatch.setattr(replay, "_score_one", lambda *a: (_ for _ in ()).throw(RuntimeError("boom /etc/passwd")))
    text = run(collect(dataset="xente", model=None, interval_ms=0, start_row=0))
    event = [e for e in parse(text) if "event" in e][0]
    assert event["data"]["code"] == "internal_error" and "passwd" not in text


# ----------------------------------------------------------------------------- real scoring
def test_a_real_replay_payment_is_scored_and_saved_as_monitor(isolated_db):
    total = replay.check_stream_request("xente", None, 0)
    text = run(collect(dataset="xente", model="xgboost", interval_ms=200, start_row=total - 1))
    events = [e for e in parse(text) if "event" in e]
    assert [e["event"] for e in events] == ["prediction", "end"] and events[0]["id"] == str(total - 1)
    prediction = events[0]["data"]
    assert prediction["source"] == "monitor" and prediction["model"]["key"] == "xgboost"
    saved = db.get_prediction(prediction["id"])
    assert saved["source"] == "monitor" and saved["score"] == pytest.approx(prediction["score"])
    last = data_pack.replay("xente")[-1]
    assert prediction["actual_label"] == last["label"]       # the replayed payment keeps its recorded label
    assert db.list_predictions()[1] == 1
