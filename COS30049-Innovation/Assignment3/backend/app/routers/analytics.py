"""Analytics endpoints: the overview of saved predictions and the Assignment 2 metrics of every model."""

from __future__ import annotations

from fastapi import APIRouter, Query

from app.schemas.analytics import AllDatasetModels, DatasetModels, Overview
from app.schemas.common import error_responses
from app.schemas.predictions import Source
from app import db
from app.services import analytics, data_pack

router = APIRouter(prefix="/api/analytics", tags=["analytics"])


@router.get(
    "/overview",
    response_model=Overview,
    response_model_exclude_unset=True,
    summary="KPIs and chart data of the saved predictions",
    description="Everything the Overview page draws, for the saved predictions of **one dataset** (datasets are "
                "never mixed). `source`, `from` and `to` (ISO 8601 times, UTC when no zone is given; both "
                "inclusive) narrow the predictions. `category_field` picks the category input for "
                "`by_category`; the default is `ProductCategory` (Xente), `category` (Sparkov, BankSim) or the "
                "dataset's first category input, and `by_category` is null for datasets without one "
                "(`ulb`, `ieee_cis`).\n\n"
                "* `timeseries`: predictions per minute, oldest first, at most the latest 500 minutes with data.\n"
                "* `scatter`: the latest 2,000 predictions that have an amount, oldest first. Each point "
                "has a `category`: its value of the input named in `by_category.field` (null when the dataset has "
                "no category input or the result has no value), so a page can filter the points itself.\n"
                "* `score_histogram`: `score_ratio` (score / threshold, 1 = at the threshold) in fixed bins; the "
                "last bin is open-ended. Both arrays are empty when nothing was scored.\n"
                "* With no saved predictions every number is 0 and every list is empty.",
    responses=error_responses(404, 422),
)
def get_overview(
    score_bins: str | None = Query(default=None, max_length=40),
    dataset: str = Query(min_length=1, description="Dataset key, e.g. `xente`.", examples=["xente"]),
    source: Source | None = Query(default=None, description="Only predictions from this source."),
    time_from: str | None = Query(default=None, alias="from", max_length=40,
                                  description="Earliest `created_at`, ISO 8601, e.g. `2026-11-12T08:00:00Z`."),
    time_to: str | None = Query(default=None, alias="to", max_length=40, description="Latest `created_at`."),
    category_field: str | None = Query(default=None, max_length=60,
                                       description="Category input for `by_category`, e.g. `ProductCategory`."),
) -> dict:
    """Return the KPIs and chart data of one dataset."""
    return analytics.overview(dataset, source=source, time_from=time_from, time_to=time_to,
                              category_field=category_field, score_bins=score_bins)


@router.get("/review-patterns")
def review_patterns(dataset: str = Query(min_length=1), source: Source | None = None,
                    time_from: str | None = Query(None, alias="from"), time_to: str | None = Query(None, alias="to")):
    """Risk-to-review flows and flagged check times (Monday 00:00 UTC = slot 0)."""
    data_pack.dataset(dataset)
    start, end = analytics.parse_time_range(time_from, time_to)
    return {"dataset": dataset, **db.review_patterns(dataset=dataset, source=source, created_from=start, created_to=end)}


@router.get(
    "/models",
    response_model=DatasetModels | AllDatasetModels,
    summary="Assignment 2 metrics of every model",
    description="The metrics Assignment 2 logged for every model of the dataset: classifiers, clustering, "
                "anomaly models and the expected-amount regressor (regression metrics such as `mae_amount`), "
                "final model first. Nothing is scored. A metric Assignment 2 did not log is null.\n\n"
                "Without `dataset` the answer is `{\"datasets\": [...]}` with the same content for every "
                "dataset (real datasets first), which is what the F1 heat map of dataset by model needs. "
                "With `dataset` the answer is `{\"dataset\", \"dataset_name\", \"models\": [...]}`.",
    responses=error_responses(404),
)
def get_models(
    dataset: str | None = Query(default=None, description="Dataset key; leave out for every dataset.",
                                examples=["xente"]),
) -> dict:
    """Return the Assignment 2 metrics of one dataset, or of all datasets."""
    return analytics.model_metrics(dataset) if dataset else analytics.all_model_metrics()
