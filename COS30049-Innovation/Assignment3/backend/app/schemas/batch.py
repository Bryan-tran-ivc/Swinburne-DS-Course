"""Response model of the batch CSV upload (``POST /api/predictions/batch``)."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.predictions import Prediction


class RiskCounts(BaseModel):
    """How many results fall in each risk level (all three keys are always present)."""

    low: int
    medium: int
    high: int


class BatchSummary(BaseModel):
    """Totals of one uploaded file."""

    rows: int = Field(description="Number of data rows scored (the header is not counted).")
    flagged: int = Field(description="Rows at or above their model's threshold: 'review this', not 'fraud'.")
    by_risk_level: RiskCounts


class BatchResponse(BaseModel):
    """Every row of an accepted upload, scored and saved with ``source: "batch"`` and one ``batch_id``."""

    model_config = ConfigDict(json_schema_extra={"example": {
        "batch_id": "b-20261112-081530",
        "summary": {"rows": 120, "flagged": 9, "by_risk_level": {"low": 111, "medium": 5, "high": 4}},
        "items": ["...120 Prediction objects, in file order..."]}})

    batch_id: str = Field(description="Use it as the `batch_id` filter of `GET /api/predictions`.")
    summary: BatchSummary
    items: list[Prediction] = Field(description="One Prediction per data row, in file order.")
