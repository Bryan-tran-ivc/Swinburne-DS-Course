"""Sign-in, sessions, roles, password rules, guessing limits, the security log and the HTTP security layer.

These tests use plain ``TestClient``s on their own app and schema (not the shared, always signed-in ``client``),
so every refusal they expect is real.
"""

from __future__ import annotations

import logging

import pytest
from fastapi.testclient import TestClient

from api_support import XENTE, error_of, new_schema
from app import db
from app.config import Settings
from app.errors import ApiError
from app.main import create_app
from app.services import auth, data_pack

ADMIN = {"username": "boss", "password": "copper lantern drifting west"}
ANALYST = {"username": "ana", "password": "seven quiet herons at dawn"}
NEW_PASSWORD = "maple ferry crossing slowly"


@pytest.fixture()
def app_client():
    """A fresh app on an empty schema with one administrator and one analyst; nobody is signed in."""
    app = create_app(Settings(db_schema=new_schema("auth")))
    with TestClient(app, raise_server_exceptions=False) as test_client:
        auth.create_user(ADMIN["username"], "The Boss", ADMIN["password"], "admin")
        auth.create_user(ANALYST["username"], "Ana Lyst", ANALYST["password"], "analyst")
        yield test_client


def login(test_client: TestClient, account: dict) -> object:
    return test_client.post("/api/auth/login", json=account)


def second_client(test_client: TestClient) -> TestClient:
    """Another browser on the same app (its own cookie jar)."""
    return TestClient(test_client.app, raise_server_exceptions=False)


def events(kind: str) -> list[dict]:
    return [e for e in db.list_audit_events(500) if e["event"] == kind]


# ----------------------------------------------------------------------------- who may call what
def test_everything_but_health_and_sign_in_needs_a_session(app_client):
    assert app_client.get("/api/health").status_code == 200
    for method, path in [("GET", "/api/datasets"), ("GET", "/api/predictions"), ("POST", "/api/predictions"),
                         ("GET", "/api/analytics/overview"), ("GET", "/api/thresholds/xente"),
                         ("GET", "/api/monitor/status?dataset=xente"), ("GET", "/api/predictions/export"),
                         ("POST", "/api/assistant/chat"), ("GET", "/api/auth/me"), ("GET", "/api/users"),
                         ("GET", "/api/audit")]:
        response = app_client.request(method, path, json={} if method == "POST" else None)
        assert response.status_code == 401, (method, path)
        assert error_of(response)["code"] == "not_authenticated"


def test_the_live_monitor_stream_needs_a_session(app_client):
    with app_client.stream("GET", "/api/monitor/stream", params={"dataset": "xente"}) as response:
        assert response.status_code == 401


# ----------------------------------------------------------------------------- signing in and out
def test_sign_in_sets_an_httponly_samesite_cookie_and_never_returns_the_hash(app_client):
    response = login(app_client, ANALYST)
    assert response.status_code == 200
    body = response.json()
    assert body["username"] == "ana" and body["role"] == "analyst" and "password_hash" not in body
    cookie = response.headers["set-cookie"].lower()
    assert cookie.startswith("fraudlens_session=") and "httponly" in cookie and "samesite=lax" in cookie
    assert "path=/" in cookie and "secure" not in cookie       # plain HTTP in development
    assert app_client.get("/api/auth/me").json()["username"] == "ana"
    assert app_client.get("/api/datasets").status_code == 200


