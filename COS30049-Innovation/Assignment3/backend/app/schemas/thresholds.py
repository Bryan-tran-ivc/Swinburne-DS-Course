"""Response model of the threshold explorer (``GET /api/thresholds/{dataset}``)."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class ThresholdResult(BaseModel):
    """What a threshold would have done on the validation payments."""

    alerts: int = Field(description="Payments with a score at or above the threshold.")
    tp: int = Field(description="Alerts that are fraud.")
    fp: int = Field(description="Alerts that are not fraud.")
    fn: int = Field(description="Fraud that did not alert.")
    tn: int = Field(description="Non-fraud that did not alert.")
    precision: float = Field(description="tp / alerts (0 when there are no alerts).")
    recall: float = Field(description="tp / all fraud (0 when there is no fraud).")
    f1: float = Field(description="Harmonic mean of precision and recall (0 when both are 0).")


class Curve(BaseModel):
    """Precision, recall and alerts at up to 200 thresholds, ascending."""

    thresholds: list[float]
    precision: list[float]
    recall: list[float]
    alerts: list[int]


class Histogram(BaseModel):
    """Validation scores in equal-width bins, split by label."""

    bin_edges: list[float] = Field(description="Bin i covers bin_edges[i] up to bin_edges[i+1]; there is one more "
                                               "edge than counts. Scores above the last edge are counted in the "
                                               "last bin.")
    legit: list[int]
    fraud: list[int]


class ScoreRange(BaseModel):
    """Smallest and largest validation score of the model (useful limits for a slider)."""

    min: float
    max: float


class ThresholdExplorer(BaseModel):
    """Precision, recall and alert counts of one model at a chosen threshold. Validation scores only."""

    model_config = ConfigDict(json_schema_extra={"example": {
        "dataset": "xente", "model": "tuned_random_forest", "model_name": "Tuned Random Forest",
        "score_kind": "probability", "default_threshold": 0.5824, "threshold": 0.4,
        "at_threshold": {"alerts": 20, "tp": 16, "fp": 4, "fn": 20, "tn": 19092, "precision": 0.8,
                         "recall": 0.4444, "f1": 0.5714},
        "at_default": {"alerts": 14, "tp": 13, "fp": 1, "fn": 23, "tn": 19095, "precision": 0.9286,
                       "recall": 0.3611, "f1": 0.52},
        "curve": {"thresholds": [0.1, 0.4], "precision": [0.2, 0.8], "recall": [0.9, 0.44], "alerts": [160, 20]},
        "histogram": {"bin_edges": [0.0, 0.5, 1.0], "legit": [19000, 96], "fraud": [10, 26]},
        "score_range": {"min": 0.0, "max": 0.94}, "validation_rows": 19132, "validation_frauds": 36}})

    dataset: str
    model: str
    model_name: str
    score_kind: str
    default_threshold: float = Field(description="The model's own alert threshold, chosen in Assignment 2.")
    threshold: float = Field(description="The threshold evaluated in `at_threshold` (the default when not sent).")
    at_threshold: ThresholdResult
    at_default: ThresholdResult
    curve: Curve
    histogram: Histogram
    score_range: ScoreRange
    validation_rows: int
    validation_frauds: int
