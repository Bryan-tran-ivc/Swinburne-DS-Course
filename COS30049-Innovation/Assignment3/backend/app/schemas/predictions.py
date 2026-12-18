"""Request and response models of the prediction endpoints (score, compare, list, review)."""

from __future__ import annotations

from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

RiskLevel = Literal["low", "medium", "high"]
ReviewStatus = Literal["new", "confirmed_fraud", "cleared", "escalated"]
Source = Literal["form", "batch", "monitor"]

# The example payment used in the documentation of several models (a typed Xente payment).
_XENTE_FIELDS = {"amount": 500000, "hour": 14, "weekday": 2, "ProviderId": "ProviderId_3",
                 "ProductId": "ProductId_15", "ProductCategory": "financial_services",
                 "ChannelId": "ChannelId_3", "PricingStrategy": "2"}
_MODEL_REF = {"key": "tuned_random_forest", "name": "Tuned Random Forest", "family": "classification",
              "is_final": True}


# ----------------------------------------------------------------------------- requests
class CompareRequest(BaseModel):
    """A payment to score. Used as it is by the compare endpoint; `PredictionRequest` adds the model."""

    model_config = ConfigDict(extra="forbid", json_schema_extra={"example": {
        "dataset": "xente", "base_sample_id": None, "entity_id": "ACC-1042", "fields": _XENTE_FIELDS}})

    dataset: str = Field(min_length=1, description="Dataset key, e.g. `xente`. See `GET /api/datasets`.")
    base_sample_id: int | None = Field(
        default=None, ge=1, description="Start from this stored sample (required for `ieee_cis`). Only the "
                                        "fields sent in `fields` are changed.")
    entity_id: Annotated[str, StringConstraints(strip_whitespace=True, max_length=100)] | None = Field(
        default=None, description="Account, card or customer the payment belongs to. The server uses its own "
                                  "earlier payments for the same ID as history.")
    fields: dict[str, Any] = Field(default_factory=dict, description="Input fields of the dataset (see the "
                                                                    "schema endpoint). Values of null are "
                                                                    "treated as not sent.")

    @field_validator("entity_id")
    @classmethod
    def _blank_entity_is_none(cls, value: str | None) -> str | None:
        """An empty or whitespace-only entity ID means 'no entity'."""
        return value or None


class PredictionRequest(CompareRequest):
    """Score one payment with one model and save the result."""

    model_config = ConfigDict(extra="forbid", json_schema_extra={"example": {
        "dataset": "xente", "model": None, "base_sample_id": None, "entity_id": "ACC-1042",
        "fields": _XENTE_FIELDS}})

    model: str | None = Field(default=None, description="Model key. Null means the dataset's final model. The "
                                                        "expected-amount regressor cannot be chosen.")


class ExpectedReview(BaseModel):
    status: ReviewStatus
    note: str
    reviewed_by: str | None = None
    reviewed_at: str | None = None


class ReviewRequest(BaseModel):
    """The analyst's decision about a saved result."""

    model_config = ConfigDict(extra="forbid", json_schema_extra={"example": {
        "status": "cleared", "note": "Customer confirmed by phone."}})

    status: ReviewStatus = Field(description="`new` (undecided), `confirmed_fraud`, `cleared` or `escalated`.")
    expected: ExpectedReview | None = None
    note: Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)] = Field(
        default="", description="Free text, trimmed, at most 500 characters. Never changes dataset labels.")


# ----------------------------------------------------------------------------- response parts
class ModelRef(BaseModel):
    """Short description of a model."""

    key: str
    name: str
    family: Literal["classification", "clustering", "anomaly", "regression"]
    is_final: bool


class Factor(BaseModel):
    """One input that moved the score (Assignment 2's swap-to-typical method)."""

    field: str = Field(description="Input field name (for `ieee_cis`, a model column name).")
    label: str = Field(description="Plain-English name, without an article, e.g. `Amount` or `input V258`.")
    direction: Literal["raised", "lowered"] = Field(description="Whether the input raised or lowered the score.")
    delta: float = Field(description="Score with the real value minus score with the typical value.")


class ScenarioRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    fields: dict[str, Any] = Field(default_factory=dict, max_length=8)


class ScoreStep(BaseModel):
    label: str
    delta: float


class ScenarioResult(BaseModel):
    dataset: str
    score: float
    risk_level: RiskLevel
    factors: list[Factor]
    reference_score: float
    steps: list[ScoreStep]


class Explanation(BaseModel):
    """The text shown to the analyst."""

    text: str
    source: Literal["template", "assistant"] = Field(description="Where the text came from.")


