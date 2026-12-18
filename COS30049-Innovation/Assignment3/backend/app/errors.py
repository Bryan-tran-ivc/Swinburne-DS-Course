"""One place that turns every failure into the API's single error shape.

Every error response looks like ``{"error": {"code", "message", "fields"?, "rows"?}}``:

====  =================  ======================================================================
HTTP  ``code``           Raised by
====  =================  ======================================================================
400   bad_request        malformed JSON (and ``ApiError(400, ...)`` for CSV problems)
401   not_authenticated  no valid session (``services/auth.py``); ``invalid_credentials`` for a failed sign-in
403   forbidden          signed in, but the endpoint needs an administrator
409   conflict           username already taken, or an administrator removing their own access
429   too_many_attempts  five failed sign-ins for one username within 15 minutes
404   not_found          ``KeyError`` from the services, unknown route, ``ApiError(404, ...)``
413   file_too_large     ``ApiError(413, "file_too_large", ...)`` (batch upload)
422   validation_error   ``feature_builder.InputError`` and request validation (Pydantic)
503   model_unavailable  ``model_registry.ModelUnavailable``
503   (chat)             ``assistant_unavailable``: the language model cannot answer right now
500   internal_error     anything else; the real error is logged and never returned
====  =================  ======================================================================

Routers and services simply raise; they never build error responses themselves. Later packages can raise
``ApiError`` for cases not covered here (for example the batch upload's 413).
"""

from __future__ import annotations

import logging
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.services.feature_builder import InputError
from app.services.model_registry import ModelUnavailable

logger = logging.getLogger("fraudlens.errors")


class ApiError(Exception):
    """An error with an explicit HTTP status and code, for cases the standard mappings do not cover."""

    def __init__(self, status: int, code: str, message: str, fields: list[dict] | None = None,
                 rows: list[dict] | None = None):
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message
        self.fields = fields
        self.rows = rows


def error_response(status: int, code: str, message: str, fields: list[dict] | None = None,
                   rows: list[dict] | None = None) -> JSONResponse:
    """Build the JSON response of one error; ``fields`` and ``rows`` are left out when there are none."""
    body: dict[str, Any] = {"code": code, "message": message}
    if fields:
        body["fields"] = fields
    if rows:
        body["rows"] = rows
    return JSONResponse(status_code=status, content={"error": body})


def _needs_attention(count: int, noun: str) -> str:
    """'1 field needs attention.' / '3 fields need attention.' (the summary line of a validation error)."""
    return f"{count} {noun} needs attention." if count == 1 else f"{count} {noun}s need attention."


def validation_response(errors: list[dict]) -> JSONResponse:
    """A 422 for a list of ``{"field", "message"}`` errors.

    Errors that carry a ``row`` number (a CSV upload scored through ``build_tables_many``) go to ``rows``;
    the others go to ``fields``.
    """
    rows = [e for e in errors if "row" in e]
    fields = [{"field": e["field"], "message": e["message"]} for e in errors if "row" not in e]
    if rows:
        message = _needs_attention(len({e["row"] for e in rows}), "row")
    else:
        message = _needs_attention(len(fields), "field")
    return error_response(422, "validation_error", message, fields=fields, rows=rows)


def unexpected_error_response(exc: BaseException) -> JSONResponse:
    """The 500 answer for a bug or an environment problem: log everything, tell the caller nothing internal."""
    logger.error("Unhandled error", exc_info=exc)
    return error_response(500, "internal_error", "Something went wrong on the server. Please try again.")


# ----------------------------------------------------------------------------- Pydantic translation
def _field_name(location: tuple) -> str:
    """Turn Pydantic's error location into the field name the user knows.

    ``("body", "fields", "amount")`` becomes ``fields.amount`` and ``("query", "page_size")`` becomes
    ``page_size``: the first part only says whether the value came from the body, query or path.
    """
    if location and location[0] in ("body", "query", "path"):
        location = location[1:]
    return ".".join(str(part) for part in location) or "body"


