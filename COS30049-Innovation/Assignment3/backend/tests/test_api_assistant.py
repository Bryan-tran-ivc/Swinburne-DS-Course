"""Tests of ``POST /api/assistant/chat`` and ``GET /api/assistant/status``.

The shared ``client`` fixture has the assistant switched off (the default): every question is then a 503
``assistant_unavailable``, because there are no fixed or template answers. A few tests build their own app with the
assistant ``on`` and a loader that is replaced by a fake, so no PyTorch or model is needed.
"""

from __future__ import annotations

import threading
import time

import pytest
from fastapi.testclient import TestClient

from api_support import client, error_of, new_schema, score_payment, sign_in  # noqa: F401  (client is a fixture)
from app.config import Settings
from app.main import create_app
from app.services import assistant
from app.services.assistant import Runtime


@pytest.fixture(scope="module")
def saved(client) -> dict:
    """One saved Xente result (it has factors, the expected amount and a behaviour group)."""
    return score_payment(client, "xente", entity_id="ASSIST-1")


def chat(client, message: str, prediction_id: int | None = None):
    """POST a chat message."""
    return client.post("/api/assistant/chat", json={"prediction_id": prediction_id, "message": message})


# ----------------------------------------------------------------------------- status and health
def test_status_when_the_assistant_is_off(client):
    body = client.get("/api/assistant/status").json()
    assert body["status"] == "off" and body["model"] is None and "switched off" in body["detail"]
    assert client.get("/api/health").json()["assistant"] == "off"


# ----------------------------------------------------------------------------- the assistant switched off
def test_with_the_assistant_off_every_question_is_a_503_and_no_fixed_answer_is_given(client, saved):
    for message, prediction_id in (("Why was this flagged?", saved["id"]), ("hello", saved["id"]),
                                   ("What does the score mean?", None)):
        response = chat(client, message, prediction_id)
        assert response.status_code == 503, response.text
        error = error_of(response)
        assert error["code"] == "assistant_unavailable" and "switched off" in error["message"]


# ----------------------------------------------------------------------------- errors
def test_an_unknown_prediction_is_a_404(client):
    response = chat(client, "Why?", 987654321)
    assert response.status_code == 404
    assert error_of(response)["code"] == "not_found"


@pytest.mark.parametrize("body,field", [
    ({"prediction_id": None, "message": ""}, "message"),
    ({"prediction_id": None, "message": "   "}, "message"),
    ({"prediction_id": None, "message": "x" * 501}, "message"),
    ({"prediction_id": None}, "message"),
    ({"prediction_id": 0, "message": "hi"}, "prediction_id"),
    ({"prediction_id": "abc", "message": "hi"}, "prediction_id"),
    ({"prediction_id": None, "message": "hi", "extra": 1}, "extra")])
def test_invalid_requests_are_422_in_the_standard_shape(client, body, field):
    response = client.post("/api/assistant/chat", json=body)
    assert response.status_code == 422
    error = error_of(response)
    assert error["code"] == "validation_error"
    assert field in [f["field"] for f in error["fields"]]


def test_a_message_of_exactly_500_characters_is_accepted(client):
    assert chat(client, "a" * 500).status_code == 503        # valid; refused only because the assistant is off


def test_malformed_json_is_a_400(client):
    response = client.post("/api/assistant/chat", content="{not json", headers={"content-type": "application/json"})
    assert response.status_code == 400 and error_of(response)["code"] == "bad_request"


def test_the_endpoints_are_documented(client):
    spec = client.get("/openapi.json").json()
    assert "post" in spec["paths"]["/api/assistant/chat"] and "get" in spec["paths"]["/api/assistant/status"]
    assert "assistant" in [t["name"] for t in spec["tags"]]


# ----------------------------------------------------------------------------- the assistant switched on
def fake_runtime() -> Runtime:
    """A runtime that is never used (the model call is replaced)."""
    return Runtime(model=None, encoder=None, device=None, context_length=512, description="test")


def wait_for(client, status: str, seconds: float = 5) -> dict:
    """Poll the health endpoint until the assistant reaches ``status``."""
    deadline = time.time() + seconds
    while time.time() < deadline:
        body = client.get("/api/health").json()
        if body["assistant"] == status:
            return body
        time.sleep(0.02)
    raise AssertionError(f"assistant did not reach {status}: {client.get('/api/health').json()}")


def test_with_the_assistant_on_the_server_starts_at_once_and_loads_in_the_background(tmp_path, monkeypatch):
    release = threading.Event()
    monkeypatch.setattr(assistant, "load_runtime", lambda device=None: (release.wait(10), fake_runtime())[1])
    started = time.perf_counter()
    with TestClient(create_app(Settings(db_schema=new_schema("on"), assistant="on"))) as app_client:
        sign_in(app_client)
        assert time.perf_counter() - started < 3                   # the slow loader did not delay start-up
        assert app_client.get("/api/health").json()["assistant"] == "loading"
        status = app_client.get("/api/assistant/status").json()
        assert status["status"] == "loading" and status["model"]
        # While it loads, a question is refused with a reason the chat shows.
        response = chat(app_client, "What does the score mean?")
        assert response.status_code == 503 and "starting up" in error_of(response)["message"]
        release.set()
        wait_for(app_client, "ready")
        assert app_client.get("/api/assistant/status").json()["status"] == "ready"


