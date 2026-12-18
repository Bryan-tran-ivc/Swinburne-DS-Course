"""Live monitor: a Server-Sent Events stream of replayed payments scored on the fly, and the replay's facts."""

from __future__ import annotations

from fastapi import APIRouter, Query, Request
from fastapi.responses import StreamingResponse

from app.schemas.common import error_responses
from app.schemas.monitor import MonitorStatus
from app.services import replay

router = APIRouter(prefix="/api/monitor", tags=["monitor"])

_STREAM_EXAMPLE = (
    ": stream open\n\n"
    "event: prediction\nid: 0\ndata: {\"id\":17,\"source\":\"monitor\",\"dataset\":\"xente\",\"score\":0.02,...}\n\n"
    "event: prediction\nid: 1\ndata: {\"id\":18,\"source\":\"monitor\",...}\n\n"
    ": heartbeat\n\n"
    "event: end\ndata: {\"rows_sent\":2,\"total_rows\":3000}\n\n")


@router.get(
    "/stream",
    response_class=StreamingResponse,
    summary="Live feed of replayed payments (Server-Sent Events)",
    description="Replays the dataset's recorded test-period payments in time order, starting at `start_row`, and "
                "scores each one with the chosen model (the final model when `model` is empty). Every payment "
                "is saved like any other result, with `source: \"monitor\"`, and sent as an event. Use it "
                "with the browser's `EventSource`.\n\n"
                "Events: `prediction` (data = a Prediction; its SSE `id` is the payment's position in the "
                "replay, counting from 0), `end` (after the last payment; data `{rows_sent, total_rows}`), "
                "`error` (scoring failed after the stream began; data `{code, message}`; the stream then "
                "closes), and a comment line `: heartbeat` after every 15 seconds of silence. The first payment "
                "arrives immediately and then one every `interval_ms`.\n\n"
                "**Pause and resume:** close the stream, and later open a new one with `start_row` = last "
                "received id + 1. A `start_row` equal to the number of replay rows ends the stream at once; a "
                "larger one is a 422. Closing the stream stops the work at once. Fraud is over-represented in "
                "the replay for demonstration (see `GET /api/monitor/status`).\n\n"
                "Invalid parameters are answered with a normal JSON error before the stream starts.",
    responses={
        200: {"description": "An open `text/event-stream`.", "content": {"text/event-stream": {
            "example": _STREAM_EXAMPLE}}},
        **error_responses(404, 422),
    },
)
async def stream_monitor(
    request: Request,
    dataset: str = Query(min_length=1, description="Dataset key, e.g. `xente`.", examples=["xente"]),
    model: str | None = Query(default=None, description="Model key; default is the dataset's final model."),
    interval_ms: int = Query(default=1000, ge=200, le=5000, description="Pause between payments, in milliseconds."),
    start_row: int = Query(default=0, ge=0, description="Position in the replay to start from (0 = the first)."),
) -> StreamingResponse:
    """Check the parameters, then open the event stream."""
    replay.check_stream_request(dataset, model or None, start_row)
    events = replay.stream(dataset, model or None, interval_ms, start_row, request.is_disconnected)
    # no-cache and X-Accel-Buffering keep browsers and proxies from holding events back.
    return StreamingResponse(events, media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@router.get(
    "/status",
    response_model=MonitorStatus,
    summary="Facts about a dataset's replay",
    description="How many payments the replay holds, how many of them are fraud, and the real fraud rate of the "
                "test period they came from. The `note` says in plain words that fraud is over-represented in "
                "the replay for demonstration, so the live flag rate must not be read as a real-world rate. "
                "Read from the catalogue; nothing is scored.",
    responses=error_responses(404),
)
def get_status(dataset: str = Query(min_length=1, description="Dataset key, e.g. `xente`.", examples=["xente"])
               ) -> dict:
    """Return the replay facts of one dataset."""
    return replay.status(dataset)