def _plain_message(error: dict) -> str:
    """A plain-English message for one Pydantic error (falls back to Pydantic's own text, capitalised)."""
    kind, ctx = error.get("type", ""), error.get("ctx") or {}
    if kind == "missing":
        return "This field is required."
    if kind == "extra_forbidden":
        return "Unknown field."
    if kind in ("int_parsing", "int_type", "int_from_float"):
        return "Enter a whole number."
    if kind in ("float_parsing", "float_type", "finite_number"):
        return "Enter a number."
    if kind in ("bool_parsing", "bool_type"):
        return "Enter true or false."
    if kind == "string_type":
        return "Enter text."
    if kind in ("dict_type", "model_attributes_type", "model_type"):
        return "Send a JSON object here."
    if kind == "string_too_long":
        return f"Use at most {ctx.get('max_length')} characters."
    if kind == "string_too_short":
        return f"Use at least {ctx.get('min_length')} character(s)."
    if kind in ("greater_than_equal", "greater_than"):
        words = "at least" if kind == "greater_than_equal" else "more than"
        return f"Must be {words} {ctx.get('ge', ctx.get('gt'))}."
    if kind in ("less_than_equal", "less_than"):
        words = "at most" if kind == "less_than_equal" else "less than"
        return f"Must be {words} {ctx.get('le', ctx.get('lt'))}."
    if kind == "literal_error":
        return f"Choose one of: {ctx.get('expected', 'the listed values')}."
    message = str(error.get("msg", "Invalid value.")).strip()
    return message[:1].upper() + message[1:]


def translate_validation_errors(exc: RequestValidationError) -> list[dict]:
    """Convert Pydantic's error list into the API's ``[{"field", "message"}]`` list."""
    return [{"field": _field_name(tuple(e.get("loc", ()))), "message": _plain_message(e)} for e in exc.errors()]


# ----------------------------------------------------------------------------- handlers
async def _handle_input_error(_: Request, exc: InputError) -> JSONResponse:
    """``InputError`` from the feature builder: invalid payment fields (HTTP 422)."""
    return validation_response(exc.errors)


async def _handle_api_error(_: Request, exc: ApiError) -> JSONResponse:
    """An explicit ``ApiError`` raised by a router or service."""
    return error_response(exc.status, exc.code, exc.message, exc.fields, exc.rows)


async def _handle_key_error(_: Request, exc: KeyError) -> JSONResponse:
    """``KeyError`` from the services means an unknown dataset, model or sample (HTTP 404).

    The services word their messages for people ("dataset 'x' has no model 'y'"), so the text is passed on.
    One warning line is logged (the traceback only at DEBUG level) so a ``KeyError`` caused by a bug does not go
    unnoticed.
    """
    logger.warning("KeyError answered as 404: %s", exc)
    logger.debug("KeyError traceback", exc_info=exc)
    message = exc.args[0] if exc.args and isinstance(exc.args[0], str) else "The requested item was not found."
    return error_response(404, "not_found", message)


async def _handle_model_unavailable(_: Request, exc: ModelUnavailable) -> JSONResponse:
    """A model file is missing or broken (HTTP 503). The file path in the exception stays in the log."""
    logger.error("Model unavailable: %s", exc)
    return error_response(503, "model_unavailable",
                          "This model is not available right now. Try another model or try again later.")


async def _handle_request_validation(_: Request, exc: RequestValidationError) -> JSONResponse:
    """FastAPI/Pydantic request validation: 400 for malformed JSON, otherwise 422 in the API's own shape."""
    if any(e.get("type") == "json_invalid" for e in exc.errors()):
        return error_response(400, "bad_request", "The request body is not valid JSON.")
    return validation_response(translate_validation_errors(exc))


async def _handle_http_exception(_: Request, exc: StarletteHTTPException) -> JSONResponse:
    """Starlette's own errors (unknown route, wrong method) in the API's shape."""
    if exc.status_code == 404:
        return error_response(404, "not_found", "There is no such endpoint or item.")
    if exc.status_code == 405:
        return error_response(405, "method_not_allowed", "This endpoint does not support that HTTP method.")
    return error_response(exc.status_code, "bad_request", str(exc.detail) or "The request could not be handled.")


def register_error_handlers(app: FastAPI) -> None:
    """Attach every handler above to the app. Unexpected exceptions are handled by the request middleware."""
    app.add_exception_handler(InputError, _handle_input_error)
    app.add_exception_handler(ApiError, _handle_api_error)
    app.add_exception_handler(KeyError, _handle_key_error)
    app.add_exception_handler(ModelUnavailable, _handle_model_unavailable)
    app.add_exception_handler(RequestValidationError, _handle_request_validation)
    app.add_exception_handler(StarletteHTTPException, _handle_http_exception)
