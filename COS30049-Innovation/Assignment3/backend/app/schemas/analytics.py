"""Response models of the analytics endpoints: the overview of saved predictions and the Assignment 2 model metrics."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.batch import RiskCounts
from app.schemas.predictions import RiskLevel


# ----------------------------------------------------------------------------- overview
class Kpis(BaseModel):
    """The headline numbers of the saved predictions that match the filters."""

    scored: int
    flagged: int
    flag_rate: float = Field(description="flagged / scored, 0 to 1 (0 when nothing was scored).")
    unreviewed_high: int = Field(description="High-risk results whose review status is still `new`.")
    median_latency_ms: float = Field(description="Median time to score one payment (0 when nothing was scored).")


class TimePoint(BaseModel):
    """Predictions saved in one minute."""

    t: str = Field(description="Start of the minute, UTC, e.g. `2026-11-12T08:15:00Z`.")
    scored: int
    flagged: int


class CategoryCount(BaseModel):
    """Predictions for one value of the category field."""

    value: str
    scored: int
    flagged: int


class ByCategory(BaseModel):
    """Flagged and scored counts per value of one category input."""

    field: str = Field(description="The category input used, e.g. `ProductCategory`.")
    label: str = Field(description="Its display name.")
    items: list[CategoryCount] = Field(description="The 25 most common values, most common first.")


class CategoryField(BaseModel):
    """A category input the caller may pass as `category_field`."""

    name: str
    label: str


class ScatterPoint(BaseModel):
    """One saved payment: amount against score ratio."""

    id: int = Field(description="Prediction id: `GET /api/predictions/{id}` opens it.")
    amount: float
    score_ratio: float
    risk_level: RiskLevel
    category: str | None = Field(default=None, description="Value of the `by_category.field` input for this result "
                                                           "(null when the dataset has no category input or the "
                                                           "result has no value for it).")


class ScoreHistogram(BaseModel):
    """Counts of `score_ratio` in fixed bins. Both arrays are empty when nothing was scored."""

    bin_edges: list[float] = Field(description="Lower edge of each bin. Bin i holds ratios from bin_edges[i] up to "
                                               "(not including) bin_edges[i+1]; the last bin has no upper limit.")
    counts: list[int] = Field(description="Same length as `bin_edges`.")


class Overview(BaseModel):
    """KPIs and chart data of the saved predictions of one dataset."""

    model_config = ConfigDict(json_schema_extra={"example": {
        "dataset": "xente",
        "kpis": {"scored": 12, "flagged": 3, "flag_rate": 0.25, "unreviewed_high": 2, "median_latency_ms": 171.0},
        "timeseries": [{"t": "2026-11-12T08:15:00Z", "scored": 4, "flagged": 1}],
        "by_category": {"field": "ProductCategory", "label": "Product category",
                        "items": [{"value": "airtime", "scored": 10, "flagged": 1}]},
        "category_fields": [{"name": "ProductCategory", "label": "Product category"}],
        "scatter": [{"id": 17, "amount": 500000.0, "score_ratio": 1.56, "risk_level": "high",
                     "category": "airtime"}],
        "score_histogram": {"bin_edges": [0, 0.1, 0.25, 0.5, 0.75, 1, 1.5, 2, 3, 5, 10],
                            "counts": [1, 0, 2, 0, 3, 1, 1, 2, 1, 0, 1]},
        "by_risk_level": {"low": 9, "medium": 1, "high": 2}}})

    dataset: str
    kpis: Kpis
    timeseries: list[TimePoint] = Field(description="Per minute, oldest first, at most the latest 500 minutes "
                                                    "that have data.")
    by_category: ByCategory | None = Field(description="Null when the dataset has no category input.")
    category_fields: list[CategoryField] = Field(description="Category inputs usable as `category_field` "
                                                             "(empty for ulb and ieee_cis).")
    scatter: list[ScatterPoint] = Field(description="The latest 2,000 results that have an amount, oldest first.")
    score_histogram: ScoreHistogram
    brush_histogram: ScoreHistogram | None = None
    by_risk_level: RiskCounts


# ----------------------------------------------------------------------------- Assignment 2 metrics
class ModelMetrics(BaseModel):
    """Assignment 2 results of one model."""

    model_config = ConfigDict(json_schema_extra={"example": {
        "key": "tuned_random_forest", "name": "Tuned Random Forest", "family": "classification",
        "is_final": True, "score_kind": "probability", "threshold": 0.5824,
        "description": "Grid-searched Random Forest on one-hot categories, Amount and Value.",
        "validation": {"precision": None, "recall": None, "f1": None, "pr_auc": 0.4587},
        "test": {"precision": 1.0, "recall": 0.7273, "f1": 0.8421, "pr_auc": 0.9692}}})

    key: str
    name: str
    family: Literal["classification", "clustering", "anomaly", "regression"]
    is_final: bool
    score_kind: str = Field(description="`probability`, `distance`, `anomaly` or `money` (the regressor).")
    threshold: float | None = Field(description="Alert threshold chosen on validation data; null for the regressor.")
    description: str
    validation: dict[str, Any] = Field(description="Metrics on the validation split, as Assignment 2 logged them. "
                                                   "A metric it did not log is null. The regressor has "
                                                   "regression metrics (`mae_amount`, `r2_log`, ...) instead.")
    test: dict[str, Any] = Field(description="The same on the test split.")


class DatasetModels(BaseModel):
    """Every model of one dataset, the final model first."""

    dataset: str
    dataset_name: str
    models: list[ModelMetrics]


class AllDatasetModels(BaseModel):
    """Every dataset with its models (for the F1 heat map of dataset by model)."""

    datasets: list[DatasetModels] = Field(description="Real datasets first, then synthetic ones.")
