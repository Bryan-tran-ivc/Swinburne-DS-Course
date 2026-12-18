"""Models and helpers shared by every router: the error body and the documented error responses."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class FieldError(BaseModel):
    """One problem with one input field."""

    field: str = Field(description="Name of the field the problem belongs to.")
    message: str = Field(description="Plain-English explanation the user can act on.")


class RowError(FieldError):
    """One problem with one row of an uploaded CSV file."""

    row: int = Field(description="1-based row number in the uploaded file.")


class ErrorBody(BaseModel):
    """The content of the ``error`` object."""

    code: str = Field(description="Machine-readable code, e.g. `validation_error` or `not_found`.")
    message: str = Field(description="One sentence for the user. Never contains internal details.")
    fields: list[FieldError] | None = Field(default=None, description="Field problems (HTTP 422 only).")
    rows: list[RowError] | None = Field(default=None, description="CSV row problems (HTTP 422 only).")


class ErrorResponse(BaseModel):
    """The single error shape every endpoint uses."""

    model_config = ConfigDict(json_schema_extra={"example": {"error": {
        "code": "validation_error", "message": "1 field needs attention.",
        "fields": [{"field": "amount", "message": "Enter an amount above 0."}]}}})

    error: ErrorBody


# Description and example of each documented error status, reused by every route so /docs is consistent.
_ERRORS: dict[int, tuple[str, dict[str, Any]]] = {
    400: ("Malformed JSON.", {"code": "bad_request", "message": "The request body is not valid JSON."}),
    401: ("Not signed in, the session has ended, or (sign-in only) a wrong username or password.",
          {"code": "not_authenticated", "message": "Please sign in to continue."}),
    403: ("Signed in, but this needs an administrator.",
          {"code": "forbidden", "message": "Only an administrator can do this."}),
    409: ("The change conflicts with existing data, for example a username that is taken.",
          {"code": "conflict", "message": "The username 'analyst' is already taken."}),
    429: ("Too many failed sign-ins for this username; wait and try again.",
          {"code": "too_many_attempts", "message": "Too many failed sign-ins for this username. Try again in "
                                                   "about 15 minute(s)."}),
    404: ("Unknown dataset, model, sample or prediction.",
          {"code": "not_found", "message": "unknown dataset 'xyz'"}),
    422: ("Invalid input fields or request values.",
          {"code": "validation_error", "message": "1 field needs attention.",
           "fields": [{"field": "amount", "message": "Enter an amount above 0."}]}),
    503: ("A model file is missing or could not be loaded, or (chat only, code `assistant_unavailable`) the "
          "language model cannot answer right now.",
          {"code": "model_unavailable", "message": "This model is not available right now. "
                                                    "Try another model or try again later."}),
    500: ("Unexpected server error (details are only in the server log).",
          {"code": "internal_error", "message": "Something went wrong on the server. Please try again."}),
}


def error_responses(*statuses: int) -> dict[int | str, dict[str, Any]]:
    """Build the ``responses=`` argument of a route for the given error statuses (always adds 500)."""
    documented: dict[int | str, dict[str, Any]] = {}
    for status in (*statuses, 500):
        description, example = _ERRORS[status]
        documented[status] = {"model": ErrorResponse, "description": description,
                              "content": {"application/json": {"example": {"error": example}}}}
    return documented
