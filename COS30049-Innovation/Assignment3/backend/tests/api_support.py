"""Shared fixtures and sample payments for the web-layer tests (``test_api_*.py`` and ``test_service_*.py``).

This is a plain module, not ``conftest.py`` (which belongs to the ML tests). A test file brings a fixture in with
``from api_support import client``. All API tests share one app and one PostgreSQL schema for the session, so a
test must not assume the database is empty: it uses its own entity IDs and filters on them. ``new_schema`` gives
a test that needs an empty database its own schema (dropped at the end of the run, see ``conftest.py``).
"""

from __future__ import annotations

import secrets
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

# conftest.py puts backend/ and backend/ml on sys.path; repeat the first for running this file on its own.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import db  # noqa: E402
from app.config import Settings  # noqa: E402
from app.main import create_app  # noqa: E402
from app.services import auth  # noqa: E402
from conftest import RUN_PREFIX  # noqa: E402

# A valid typed payment for each small dataset (only the required fields).
XENTE = {"amount": 500000, "hour": 14, "weekday": 2, "ProviderId": "ProviderId_3", "ProductId": "ProductId_15",
         "ProductCategory": "financial_services", "ChannelId": "ChannelId_3", "PricingStrategy": "2"}
BANKSIM = {"amount": 75.25, "weekday": 3, "age": "3", "gender": "M", "merchant": "M348934600",
           "category": "es_transportation"}
ULB = {"amount": 99.99, "hour": 13.5}

# The account the shared client signs in with. Only used against temporary test databases.
TEST_ADMIN = {"username": "test-admin", "password": "violet harbour quietly 42"}


def new_schema(name: str) -> str:
    """A fresh, empty PostgreSQL schema name for this test run (its tables are created on first use)."""
    return f"{RUN_PREFIX}_{name}_{secrets.token_hex(3)}"


def sign_in(test_client: TestClient, username: str = TEST_ADMIN["username"],
            password: str = TEST_ADMIN["password"], role: str = "admin") -> dict:
    """Create the account in the app's database when missing, sign the client in and return the account.

    The client keeps the session cookie, so every later request from it is signed in.
    """
    if db.get_login(username) is None:
        auth.create_user(username, username.title(), password, role)
    response = test_client.post("/api/auth/login", json={"username": username, "password": password})
    assert response.status_code == 200, response.text
    return response.json()


class SignedInClient(TestClient):
    """A test client that stays signed in as the test administrator.

    Some tests point the ``db`` module at another schema (``isolated_db``, or a test that starts its own app), where
    the client's session does not exist. When a request is refused with ``not_authenticated``, the client signs in
    on whatever database is in use and repeats the request once. Sign-in itself is tested with plain clients in
    ``test_api_auth.py``, so this does not hide a sign-in bug.
    """

    def request(self, method, url, *args, **kwargs):  # noqa: D401 - same contract as TestClient.request
        response = super().request(method, url, *args, **kwargs)
        signed_out = response.status_code == 401 and not str(url).endswith("/api/auth/login")
        if signed_out and response.json().get("error", {}).get("code") == "not_authenticated":
            sign_in(self)
            response = super().request(method, url, *args, **kwargs)
        return response

    def stream(self, method, url, *args, **kwargs):
        """Streams cannot be repeated, so make sure the session is valid before opening one."""
        self.get("/api/auth/me")   # signs in again first when needed (see ``request``)
        return super().stream(method, url, *args, **kwargs)


@pytest.fixture(scope="session")
def client(tmp_path_factory):
    """A test client on a fresh app with its own schema, shared by the whole test session, signed in as an
    administrator.

    ``raise_server_exceptions=False`` makes the client return the 500 response instead of re-raising, which is
    what a real browser would see.
    """
    settings = Settings(db_schema=new_schema("api"))
    with SignedInClient(create_app(settings), raise_server_exceptions=False) as test_client:
        sign_in(test_client)
        yield test_client


@pytest.fixture()
def isolated_db(monkeypatch):
    """Point the ``db`` module at an empty schema for one test (restored afterwards)."""
    schema = new_schema("isolated")
    monkeypatch.setattr(db, "_schema", schema)
    return schema


def score_payment(client: TestClient, dataset: str = "xente", fields: dict | None = None, **extra) -> dict:
    """POST a prediction, assert it succeeded (201) and return the Prediction."""
    body = {"dataset": dataset, "fields": XENTE if fields is None else fields, **extra}
    response = client.post("/api/predictions", json=body)
    assert response.status_code == 201, response.text
    return response.json()


def error_of(response) -> dict:
    """The ``error`` object of an error response (asserts that the shape is the API's single shape)."""
    body = response.json()
    assert list(body) == ["error"], body
    assert {"code", "message"} <= set(body["error"])
    return body["error"]


def record(**overrides) -> dict:
    """A minimal valid database record (what ``db.insert_prediction`` takes), with overrides."""
    base = {"created_at": "2026-11-12T08:00:00Z", "source": "form", "dataset": "xente",
            "model_key": "tuned_random_forest", "score": 0.5, "score_kind": "probability", "threshold": 0.4,
            "high_threshold": 0.7, "score_ratio": 1.25, "flagged": True, "risk_level": "medium", "amount": 100.0,
            "entity_id": None, "base_sample_id": None, "batch_id": None, "actual_label": None,
            "history_source": "none", "latency_ms": 5, "factors": [], "explanation": {"text": "t",
                                                                                         "source": "template"},
            "extras": {}, "inputs": {}, "warnings": []}
    base.update(overrides)
    return base
