"""Download saved predictions as a CSV file (``GET /api/predictions/export``)."""

from __future__ import annotations

from fastapi import APIRouter, Query
from fastapi.responses import StreamingResponse

from app.schemas.common import error_responses
from app.schemas.predictions import ReviewStatus, RiskLevel, Source
from app.services import export as export_service

router = APIRouter(prefix="/api/predictions", tags=["predictions"])

_CSV_EXAMPLE = (
    "id,created_at,source,dataset,model_key,model_name,score,threshold,score_ratio,flagged,risk_level,"
    "top_factors,explanation,review_status,note,reviewed_at,entity_id,batch_id,actual_label,input_amount,"
    "input_hour\r\n"
    "17,2026-11-12T08:15:30Z,form,xente,tuned_random_forest,Tuned Random Forest,0.91,0.5824,1.56,true,high,"
    "Amount raised (+0.62),High risk: ...,new,,,ACC-1042,,,500000.0,14\r\n")


@router.get(
    "/export",
    response_class=StreamingResponse,
    summary="Download saved results as CSV",
    description="Streams every saved result that matches the filters (the same filters as "
                "`GET /api/predictions`, including `from`, `to`, `category_field` and `category_value`, without paging), newest first, as a UTF-8 CSV file. The answer is an "
                "attachment named `fraudlens-predictions-<dataset or all>-<UTC time>.csv`.\n\n"
                "Columns: `id`, `created_at`, `source`, `dataset`, `model_key`, `model_name`, `score`, "
                "`threshold`, `score_ratio`, `flagged`, `risk_level`, `top_factors` (text), `explanation`, "
                "`review_status`, `note`, `reviewed_at`, `entity_id`, `batch_id`, `actual_label`, then one "
                "`input_<name>` column per input field found in the rows. A text cell that starts with `=`, "
                "`+`, `-` or `@` gets a leading apostrophe so a spreadsheet cannot run it as a formula; numeric "
                "columns are never changed. An empty result still returns the header row.",
    responses={
        200: {"description": "The CSV file.", "content": {"text/csv": {"example": _CSV_EXAMPLE}},
              "headers": {"Content-Disposition": {
                  "description": "Attachment with the file name.",
                  "schema": {"type": "string", "example": 'attachment; filename="fraudlens-predictions-xente-'
                                                          '20261112-081530.csv"'}}}},
        **error_responses(404, 422),
    },
)
def export_predictions(
    score_bins: str | None = Query(default=None, max_length=40),
    utc_slot: int | None = Query(default=None, ge=0, le=167),
    prediction_id: int | None = Query(default=None, ge=1, le=2**63 - 1),
    min_ratio: float | None = Query(default=None, ge=0, le=1000, allow_inf_nan=False),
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
                                       description="Category input to filter on. Needs `dataset` and "
                                                   "`category_value`."),
    category_value: str | None = Query(default=None, min_length=1, max_length=200,
                                       description="Wanted value of `category_field`."),
) -> StreamingResponse:
    """Stream the matching saved results as a CSV attachment."""
    filename, chunks = export_service.open_export(dataset=dataset, risk_level=risk_level, status=status,
                                                  flagged=flagged, source=source, batch_id=batch_id, q=q,
                                                  time_from=time_from, time_to=time_to,
                                                  category_field=category_field, category_value=category_value,
                                                  score_bins=score_bins, prediction_id=prediction_id, utc_slot=utc_slot,
                                                  min_ratio=min_ratio)
    return StreamingResponse(chunks, media_type="text/csv; charset=utf-8",
                             headers={"Content-Disposition": f'attachment; filename="{filename}"'})
