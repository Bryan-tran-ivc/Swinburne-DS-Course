"""Tests for the single error shape: every kind of failure, CORS, and the generic 500."""

from __future__ import annotations

import pytest

from api_support import XENTE, client, error_of  # noqa: F401  (client is a fixture)
from app.errors import ApiError
from app.services import model_registry, scoring


def test_pydantic_failure_uses_the_error_shape_with_plain_messages(client):
    response = client.post("/api/predictions", json={"dataset": "xente", "base_sample_id": 0, "entity_id": "x" * 101,
                                                     "fields": "not an object", "colour": "red"})
    assert response.status_code == 422
    error = error_of(response)
    assert error["code"] == "validation_error"
    messages = {f["field"]: f["message"] for f in error["fields"]}
    assert messages["base_sample_id"] == "Must be at least 1."
    assert messages["entity_id"] == "Use at most 100 characters."
    assert messages["fields"] == "Send a JSON object here."
    assert messages["colour"] == "Unknown field."
    assert error["message"] == "4 fields need attention."


def test_missing_required_body_field_is_named(client):
    error = error_of(client.post("/api/predictions", json={"fields": {}}))
    assert error["fields"] == [{"field": "dataset", "message": "This field is required."}]
    assert error["message"] == "1 field needs attention."


def test_malformed_json_is_400(client):
    response = client.post("/api/predictions", content="{not json", headers={"Content-Type": "application/json"})
    assert response.status_code == 400
    assert error_of(response) == {"code": "bad_request", "message": "The request body is not valid JSON."}


def test_input_error_is_422_with_fields(client):
    response = client.post("/api/predictions", json={"dataset": "xente", "fields": {**XENTE, "hour": 30, "bogus": 1}})
    assert response.status_code == 422
    fields = {f["field"]: f["message"] for f in error_of(response)["fields"]}
    assert fields == {"hour": "Hour must be between 0 and 24.", "bogus": "Unknown field."}


def test_unknown_route_and_non_integer_id_are_404_in_the_error_shape(client):
    for path in ("/api/nothing-here", "/api/predictions/abc"):
        response = client.get(path)
        assert response.status_code == 404, path
        assert error_of(response)["code"] == "not_found"


def test_model_unavailable_is_503_without_internal_details(client, monkeypatch):
    def broken(*_args, **_kwargs):
        raise model_registry.ModelUnavailable("model file xente/secret_path.joblib is missing")

    monkeypatch.setattr(scoring.model_registry, "score", broken)
    response = client.post("/api/predictions", json={"dataset": "xente", "fields": XENTE})
    assert response.status_code == 503
    error = error_of(response)
    assert error["code"] == "model_unavailable" and "secret_path" not in response.text


def test_unexpected_error_is_500_and_never_leaks_the_real_message(client, monkeypatch, caplog):
    def boom(*_args, **_kwargs):
        raise RuntimeError("database password is hunter2")

    monkeypatch.setattr(scoring.model_registry, "score", boom)
    with caplog.at_level("ERROR"):
        response = client.post("/api/predictions", json={"dataset": "xente", "fields": XENTE})
    assert response.status_code == 500
    error = error_of(response)
    assert error["code"] == "internal_error" and "hunter2" not in response.text
    assert "hunter2" in caplog.text  # the real error is logged for the developers


def test_api_error_raised_by_a_future_router_uses_the_shape(client):
    from fastapi import APIRouter

    router = APIRouter()

    @router.get("/api/_test/too-large")
    def too_large():
        raise ApiError(413, "file_too_large", "The file is larger than 2 MB.")

    client.app.include_router(router)
    response = client.get("/api/_test/too-large")
    assert response.status_code == 413
    assert error_of(response) == {"code": "file_too_large", "message": "The file is larger than 2 MB."}


def test_cors_allows_the_front_end_origin_only(client):
    ask = {"Access-Control-Request-Method": "POST", "Access-Control-Request-Headers": "content-type"}
    allowed = client.options("/api/predictions", headers={"Origin": "http://localhost:5173", **ask})
    assert allowed.headers["access-control-allow-origin"] == "http://localhost:5173"
    other = client.options("/api/predictions", headers={"Origin": "http://evil.example", **ask})
    assert "access-control-allow-origin" not in other.headers


@pytest.mark.parametrize("path", ["/api/health", "/api/predictions/1234567"])
def test_cors_header_is_present_on_success_and_error_responses(client, path):
    response = client.get(path, headers={"Origin": "http://localhost:5173"})
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"


def test_requests_are_logged_without_payment_values(client, caplog):
    with caplog.at_level("INFO", logger="fraudlens.request"):
        client.post("/api/predictions", json={"dataset": "xente", "fields": {**XENTE, "amount": 123456789}})
    lines = [r.getMessage() for r in caplog.records if r.name == "fraudlens.request"]
    assert any(line.startswith("POST /api/predictions -> 201 in ") for line in lines)
    assert "123456789" not in caplog.text
