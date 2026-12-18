"""Response model of ``GET /api/health``."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class HealthResponse(BaseModel):
    """Status of the service."""

    model_config = ConfigDict(json_schema_extra={"example": {
        "status": "ok", "version": "1.0.0", "loaded_models": ["xente/tuned_random_forest"], "assistant": "off"}})

    status: Literal["ok"] = Field(description="Always `ok` while the server answers.")
    version: str = Field(description="Version of the back end.")
    loaded_models: list[str] = Field(description="Models currently held in memory, as `dataset/model`. "
                                                 "Models load on first use, so this starts empty.")
    assistant: Literal["off", "loading", "ready", "failed"] = Field(description="State of the optional chatbot.")