def test_over_https_the_cookie_is_secure_with_the_host_prefix_and_hsts_is_sent():
    app = create_app(Settings(db_schema=new_schema("secure"), cookie_secure=True))
    with TestClient(app, base_url="https://testserver", raise_server_exceptions=False) as secure_client:
        auth.create_user(ANALYST["username"], "Ana Lyst", ANALYST["password"], "analyst")
        response = login(secure_client, ANALYST)
        cookie = response.headers["set-cookie"]
        assert cookie.startswith("__Host-fraudlens_session=") and "Secure" in cookie and "Path=/" in cookie
        assert "Domain" not in cookie
        assert "max-age=31536000" in response.headers["strict-transport-security"]
        assert secure_client.get("/api/auth/me").status_code == 200
        # The same valid token under the plain name (which a neighbouring subdomain could plant) is not accepted.
        token = secure_client.cookies.get(auth.SECURE_COOKIE_NAME)
        planted = TestClient(app, base_url="https://testserver", raise_server_exceptions=False)
        planted.cookies.set(auth.COOKIE_NAME, token)
        assert planted.get("/api/auth/me").status_code == 401


def test_every_sign_in_gets_a_new_token(app_client):
    login(app_client, ANALYST)
    first = app_client.cookies.get(auth.COOKIE_NAME)
    login(app_client, ANALYST)
    assert app_client.cookies.get(auth.COOKIE_NAME) != first and len(first) >= 43   # 256 bits, URL-safe text


def test_usernames_are_not_case_sensitive(app_client):
    assert login(app_client, {"username": "  ANA ", "password": ANALYST["password"]}).status_code == 200


def test_wrong_password_unknown_user_and_deactivated_account_get_the_same_answer(app_client):
    wrong = login(app_client, {"username": "ana", "password": "not it at all, sorry"})
    unknown = login(app_client, {"username": "nobody", "password": "not it at all, sorry"})
    assert wrong.status_code == unknown.status_code == 401
    assert error_of(wrong) == error_of(unknown)
    assert error_of(wrong)["code"] == "invalid_credentials"
    assert "set-cookie" not in wrong.headers


def test_sign_out_ends_the_session_on_the_server(app_client):
    login(app_client, ANALYST)
    token = app_client.cookies.get(auth.COOKIE_NAME)
    assert app_client.post("/api/auth/logout").status_code == 204
    assert app_client.get("/api/auth/me").status_code == 401
    other = second_client(app_client)          # even a copy of the old cookie no longer works
    other.cookies.set(auth.COOKIE_NAME, token)
    assert other.get("/api/auth/me").status_code == 401
    assert app_client.post("/api/auth/logout").status_code == 204   # signing out twice is harmless
    assert events("sign_out")[0]["actor"] == "ana"


def test_a_session_idle_too_long_is_refused(app_client):
    login(app_client, ANALYST)
    with db.connection() as conn:
        conn.execute("UPDATE sessions SET expires_at = '2000-01-01T00:00:00Z'")
    assert app_client.get("/api/auth/me").status_code == 401


def test_a_session_older_than_the_absolute_limit_is_refused_even_if_used(app_client):
    login(app_client, ANALYST)
    with db.connection() as conn:
        conn.execute("UPDATE sessions SET created_at = '2000-01-01T00:00:00Z'")   # signed in long ago, used now
    assert app_client.get("/api/auth/me").status_code == 401


def test_only_a_hash_of_the_token_and_of_the_password_is_stored(app_client):
    login(app_client, ANALYST)
    token = app_client.cookies.get(auth.COOKIE_NAME)
    with db.connection() as conn:
        stored_token = conn.execute("SELECT token_hash FROM sessions").fetchone()["token_hash"]
        stored_password = conn.execute("SELECT password_hash FROM users WHERE username = 'ana'"
                                       ).fetchone()["password_hash"]
    assert stored_token != token and len(stored_token) == 64
    assert stored_password.startswith(f"scrypt${2**14}$8$5$") and ANALYST["password"] not in stored_password
    assert auth.verify_password(ANALYST["password"], stored_password)
    assert not auth.verify_password("something else entirely", stored_password)


def test_an_old_weaker_hash_is_upgraded_at_the_next_sign_in(app_client):
    user = db.get_login("ana")
    weak = auth.hash_password(ANALYST["password"]).replace(f"${2**14}$8$5$", "$1024$8$1$", 1)
    salt = weak.split("$")[4]
    digest = auth._scrypt(ANALYST["password"], bytes.fromhex(salt), 1024, 8, 1, 32).hex()
    db.update_user(user["id"], {"password_hash": f"scrypt$1024$8$1${salt}${digest}"})
    assert auth.needs_rehash(db.get_login("ana")["password_hash"])
    assert login(app_client, ANALYST).status_code == 200
    assert not auth.needs_rehash(db.get_login("ana")["password_hash"])