def test_a_general_answer_from_a_citing_model_returns_its_sources(monkeypatch):
    citing = Runtime(model=None, encoder=None, device=None, context_length=1024, description="test",
                     cites_sources=True)
    monkeypatch.setattr(assistant, "load_runtime", lambda device=None: citing)
    with TestClient(create_app(Settings(db_schema=new_schema("cites"), assistant="on"))) as app_client:
        sign_in(app_client)
        wait_for(app_client, "ready")
        service = app_client.app.state.assistant
        monkeypatch.setattr(service, "_run_model", lambda runtime, message, context: "Credential stuffing is replaying stolen pairs. [1]")
        body = chat(app_client, "What is credential stuffing?").json()
        assert body["answer"] == "Credential stuffing is replaying stolen pairs. [1]" and body["warnings"] == []
        assert [s["n"] for s in body["sources"]] == [1] and body["sources"][0]["url"].startswith("https://")


def test_a_ready_assistant_answers_and_a_wrong_answer_carries_a_warning(tmp_path, monkeypatch):
    monkeypatch.setattr(assistant, "load_runtime", lambda device=None: fake_runtime())
    with TestClient(create_app(Settings(db_schema=new_schema("ready"), assistant="on"))) as app_client:
        sign_in(app_client)
        wait_for(app_client, "ready")
        saved = score_payment(app_client, "xente", entity_id="ASSIST-READY")
        service = app_client.app.state.assistant
        good = f"The risk level is {saved['risk_level']}."
        monkeypatch.setattr(service, "_run_model", lambda runtime, message, context: good)
        body = chat(app_client, "Why was this flagged?", saved["id"]).json()
        assert body["source"] == "assistant" and body["answer"] == good and body["warnings"] == []
        monkeypatch.setattr(service, "_run_model", lambda runtime, message, context: "The score is 0.123456 or 7.7.")
        body = chat(app_client, "Why was this flagged?", saved["id"]).json()
        assert body["source"] == "assistant" and body["answer"] == "The score is 0.123456 or 7.7."
        assert "wrong number" in body["warnings"][0]


def test_a_failed_load_leaves_the_app_working(tmp_path, monkeypatch):
    def missing_weights(device=None):
        raise OSError("offline and no cached weights")

    monkeypatch.setattr(assistant, "load_runtime", missing_weights)
    with TestClient(create_app(Settings(db_schema=new_schema("failed"), assistant="on"))) as app_client:
        sign_in(app_client)
        wait_for(app_client, "failed")
        status = app_client.get("/api/assistant/status").json()
        assert status["status"] == "failed" and "downloaded or read" in status["detail"]
        # Everything else still works, and the chat says the assistant could not be started.
        assert app_client.get("/api/health").status_code == 200
        saved = score_payment(app_client, "xente", entity_id="ASSIST-FAILED")
        response = chat(app_client, "Why was this flagged?", saved["id"])
        assert response.status_code == 503 and "could not be started" in error_of(response)["message"]


def test_settings_read_the_assistant_variables(monkeypatch):
    monkeypatch.delenv("FRAUDLENS_ASSISTANT", raising=False)
    monkeypatch.delenv("FRAUDLENS_ASSISTANT_DEVICE", raising=False)
    assert Settings.from_env().assistant == "off" and Settings.from_env().assistant_device is None
    monkeypatch.setenv("FRAUDLENS_ASSISTANT", "ON")
    monkeypatch.setenv("FRAUDLENS_ASSISTANT_DEVICE", " cpu ")
    assert Settings.from_env().assistant == "on" and Settings.from_env().assistant_device == "cpu"
    monkeypatch.setenv("FRAUDLENS_ASSISTANT", "maybe")
    assert Settings.from_env().assistant == "off"          # a typo never starts a 6.4 GB download


def test_banking_definition_via_chat_route_without_a_database():
    from fastapi import FastAPI
    from app.routers.assistant import router
    from types import SimpleNamespace

    app = FastAPI()
    app.include_router(router)
    runtime = Runtime(model=None, encoder=None, device=None, context_length=1024, description="test", cites_sources=True)
    service = assistant.Assistant(state=SimpleNamespace(), loader=lambda: runtime)
    service.start_loading().join(5)
    service._run_model = lambda *args: "A debit card pays from a linked deposit account. [1] Both card types work contactless. [2]"
    app.state.assistant = service
    with TestClient(app) as client:
        reply = client.post("/api/assistant/chat", json={"message": "Define a debit card."})
    assert reply.status_code == 200
    body = reply.json()
    assert body["source"] == "assistant" and "[2]" in body["answer"]
    assert body["sources"][1]["kind"] == "paper" and body["sources"][1]["rights_url"]
