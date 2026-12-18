"""Tests for ``GET /api/health`` and for start-up behaviour (no model is loaded at start-up)."""

from __future__ import annotations

import time

from fastapi.testclient import TestClient

from api_support import client, error_of, new_schema  # noqa: F401  (client is a fixture)
from app.config import Settings
from app.main import create_app
from app.services import model_registry


def test_health_reports_status_version_and_assistant(client):
    body = client.get("/api/health").json()
    assert body["status"] == "ok"
    assert body["version"] == "1.0.0"
    assert body["assistant"] == "off"
    assert isinstance(body["loaded_models"], list)


def test_startup_loads_no_model_and_is_fast(tmp_path):
    model_registry.unload_all()  # other tests may have loaded models; start from a clean registry
    started = time.perf_counter()
    app = create_app(Settings(db_schema=new_schema("startup")))
    with TestClient(app) as fresh:
        body = fresh.get("/api/health").json()
    assert body["loaded_models"] == []
    assert time.perf_counter() - started < 5  # the server must start in under 5 s


def test_loaded_models_appear_after_first_use(client):
    model_registry.unload_all()
    response = client.post("/api/predictions", json={"dataset": "ulb", "model": "logistic_regression",
                                                     "fields": {"amount": 10, "hour": 3}})
    assert response.status_code == 201
    assert "ulb/logistic_regression" in client.get("/api/health").json()["loaded_models"]


def test_health_rejects_other_methods_in_the_error_shape(client):
    error = error_of(client.post("/api/health"))
    assert error["code"] == "method_not_allowed"


def test_settings_read_environment_variables(monkeypatch, tmp_path):
    monkeypatch.setenv("FRAUDLENS_DB_SCHEMA", "custom_schema")
    monkeypatch.setenv("FRAUDLENS_CORS_ORIGINS", "http://a.example, http://b.example,")
    monkeypatch.setenv("FRAUDLENS_VERSION", "9.9.9")
    settings = Settings.from_env()
    assert settings.db_schema == "custom_schema"
    assert settings.cors_origins == ("http://a.example", "http://b.example")
    assert settings.version == "9.9.9"
