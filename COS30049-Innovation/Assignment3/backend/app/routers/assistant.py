"""Assistant endpoints: ask about a saved result, and check whether the language model is loaded."""

from __future__ import annotations

from fastapi import APIRouter, Request

from app.schemas.assistant import AssistantStatus, ChatRequest, ChatResponse
from app.schemas.common import error_responses
from app.services import assistant, scoring

router = APIRouter(prefix="/api/assistant", tags=["assistant"])


@router.post(
    "/chat",
    response_model=ChatResponse,
    summary="Ask the assistant about a saved result",
    description="Answers one question with the language model, optionally about a saved result (`prediction_id`). "
                "Common definitions can be returned from the cited library. When generation is unavailable, busy, too "
                "slow or gives an empty answer, the request is a 503 `assistant_unavailable` with a reason. An "
                "answer that fails Assignment 2's fact check is still returned, with what was wrong in "
                "`warnings`. Each question is answered on its own. A flag means *review this*, never *this is "
                "fraud*.",
    responses=error_responses(400, 404, 422, 503),
)
def chat(body: ChatRequest, request: Request) -> dict:
    """Answer one question (404 when the saved result does not exist)."""
    prediction = scoring.get_prediction(body.prediction_id) if body.prediction_id is not None else None
    return assistant.get(request.app).answer(prediction, body.message)


@router.get(
    "/status",
    response_model=AssistantStatus,
    summary="State of the language model",
    description="`off` (the default), `loading`, `ready` or `failed`, with a one-sentence reason and the model's "
                "name. The chat answers only in `ready`. Never loads the model.",
    responses=error_responses(),
)
def status(request: Request) -> dict:
    """Return the assistant's state."""
    return assistant.get(request.app).info()