def test_the_same_password_typed_with_another_unicode_form_matches(app_client):
    accented = "café lantern drifting by"           # é as one character
    decomposed = "café lantern drifting by"        # e + combining accent, as some keyboards send it
    stored = auth.hash_password(accented)
    assert auth.verify_password(decomposed, stored)


# ----------------------------------------------------------------------------- guessing limits
def test_five_failures_block_that_username_from_that_address(app_client):
    for _ in range(auth.MAX_FAILURES):
        assert login(app_client, {"username": "ana", "password": "wrong password guess"}).status_code == 401
    blocked = login(app_client, ANALYST)
    assert blocked.status_code == 429 and error_of(blocked)["code"] == "too_many_attempts"
    assert login(app_client, ADMIN).status_code == 200            # another username is not affected
    assert events("sign_in_blocked") and len(events("sign_in_failed")) == auth.MAX_FAILURES


def test_an_attacker_elsewhere_cannot_lock_a_real_user_out(app_client):
    for _ in range(auth.MAX_FAILURES):
        with pytest.raises(ApiError):
            auth.login("ana", "wrong password guess", 8, address="203.0.113.9")
    with pytest.raises(ApiError) as blocked:
        auth.login("ana", ANALYST["password"], 8, address="203.0.113.9")
    assert blocked.value.status == 429
    user, _ = auth.login("ana", ANALYST["password"], 8, address="198.51.100.4")   # the real user, another address
    assert user["username"] == "ana"


def test_password_spraying_from_one_address_is_blocked(app_client):
    for i in range(auth.LIMITS["address"]):
        with pytest.raises(ApiError):
            auth.login(f"user{i}", "spring 2026 password", 8, address="203.0.113.50")
    with pytest.raises(ApiError) as blocked:
        auth.login("ana", ANALYST["password"], 8, address="203.0.113.50")
    assert blocked.value.status == 429


def test_passwords_never_reach_the_log(app_client, caplog):
    with caplog.at_level(logging.DEBUG):
        login(app_client, {"username": "ana", "password": "wrong secret xyz guess"})
        login(app_client, ANALYST)
    assert "wrong secret xyz guess" not in caplog.text and ANALYST["password"] not in caplog.text
    logged = " ".join(str(e) for e in db.list_audit_events(500))
    assert "wrong secret xyz guess" not in logged and ANALYST["password"] not in logged


# ----------------------------------------------------------------------------- password rules (NIST SP 800-63B)
@pytest.mark.parametrize("password, reason", [
    ("short pass", "15"),
    ("passwordpassword", "common"),
    ("abcdefghijklmnop", "common"),
    ("1234567890123456", "common"),
    ("aaaaaaaaaaaaaaaaaaaa", "common"),
    ("qwertyuiopasdfghjk", "common"),
    ("nghi likes long walks", "username"),
    ("fraudlens 2026 rocks!", "obvious word"),
    ("correct horse battery staple", "common"),
])
def test_weak_passwords_are_refused(password, reason):
    problem = auth.password_problem(password, "nghi", "Chau Chanh Nghi")
    assert problem and reason in problem


@pytest.mark.parametrize("password", ["seven quiet herons at dawn", "Tr0ub4dor & 3 umbrellas", "mưa rơi trên phố cổ"])
def test_long_unpredictable_passwords_are_accepted(password):
    assert auth.password_problem(password, "nghi", "Chau Chanh Nghi") is None


