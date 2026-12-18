"""Prediction endpoints: score a payment, compare models, and manage the saved results (review queue)."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, Path, Query, Request, Response

from app.schemas.common import error_responses
from app.schemas.predictions import (CompareRequest, CompareResponse, Prediction, PredictionPage,
                                     PredictionRequest, ReviewRequest, ReviewStatus, RiskLevel, Source)
from app.schemas.predictions import ScenarioRequest, ScenarioResult
from app.services import auth, scoring, scenarios

router = APIRouter(prefix="/api/predictions", tags=["predictions"])

# `{prediction_id:int}` only matches digits, so fixed paths added later (such as /api/predictions/export in
# another router module) are never mistaken for an id. `le` stays inside PostgreSQL's BIGINT range.
PredictionId = Path(ge=1, le=2**63 - 1, description="Id of a saved result.", examples=[17])


@router.post(
    "",
    status_code=201,
    response_model=Prediction,
    response_model_exclude_unset=True,
    summary="Score one payment and save it",
    description="Scores the payment with one model (the dataset's final model when `model` is null), saves the "
                "result and returns it. Send the dataset's input fields (see `GET /api/datasets/{dataset}/schema`), "
                "or a `base_sample_id` to start from a stored sample and change only some fields. "
                "`ieee_cis` can only be scored from a sample.\n\n"
                "History (previous amounts, time since the last payment) comes from, in order: fields in the "
                "request, the server's own earlier results for the same `entity_id`, the sample's stored "
                "values, or none; `history_source` says which. A flag means *review this*, never *this is "
                "fraud*.",
    responses=error_responses(400, 404, 422, 503),
)
def create_prediction(body: PredictionRequest) -> dict:
    """Score a payment and save the result (201)."""
    return scoring.score_payment(body.dataset, body.fields, model=body.model, base_sample_id=body.base_sample_id,
                                 entity_id=body.entity_id)


@router.post(
    "/compare",
    response_model=CompareResponse,
    response_model_exclude_unset=True,
    summary="Score one payment with every model",
    description="Scores the payment with every classifier, clustering and anomaly model of the dataset, "
                "final model first. Nothing is saved. Scores of different kinds are comparable through "
                "`score_ratio` (score divided by the model's threshold). The first call for a dataset loads "
                "all its models and can take a few seconds.",
    responses=error_responses(400, 404, 422, 503),
)
def compare_prediction(body: CompareRequest) -> dict:
    """Score a payment with all models without saving."""
    return scoring.compare_payment(body.dataset, body.fields, base_sample_id=body.base_sample_id,
                                   entity_id=body.entity_id)


@router.get(
    "",
    response_model=PredictionPage,
    response_model_exclude_unset=True,
    summary="List saved results (review queue)",
    description="Saved results with filters, sorting and paging. `q` matches the entity ID or the analyst's "
                "note. `page` starts at 1; `page_size` is 1 to 200. Ties are broken by id.\n\n"
                "`from` and `to` (ISO 8601, UTC when no zone is given, both inclusive) keep results saved in "
                "that time range; `from` after `to` is a 422. `category_field` and `category_value` keep results "
                "whose saved input `category_field` equals `category_value` (for example "
                "`ProductCategory=airtime`). They are valid only together and only with `dataset`, and "
                "`category_field` must be a category input of that dataset (see `category_fields` in "
                "`GET /api/analytics/overview`); otherwise 422.",
    responses=error_responses(404, 422),
)
def list_predictions(
    score_bins: str | None = Query(default=None, max_length=40),
    utc_slot: int | None = Query(default=None, ge=0, le=167),
    min_ratio: float | None = Query(default=None, ge=0, le=1000, allow_inf_nan=False,
                                    description="Only results whose score is at least this multiple of their model's alert threshold (1 = the recommended cutoff)."),
    dataset: str | None = Query(default=None, description="Only this dataset."),
    risk_level: RiskLevel | None = Query(default=None),
    status: ReviewStatus | None = Query(default=None, description="Review status."),
    flagged: bool | None = Query(default=None, description="True: only flagged results."),
    source: Source | None = Query(default=None),
    batch_id: str | None = Query(default=None, max_length=100, description="Only this batch upload."),
    q: str | None = Query(default=None, max_length=100, description="Text in the entity ID or the note."),
    time_from: str | None = Query(default=None, alias="from", max_length=40,
                                  description="Earliest `created_at`, ISO 8601, e.g. `2026-11-12T08:00:00Z`."),
    time_to: str | None = Query(default=None, alias="to", max_length=40, description="Latest `created_at`."),
    category_field: str | None = Query(default=None, max_length=60,
                                       description="Category input to filter on, e.g. `ProductCategory`. "
                                                   "Needs `dataset` and `category_value`."),
    category_value: str | None = Query(default=None, min_length=1, max_length=200,
                                       description="Wanted value of `category_field`, e.g. `airtime`."),
    sort: Literal["created_at", "score", "score_ratio"] = Query(default="created_at"),
    order: Literal["asc", "desc"] = Query(default="desc"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=200),
) -> dict:
    """Return one page of saved results."""
    return scoring.list_predictions(dataset=dataset, risk_level=risk_level, status=status, flagged=flagged,
                                    source=source, batch_id=batch_id, q=q, sort=sort, order=order, page=page,
                                    page_size=page_size, time_from=time_from, time_to=time_to,
                                    category_field=category_field, category_value=category_value, score_bins=score_bins, utc_slot=utc_slot, min_ratio=min_ratio)


@router.get(
    "/{prediction_id:int}",
    response_model=Prediction,
    response_model_exclude_unset=True,
    summary="Get one saved result",
    description="Returns a saved result with its factors, explanation, extras and review state.",
    responses=error_responses(404, 422),
)
def get_prediction(prediction_id: int = PredictionId) -> dict:
    """Return one saved result (404 when it does not exist)."""
    return scoring.get_prediction(prediction_id)


@router.post("/{prediction_id:int}/scenario", response_model=ScenarioResult,
             responses=error_responses(404, 409, 422, 503))
def preview_scenario(body: ScenarioRequest, prediction_id: int = PredictionId) -> dict:
    """Rescore hypothetical numeric inputs against the saved case context. Read-only."""
    return scenarios.preview(prediction_id, body.fields)


@router.get("/{prediction_id:int}/agreement")
def saved_agreement(prediction_id: int = PredictionId) -> dict:
    return scenarios.compare_saved(prediction_id)


@router.get("/{prediction_id:int}/profiles")
def case_profiles(prediction_id: int = PredictionId) -> dict:
    """Numeric case profile and same-portfolio reference samples."""
    return scenarios.profiles(prediction_id)


@router.put(
    "/{prediction_id:int}/review",
    response_model=Prediction,
    response_model_exclude_unset=True,
    summary="Save the analyst's decision",
    description="Sets the review `status` (`new`, `confirmed_fraud`, `cleared`, `escalated`) and a note of at "
                "most 500 characters (trimmed), and records the review time. Analyst notes never change the "
                "dataset's labels. The signed-in user is recorded as `reviewed_by`.",
    responses=error_responses(400, 401, 404, 422),
)
def review_prediction(body: ReviewRequest, prediction_id: int = PredictionId,
                      user: dict = Depends(auth.require_user)) -> dict:
    """Save a review decision and return the updated result."""
    return scoring.review_prediction(prediction_id, body.status, body.note, reviewed_by=user["username"],
                                     expected=body.expected.model_dump() if body.expected else None)


@router.delete(
    "/{prediction_id:int}",
    status_code=204,
    summary="Delete a saved result",
    description="Permanently deletes one saved result. Returns no body. Administrators only.",
    responses=error_responses(401, 403, 404, 422),
)
def delete_prediction(request: Request, prediction_id: int = PredictionId,
                      admin: dict = Depends(auth.require_admin)) -> Response:
    """Delete a saved result (204; 404 when it does not exist). Recorded in the security log."""
    scoring.delete_prediction(prediction_id)
    auth.audit("prediction_deleted", actor=admin["username"], target=str(prediction_id),
               address=auth.client_address(request))
    return Response(status_code=204)
