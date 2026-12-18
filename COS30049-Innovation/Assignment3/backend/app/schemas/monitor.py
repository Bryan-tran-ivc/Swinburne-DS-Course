"""Response model of ``GET /api/monitor/status`` (the stream itself is Server-Sent Events, not JSON)."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class MonitorStatus(BaseModel):
    """Facts about the replay a dataset's live monitor plays."""

    model_config = ConfigDict(json_schema_extra={"example": {
        "dataset": "xente", "rows": 3000, "frauds": 66, "replay_fraud_rate": 0.022,
        "true_test_fraud_rate": 0.00345,
        "note": "Fraud is over-represented in this replay for demonstration: 2.2% of the replayed payments are "
                "fraud, against 0.345% in the real test period."}})

    dataset: str
    rows: int = Field(description="Payments in the replay; valid `start_row` values are 0 up to this number.")
    frauds: int = Field(description="Replayed payments whose recorded label is fraud.")
    replay_fraud_rate: float = Field(description="frauds / rows.")
    true_test_fraud_rate: float = Field(description="Fraud rate of the real test period the replay was drawn from.")
    note: str = Field(description="Plain-words warning that fraud is over-represented in the replay.")
