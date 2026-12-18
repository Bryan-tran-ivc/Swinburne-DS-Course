"""The live monitor: replay recorded test-period payments, score each one, and send it as a Server-Sent Event.

``data_pack.replay_view(dataset)`` holds up to 3,000 payments of the test period in time order. The stream plays them
back one by one: it scores each with ``scoring.score_payment(..., base_payment=payment, source="monitor")`` (so it
is saved like any other prediction and shows up in the review queue) and writes it as an SSE event.

Wire format (one event = a few ``field: value`` lines and a blank line):

* ``event: prediction`` with ``id: <position in the replay>`` and ``data: <Prediction as one line of JSON>``;
* ``event: end`` with ``data: {"rows_sent", "total_rows"}`` after the last payment;
* ``event: error`` with ``data: {"code", "message"}`` if scoring fails after the stream has started (HTTP headers
  are already sent then, so a JSON error response is no longer possible); the stream closes right after it;
* a comment line ``: heartbeat`` whenever 15 seconds pass without writing, so proxies keep the connection open.

Two things need care:

* **Scoring blocks** (10 to 200 ms of model code), so it runs in a worker thread and the event loop stays free
  for other requests and for noticing that the client left.
* **A client that disconnects stops the work.** The generator checks before every payment, and Starlette also
  cancels it while it waits. A payment that was being scored in the worker thread at that moment cannot be
  interrupted; it is deleted again (it was never delivered), so nothing is saved after the client has gone.
"""

from __future__ import annotations

import asyncio
import json
import logging
from typing import Any, AsyncIterator, Awaitable, Callable

from starlette.concurrency import run_in_threadpool

from app import db
from app.errors import ApiError
from app.services import data_pack, feature_builder, model_registry, scoring
from app.services.batch import check_model

logger = logging.getLogger("fraudlens.monitor")

HEARTBEAT_SECONDS = 15.0          # silence longer than this gets a comment line
POLL_SECONDS = 0.25               # how often a waiting stream looks for a disconnected client

DisconnectCheck = Callable[[], Awaitable[bool]]


# ----------------------------------------------------------------------------- status
def _percent(rate: float) -> str:
    """A rate as a percentage with three significant digits: 0.0034495 -> '0.345%', 0.022 -> '2.2%'."""
    return f"{rate * 100:.3g}%"


def status(dataset: str) -> dict[str, Any]:
    """Replay facts from the catalogue (the replay file itself is not read). Raises ``KeyError`` (404)."""
    replay = data_pack.dataset(dataset)["replay"]
    rows, frauds = int(replay["rows"]), int(replay["fraud_rows"])
    rate = frauds / rows if rows else 0.0
    return {
        "dataset": dataset, "rows": rows, "frauds": frauds, "replay_fraud_rate": rate,
        "true_test_fraud_rate": float(replay["true_test_fraud_rate"]),
        "note": (f"Fraud is over-represented in this replay for demonstration: {_percent(rate)} of the replayed "
                 f"payments are fraud, against {_percent(replay['true_test_fraud_rate'])} in the real test "
                 "period. Do not read the live flag rate as a real-world rate."),
    }


# ----------------------------------------------------------------------------- stream
def check_stream_request(dataset: str, model: str | None, start_row: int) -> int:
    """Validate a stream request before the response starts, so errors come back as normal JSON errors.

    Returns the number of replay rows. ``start_row`` may equal that number (the client resumed after the last
    payment; the stream then ends at once) but not exceed it.
    """
    rows = status(dataset)["rows"]
    check_model(dataset, model)
    if start_row > rows:
        raise feature_builder.InputError([{
            "field": "start_row", "message": f"The replay of {dataset} has {rows} payments; start_row must be "
                                             f"{rows} or less."}])
    return rows