# ----------------------------------------------------------------------------- roles
def test_an_analyst_cannot_manage_accounts_read_the_log_or_delete_results(app_client):
    login(app_client, ANALYST)
    assert error_of(app_client.get("/api/users"))["code"] == "forbidden"
    assert app_client.get("/api/audit").status_code == 403
    created = app_client.post("/api/predictions", json={"dataset": "xente", "fields": XENTE})
    assert created.status_code == 201
    assert app_client.delete(f"/api/predictions/{created.json()['id']}").status_code == 403
    assert app_client.get(f"/api/predictions/{created.json()['id']}").status_code == 200
    assert events("forbidden")[0]["actor"] == "ana"


def test_an_admin_creates_changes_and_deactivates_accounts(app_client):
    login(app_client, ADMIN)
    created = app_client.post("/api/users", json={"username": "nghi", "display_name": "Nghi",
                                                  "password": NEW_PASSWORD, "role": "analyst"})
    assert created.status_code == 201 and "password" not in created.text
    assert app_client.post("/api/users", json={"username": "NGHI", "display_name": "x",
                                               "password": NEW_PASSWORD}).status_code == 409
    short = app_client.post("/api/users", json={"username": "hy-ngo", "display_name": "Hy", "password": "short"})
    assert short.status_code == 422 and error_of(short)["fields"][0]["field"] == "password"

    nghi = second_client(app_client)
    assert login(nghi, {"username": "nghi", "password": NEW_PASSWORD}).status_code == 200
    user_id = created.json()["id"]
    changed = app_client.put(f"/api/users/{user_id}", json={"active": False})
    assert changed.status_code == 200 and changed.json()["active"] is False
    assert nghi.get("/api/auth/me").status_code == 401                       # their session ended at once
    assert login(nghi, {"username": "nghi", "password": NEW_PASSWORD}).status_code == 401
    assert [u["username"] for u in app_client.get("/api/users").json()] == ["boss", "ana", "nghi"]
    log = app_client.get("/api/audit").json()
    assert {"user_created", "user_updated", "sign_in"} <= {e["event"] for e in log}
    assert all(NEW_PASSWORD not in str(e) for e in log)


def test_an_admin_cannot_remove_their_own_access(app_client):
    me = login(app_client, ADMIN).json()
    assert app_client.put(f"/api/users/{me['id']}", json={"active": False}).status_code == 409
    assert app_client.put(f"/api/users/{me['id']}", json={"role": "analyst"}).status_code == 409
    assert app_client.put(f"/api/users/{me['id']}", json={"display_name": "Chief"}).json()["display_name"] == "Chief"
    assert app_client.put("/api/users/999", json={"active": False}).status_code == 404


def test_changing_my_password_ends_my_other_sessions_only(app_client):
    login(app_client, ANALYST)
    phone = second_client(app_client)
    login(phone, ANALYST)
    wrong = app_client.put("/api/auth/password", json={"current_password": "nope", "new_password": NEW_PASSWORD})
    assert wrong.status_code == 422 and error_of(wrong)["fields"][0]["field"] == "current_password"
    weak = app_client.put("/api/auth/password", json={"current_password": ANALYST["password"],
                                                      "new_password": "ana ana ana ana ana"})
    assert weak.status_code == 422 and error_of(weak)["fields"][0]["field"] == "new_password"
    ok = app_client.put("/api/auth/password", json={"current_password": ANALYST["password"],
                                                    "new_password": NEW_PASSWORD})
    assert ok.status_code == 204
    assert app_client.get("/api/auth/me").status_code == 200    # this browser stays signed in
    assert phone.get("/api/auth/me").status_code == 401          # the other one is signed out
    assert login(phone, {"username": "ana", "password": NEW_PASSWORD}).status_code == 200
    assert events("password_changed")


