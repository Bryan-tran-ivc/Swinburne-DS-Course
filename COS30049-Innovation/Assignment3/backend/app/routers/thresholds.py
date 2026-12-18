"""Threshold explorer endpoint (``GET /api/thresholds/{dataset}``)."""

from __future__ import annotations

from fastapi import APIRouter, Path, Query

from app.schemas.common import error_responses
from app.schemas.thresholds import ThresholdExplorer
from app.services import thresholds

router = APIRouter(prefix="/api/thresholds", tags=["thresholds"])


@router.get(
    "/{dataset}",
    response_model=ThresholdExplorer,
    summary="Precision, recall and alerts at a threshold",
    description="Shows what an alert threshold would have done on the **validation** payments of the dataset "
                "(never test data, never the predictions saved by the app). A payment alerts when its score is "
                "at or above the threshold.\n\n"
                "`model` defaults to the dataset's final model and `threshold` to that model's own threshold. "
                "The answer holds the counts, precision, recall and F1 at the chosen threshold (`at_threshold`) "
                "and at the model's own (`at_default`), a precision/recall/alerts `curve` of at most 200 "
                "thresholds chosen from score quantiles (so the rare-fraud region keeps its detail), and a "
                "score `histogram` split by label. It works for probability, distance and anomaly scores. "
                "`threshold` must be a finite number (422 otherwise); values outside the score range are fine "
                "(no alerts, or every payment alerts).\n\n"
                "This endpoint only reads: it changes nothing that is stored, and the first call per model "
                "prepares a cache that makes later calls fast.",
    responses=error_responses(404, 422),
)
def get_thresholds(
    dataset: str = Path(description="Dataset key, e.g. `xente`.", examples=["xente"]),
    model: str | None = Query(default=None, description="Model key; default is the dataset's final model.",
                              examples=["tuned_random_forest"]),
    threshold: float | None = Query(default=None, description="Threshold to evaluate; default is the model's own.",
                                    examples=[0.4]),
) -> dict:
    """Return the threshold analysis of one model on the validation split."""
    return thresholds.explore(dataset, model or None, threshold)