class ExpectedAmount(BaseModel):
    """What the regressor expects a normal payment of this customer to be (xente, sparkov, banksim)."""

    expected: float
    actual: float
    ratio: float | None = Field(description="actual / expected; null when the expected amount is 0.")
    currency: str | None


class ClusterInfo(BaseModel):
    """The KMeans group of the payment."""

    group: int = Field(description="1-based group number (as in Assignment 2's cluster profiles).")
    distance: float
    threshold: float
    flagged: bool = Field(description="Distance at or above the KMeans threshold.")


class Extras(BaseModel):
    """Optional extra results; a key is missing when the dataset does not have it."""

    expected_amount: ExpectedAmount | None = None
    cluster: ClusterInfo | None = None


class Warning_(BaseModel):
    """A valid value outside the training range."""

    field: str
    message: str


class Review(BaseModel):
    """The analyst's decision."""

    status: ReviewStatus
    note: str
    reviewed_at: str | None
    reviewed_by: str | None = Field(default=None, description="Username of whoever saved the decision.")


class Prediction(BaseModel):
    """One scored payment (also saved, unless it came from the compare endpoint)."""

    model_config = ConfigDict(json_schema_extra={"example": {
        "id": 17, "created_at": "2026-11-12T08:15:30Z", "source": "form", "dataset": "xente",
        "dataset_name": "Xente mobile money", "model": _MODEL_REF, "score": 0.91, "score_kind": "probability",
        "threshold": 0.5824, "high_threshold": 0.7912, "score_ratio": 1.56, "flagged": True,
        "risk_level": "high",
        "factors": [{"field": "amount", "label": "Amount", "direction": "raised", "delta": 0.62}],
        "explanation": {"text": "High risk: the score 91.00% is at or above the review threshold 58.24%, so this "
                                "payment is flagged for review. ...", "source": "template"},
        "extras": {"expected_amount": {"expected": 1200.0, "actual": 500000.0, "ratio": 416.7, "currency": "UGX"},
                   "cluster": {"group": 2, "distance": 51.2, "threshold": 42.8, "flagged": True}},
        "inputs": {"amount": 500000, "hour": 14}, "warnings": [], "history_source": "none",
        "entity_id": "ACC-1042", "base_sample_id": None, "actual_label": None, "batch_id": None,
        "review": {"status": "new", "note": "", "reviewed_at": None, "reviewed_by": None}, "latency_ms": 41,
        "created_by": "analyst"}})

    id: int
    created_at: str = Field(description="UTC time, ISO 8601.")
    source: Source = Field(description="`form`, `batch` (CSV upload) or `monitor` (live replay).")
    dataset: str
    dataset_name: str
    model: ModelRef
    score: float
    score_kind: str
    threshold: float
    high_threshold: float
    score_ratio: float = Field(description="score / threshold: comparable across score kinds.")
    flagged: bool = Field(description="True when the score is at or above the threshold: 'review this', "
                                      "never 'this is fraud'.")
    risk_level: RiskLevel
    factors: list[Factor] = Field(description="Up to three, strongest first.")
    explanation: Explanation
    extras: Extras
    inputs: dict[str, Any] = Field(description="The payment as user-facing input values.")
    warnings: list[Warning_]
    history_source: Literal["provided", "server", "sample", "none"]
    entity_id: str | None
    base_sample_id: int | None
    actual_label: Literal["fraud", "legit"] | None = Field(
        description="Only for an unchanged sample or replayed payment, for demonstration.")
    batch_id: str | None
    review: Review
    latency_ms: int
    created_by: str | None = Field(default=None, description="Username of whoever scored and saved the payment "
                                                             "(for the live monitor: whoever started it).")


class PredictionPage(BaseModel):
    """One page of the review queue."""

    items: list[Prediction]
    total: int = Field(description="Number of saved results matching the filters, over all pages.")
    page: int
    page_size: int


# ----------------------------------------------------------------------------- compare response
class CompareResult(BaseModel):
    """The result of one model in a comparison."""

    model: ModelRef
    score: float
    score_kind: str
    threshold: float
    score_ratio: float
    flagged: bool
    risk_level: RiskLevel


class CompareResponse(BaseModel):
    """One payment scored with every model of its dataset (not saved)."""

    model_config = ConfigDict(json_schema_extra={"example": {
        "dataset": "xente",
        "results": [{"model": _MODEL_REF, "score": 0.91, "score_kind": "probability", "threshold": 0.5824,
                     "score_ratio": 1.56, "flagged": True, "risk_level": "high"}],
        "extras": {}, "warnings": [], "latency_ms": 180}})

    dataset: str
    results: list[CompareResult] = Field(description="The dataset's final model first, then the others in "
                                                     "catalogue order.")
    extras: Extras
    warnings: list[Warning_]
    latency_ms: int