def sse(event: str, data: Any, event_id: int | None = None) -> str:
    """Format one Server-Sent Event. ``data`` is written as a single line of JSON."""
    lines = [f"event: {event}"]
    if event_id is not None:
        lines.append(f"id: {event_id}")
    lines.append("data: " + json.dumps(data, separators=(",", ":")))
    return "\n".join(lines) + "\n\n"


def _score_one(dataset: str, model: str | None, payment: dict, saved: dict) -> dict:
    """Worker-thread part: score and save one replay payment, and note its id in ``saved`` straight away."""
    prediction = scoring.score_payment(dataset, {}, model=model, base_payment=payment, source="monitor")
    saved["id"] = prediction["id"]
    return prediction


def _error_event(error: Exception) -> str:
    """The ``error`` event for a failure while streaming (no internals are shown, as everywhere else)."""
    if isinstance(error, model_registry.ModelUnavailable):
        logger.error("monitor: model unavailable: %s", error)
        return sse("error", {"code": "model_unavailable", "message": "This model is not available right now. "
                                                                     "Try another model or try again later."})
    if isinstance(error, (ApiError, KeyError, feature_builder.InputError)):
        logger.warning("monitor: scoring failed: %s", error)
        return sse("error", {"code": "validation_error", "message": "A replayed payment could not be scored."})
    logger.error("monitor: unexpected error while scoring", exc_info=error)
    return sse("error", {"code": "internal_error", "message": "Something went wrong on the server. "
                                                              "Please try again."})


async def stream(dataset: str, model: str | None, interval_ms: int, start_row: int, is_disconnected: DisconnectCheck,
                 *, heartbeat_seconds: float = HEARTBEAT_SECONDS) -> AsyncIterator[str]:
    """Yield the SSE text of the replay from ``start_row`` on, one payment every ``interval_ms``.

    ``is_disconnected`` is an awaitable returning True once the client has gone (``request.is_disconnected``).
    The first payment is sent at once; the cadence then stays at ``interval_ms`` even when scoring takes a while
    (it never tries to catch up in a burst). The replay file is read in a worker thread.
    """
    loop = asyncio.get_running_loop()
    # The shared tuple, not ``data_pack.replay``'s deep copy of 3,000 payments: scoring only reads them.
    payments = await run_in_threadpool(data_pack.replay_view, dataset)
    total = len(payments)
    saved: dict[str, int | None] = {"id": None}     # id of a payment scored but not yet handed to the client
    last_write = loop.time()
    due = loop.time()
    sent = 0
    yield ": stream open\n\n"
    try:
        for position in range(start_row, total):
            # Wait for the next time slot in short slices: each slice checks for a gone client and for the
            # heartbeat, so a 5 second interval neither delays a stop nor leaves the connection silent.
            while True:
                if await is_disconnected():
                    return
                now = loop.time()
                if now - last_write >= heartbeat_seconds:
                    yield ": heartbeat\n\n"
                    last_write = now
                remaining = due - now
                if remaining <= 0:
                    break
                until_heartbeat = max(heartbeat_seconds - (now - last_write), 0.001)
                await asyncio.sleep(min(remaining, POLL_SECONDS, until_heartbeat))

            try:
                prediction = await run_in_threadpool(_score_one, dataset, model, payments[position], saved)
            except Exception as error:  # noqa: BLE001 - headers are already sent: the only way to tell is an event
                yield _error_event(error)
                return
            if await is_disconnected():
                return                                  # the finally block removes the unsent payment
            saved["id"] = None                          # from here on the client owns it
            yield sse("prediction", prediction, event_id=position)
            sent += 1
            last_write = loop.time()
            due = max(due + interval_ms / 1000.0, last_write)
        yield sse("end", {"rows_sent": sent, "total_rows": total})
    finally:
        if saved["id"] is not None:
            # Scored in the worker thread but never delivered (the client left): do not keep it.
            db.delete_prediction(saved["id"])
            logger.info("monitor: removed undelivered prediction %s after disconnect", saved["id"])