# ----------------------------------------------------------------------------- names on saved results
def test_results_record_who_saved_and_who_reviewed_them(app_client):
    login(app_client, ANALYST)
    saved = app_client.post("/api/predictions", json={"dataset": "xente", "fields": XENTE}).json()
    assert saved["created_by"] == "ana" and saved["review"]["reviewed_by"] is None

    csv = "amount,hour,weekday,ProviderId,ProductId,ProductCategory,ChannelId,PricingStrategy\n" \
          "1000,10,1,ProviderId_6,ProductId_10,airtime,ChannelId_3,2\n"
    batch = app_client.post("/api/predictions/batch", data={"dataset": "xente"},
                            files={"file": ("p.csv", csv.encode(), "text/csv")})
    assert batch.status_code == 201, batch.text
    batch_items = app_client.get("/api/predictions", params={"batch_id": batch.json()["batch_id"]}).json()["items"]
    assert [p["created_by"] for p in batch_items] == ["ana"]

    total = data_pack.dataset("xente")["replay"]["rows"]
    with app_client.stream("GET", "/api/monitor/stream", params={"dataset": "xente", "interval_ms": 200,
                                                                 "start_row": total - 1}) as stream:
        "".join(stream.iter_text())
    monitored = app_client.get("/api/predictions", params={"source": "monitor"}).json()["items"]
    assert monitored and all(p["created_by"] == "ana" for p in monitored)

    app_client.post("/api/auth/logout")
    login(app_client, ADMIN)
    reviewed = app_client.put(f"/api/predictions/{saved['id']}/review", json={"status": "cleared"}).json()
    assert reviewed["review"]["reviewed_by"] == "boss" and reviewed["created_by"] == "ana"
    assert app_client.delete(f"/api/predictions/{saved['id']}").status_code == 204
    assert events("prediction_deleted")[0]["target"] == str(saved["id"])


# ----------------------------------------------------------------------------- HTTP security layer
def test_security_headers_are_on_every_response(app_client):
    for response in (app_client.get("/api/health"), app_client.get("/api/datasets")):   # one public, one 401
        headers = response.headers
        assert headers["x-content-type-options"] == "nosniff" and headers["x-frame-options"] == "DENY"
        assert headers["content-security-policy"].startswith("default-src 'none'")
        assert headers["cache-control"] == "no-store" and headers["referrer-policy"] == "no-referrer"
    assert "content-security-policy" not in app_client.get("/docs").headers   # Swagger UI needs its CDN script


def test_a_state_changing_request_from_another_website_is_refused(app_client):
    login(app_client, ANALYST)
    for origin in ("https://evil.example", "null"):
        refused = app_client.post("/api/predictions", json={"dataset": "xente", "fields": XENTE},
                                  headers={"Origin": origin})
        assert refused.status_code == 403 and error_of(refused)["code"] == "cross_site_request"
    allowed = app_client.post("/api/predictions", json={"dataset": "xente", "fields": XENTE},
                              headers={"Origin": "http://localhost:5173"})
    assert allowed.status_code == 201
    assert app_client.get("/api/datasets", headers={"Origin": "https://evil.example"}).status_code == 200  # reads


def test_the_front_end_origin_may_send_the_cookie_and_others_may_not(app_client):
    allowed = app_client.get("/api/health", headers={"Origin": "http://localhost:5173"})
    assert allowed.headers["access-control-allow-origin"] == "http://localhost:5173"
    assert allowed.headers["access-control-allow-credentials"] == "true"
    other = app_client.get("/api/health", headers={"Origin": "https://evil.example"})
    assert "access-control-allow-origin" not in other.headers


def test_sql_injection_in_filters_is_treated_as_data(app_client):
    login(app_client, ANALYST)
    attack = "x' OR '1'='1"
    response = app_client.get("/api/predictions", params={"q": attack})
    assert response.status_code == 200 and response.json()["total"] == 0
    assert login(second_client(app_client), {"username": "ana' --", "password": attack}).status_code == 401


def test_the_tables_can_be_created_again_without_losing_rows(app_client):
    login(app_client, ANALYST)
    saved = app_client.post("/api/predictions", json={"dataset": "xente", "fields": XENTE}).json()
    db.init_db()                                   # what every start-up does
    assert db.get_prediction(saved["id"])["id"] == saved["id"]
