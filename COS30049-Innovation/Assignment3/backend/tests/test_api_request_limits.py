"""Protections that hold before anyone signs in: the request size limit, the API documentation switch and the
session cookie's name. None of these tests needs the database.

The app is used without ``with TestClient(...)``, so its start-up (which connects to PostgreSQL) never runs.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from starlette.requests import Request

from app.config import Settings
from app.main import MAX_REQUEST_BYTES, create_app
from app.services import auth
from app.services import batch as batch_service

BATCH = "/api/predictions/batch"
TOO_BIG = MAX_REQUEST_BYTES + 1


def client(**settings) -> TestClient:
    return TestClient(create_app(Settings(**settings)), raise_server_exceptions=False)


def test_the_limit_leaves_room_for_the_largest_allowed_csv():
    assert MAX_REQUEST_BYTES > batch_service.MAX_BYTES + 64 * 1024


def test_an_oversized_upload_is_refused_before_the_sign_in_check():
    # Without the limit FastAPI would store the whole file and only then answer 401.
    response = client().post(BATCH, files={"file": ("big.csv", b"a" * TOO_BIG, "text/csv")},
                             data={"dataset": "xente"})
    assert response.status_code == 413
    assert response.json()["error"]["code"] == "request_too_large"
    assert response.headers["x-content-type-options"] == "nosniff"   # still a normal, fully guarded answer


def test_an_oversized_body_without_a_length_is_refused_as_it_arrives():
    def chunks():   # a generator body is sent chunked, without Content-Length
        for _ in range(TOO_BIG // 65536 + 1):
            yield b"a" * 65536

    response = client().post("/api/auth/login", content=chunks(), headers={"content-type": "application/json"})
    assert response.status_code == 413
    assert response.json()["error"]["code"] == "request_too_large"


def test_a_small_upload_without_a_session_still_gets_401():
    response = client().post(BATCH, files={"file": ("small.csv", b"amount\n1\n", "text/csv")},
                             data={"dataset": "xente"})
    assert response.status_code == 401


@pytest.mark.parametrize("path", ["/docs", "/redoc", "/openapi.json"])
def test_api_documentation_is_off_on_a_public_https_server(path):
    assert client(cookie_secure=True).get(path).status_code == 404
    assert client(cookie_secure=True, api_docs=True).get(path).status_code == 200
    assert client().get(path).status_code == 200   # local development keeps it


@pytest.mark.parametrize(("value", "expected"), [("on", True), ("off", False), ("", None)])
def test_the_documentation_switch_is_read_from_the_environment(monkeypatch, value, expected):
    monkeypatch.setenv("FRAUDLENS_API_DOCS", value)
    assert Settings.from_env().api_docs is expected


def _request(app, cookie: str) -> Request:
    return Request({"type": "http", "method": "GET", "path": "/", "headers": [(b"cookie", cookie.encode())],
                    "app": app})


def test_over_https_only_the_host_prefixed_cookie_counts():
    secure_app = create_app(Settings(cookie_secure=True))
    assert auth.session_token(_request(secure_app, f"{auth.COOKIE_NAME}=planted")) is None
    assert auth.session_token(_request(secure_app, f"{auth.SECURE_COOKIE_NAME}=real")) == "real"
    local_app = create_app(Settings())
    assert auth.session_token(_request(local_app, f"{auth.COOKIE_NAME}=local")) == "local"
    assert auth.session_token(_request(local_app, f"{auth.SECURE_COOKIE_NAME}=other")) is None
