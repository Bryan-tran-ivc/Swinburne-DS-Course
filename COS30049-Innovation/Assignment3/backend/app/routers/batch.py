"""Batch upload: score many payments from one CSV file (``POST /api/predictions/batch``)."""

from __future__ import annotations

from fastapi import APIRouter, File, Form, UploadFile

from app.schemas.batch import BatchResponse
from app.schemas.common import ErrorResponse, error_responses
from app.services import batch as batch_service

router = APIRouter(prefix="/api/predictions", tags=["predictions"])

_ROW_ERROR_EXAMPLE = {"error": {
    "code": "validation_error", "message": "2 problems in 2 rows. Nothing was scored.",
    "rows": [{"row": 3, "field": "hour", "message": "Hour must be between 0 and 24."},
             {"row": 7, "field": "ProviderId", "message": "Choose one of the listed values."}]}}
_BATCH_ERRORS = error_responses(400, 404, 422, 503)
_BATCH_ERRORS[422] = {**_BATCH_ERRORS[422], "description": "Invalid rows (`error.rows`, at most 200 listed), an "
                      "unknown column (`error.fields`), or an invalid `model`. Nothing was scored or saved.",
                      "content": {"application/json": {"example": _ROW_ERROR_EXAMPLE}}}
_BATCH_ERRORS[413] = {"model": ErrorResponse, "description": "The file is over 2 MB or has more than 2,000 data rows.",
                      "content": {"application/json": {"example": {"error": {
                          "code": "file_too_large",
                          "message": "The file has 2,500 data rows; the limit is 2,000. Split it up."}}}}}
_BATCH_ERRORS[400]["description"] = "Empty file, not UTF-8, not readable as CSV, or no usable header."


@router.post(
    "/batch",
    status_code=201,
    response_model=BatchResponse,
    response_model_exclude_unset=True,
    summary="Score a CSV file of payments",
    description="Upload a UTF-8 CSV file (multipart form field `file`, at most 2 MB and 2,000 data rows) with a "
                "header row. The columns are the dataset's input field names (see "
                "`GET /api/datasets/{dataset}/schema`) plus the optional `entity_id` and `base_sample_id`; an "
                "empty cell means *not sent*. `ieee_cis` rows need `base_sample_id`. Any other column is "
                "rejected.\n\n"
                "**All or nothing:** every row is validated before any row is scored. If any row is invalid the "
                "answer is 422 with `error.rows` (row 1 is the first data row; at most 200 problems are listed, "
                "the message gives the total), and nothing is scored or saved. Otherwise every row is scored "
                "with the chosen model (the dataset's final model when `model` is empty), saved with "
                "`source: \"batch\"` and one shared `batch_id`, and returned in file order.\n\n"
                "Rows are scored one by one, as if entered in the form, so an `entity_id` that repeats uses the "
                "earlier rows as history. Scoring takes roughly 0.2 seconds per row, so a large file can take "
                "minutes. A flag means *review this*, never *this is fraud*.",
    responses={**_BATCH_ERRORS},
)
def create_batch(
    file: UploadFile = File(description="The CSV file (UTF-8, header row, at most 2 MB and 2,000 data rows)."),
    dataset: str = Form(min_length=1, description="Dataset key, e.g. `xente`.", examples=["xente"]),
    model: str | None = Form(default=None, description="Model key; empty means the dataset's final model."),
) -> dict:
    """Validate the whole file, then score and save every row (201)."""
    # Read one byte more than the limit so an oversized file is noticed without loading all of a huge upload.
    content = file.file.read(batch_service.MAX_BYTES + 1)
    return batch_service.run_batch(dataset, model or None, content)
