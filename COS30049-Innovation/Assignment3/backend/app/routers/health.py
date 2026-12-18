"""``GET /api/health``: is the server up, which models are in memory, what state is the chatbot in."""

from __future__ import annotations

from fastapi import APIRouter, Request

from app.schemas.common import error_responses
from app.schemas.health import HealthResponse
from app.services import model_registry

router = APIRouter(prefix="/api", tags=["health"])


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Service status",
    description="Reports that the server is running, its version, which models are currently loaded in "
                "memory (models load on first use, so the list is empty right after start-up) and the state of "
                "the optional chatbot (`off`, `loading`, `ready` or `failed`).",
    responses=error_responses(),
)
def health(request: Request) -> dict:
    """Return the service status. Never loads a model."""
    return {
        "status": "ok",
        "version": request.app.state.settings.version,
        "loaded_models": model_registry.loaded(),
        # The chatbot package updates app.state.assistant_status; until it exists the assistant is off.
        "assistant": getattr(request.app.state, "assistant_status", "off"),
    }
