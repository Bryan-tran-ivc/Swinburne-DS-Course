"""Accounts and sign-in: password hashing, sessions, sign-in limits, the security log and the "who is calling" checks.

The reasons behind each choice, with the standards they follow, are in ``docs/SECURITY.md``. In short:

* **Passwords** are hashed with scrypt from Python's standard library, a memory-hard function, with OWASP's
  minimum settings for scrypt (N = 2^14, r = 8, p = 5: 16 MiB of memory per check) and a random 16-byte salt per
  password. The settings are stored with each hash, and a hash made with older settings is replaced at the next
  successful sign-in. Passwords are Unicode-normalised (NFKC) first, so the same password typed on another
  keyboard still matches.
* **Password rules** follow NIST SP 800-63B: at least 15 characters (passwords are the only factor here), at most
  128, any characters, no forced mixing of character types and no forced expiry, but a check against common and
  easily guessed passwords, repeated or sequential characters, and the username or the app's name.
* **Sessions** are a random 256-bit token in an ``HttpOnly``, ``SameSite=Lax`` cookie (``Secure`` and the ``__Host-``
  prefix over HTTPS). Only a SHA-256 hash of the token is stored. A session ends after ``session_hours`` without
  activity or ``session_max_hours`` after sign-in, whichever comes first, and at sign-out, password change or
  deactivation. A new token is made at every sign-in, so a token planted before sign-in is useless (no fixation).
* **Guessing** is slowed in three ways, kept in the database so the limits hold across processes and restarts:
  5 failures for one username from one address, 20 failures from one address (password spraying), and 50
  failures for one username from anywhere (a distributed attack), each within 15 minutes, give HTTP 429. Counting
  the pair first means an attacker elsewhere cannot lock a real user out with only 5 tries.
* **No account enumeration:** a wrong username, a wrong password and a deactivated account get the same message,
  and an unknown username still costs one scrypt check, so the response time does not tell them apart.
* **Security log:** sign-ins (good, failed, blocked), sign-outs, password changes, account changes and deleted
  results are written to ``audit_events`` with who, when and from which address. Passwords never are.

``acting_username()`` tells the scoring code who is saving a result. ``require_user`` sets it; it is a context
variable, so it follows the request into the worker thread that runs the endpoint and is never shared between
requests.
"""

from __future__ import annotations

import hashlib
import hmac
import logging
import secrets
import string
import unicodedata
from contextvars import ContextVar
from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import Request

from app import db
from app.errors import ApiError

logger = logging.getLogger("fraudlens.auth")

COOKIE_NAME = "fraudlens_session"
SECURE_COOKIE_NAME = "__Host-fraudlens_session"   # browsers only accept it over HTTPS, path /, no domain
ROLES = ("analyst", "admin")
PASSWORD_MIN, PASSWORD_MAX = 15, 128

# OWASP Password Storage Cheat Sheet, scrypt: N=2^14, r=8, p=5 is one of the equivalent minimum settings.
SCRYPT_N, SCRYPT_R, SCRYPT_P = 2**14, 8, 5
_SCRYPT_MAXMEM = 64 * 1024 * 1024

# Sign-in limits: (kind of key, failures allowed within the window).
FAILURE_WINDOW = timedelta(minutes=15)
LIMITS = {"pair": 5, "address": 20, "username": 50}
MAX_FAILURES = LIMITS["pair"]

_acting_user: ContextVar[str | None] = ContextVar("fraudlens_acting_user", default=None)

# Long passwords that are still among the most common, and words tied to this app. A real deployment would also
# check the Have I Been Pwned list (k-anonymity range API, docs/SECURITY.md).
_BLOCKED = {
    "passwordpassword", "password12345678", "password123456789", "1234567890123456", "123456789012345",
    "1234567891011121", "qwertyuiopasdfgh", "qwertyuiopasdfghjkl", "qwertyuiop123456", "1qaz2wsx3edc4rfv",
    "iloveyouiloveyou", "iloveyou12345678", "welcome123456789", "letmein123456789", "administrator123",
    "administrator1234", "changemechangeme", "trustno1trustno1", "abcdefghijklmnop", "abc123abc123abc123",
    "football12345678", "princess12345678", "sunshine12345678", "superman12345678", "correcthorsebatterystaple",
    "thequickbrownfoxjumpsoverthelazydog", "fraudlensfraudlens", "swinburne1234567", "cos30049cos30049",
}
_CONTEXT_WORDS = ("fraudlens", "swinburne", "cos30049", "password")
_SEQUENCES = (string.ascii_lowercase, string.digits, "qwertyuiopasdfghjklzxcvbnm", "1qaz2wsx3edc4rfv5tgb6yhn")


# ----------------------------------------------------------------------------- passwords
def _normalise(password: str) -> bytes:
    """NFKC-normalised UTF-8 bytes, so visually identical passwords from different keyboards are the same."""
    return unicodedata.normalize("NFKC", password).encode("utf-8")


def _scrypt(password: str, salt: bytes, n: int, r: int, p: int, length: int) -> bytes:
    return hashlib.scrypt(_normalise(password), salt=salt, n=n, r=r, p=p, dklen=length, maxmem=_SCRYPT_MAXMEM)


def hash_password(password: str) -> str:
    """Hash a password as ``scrypt$n$r$p$salt$hash`` (hex), with a new random salt."""
    salt = secrets.token_bytes(16)
    digest = _scrypt(password, salt, SCRYPT_N, SCRYPT_R, SCRYPT_P, 32)
    return f"scrypt${SCRYPT_N}${SCRYPT_R}${SCRYPT_P}${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    """True when ``password`` matches a hash made by ``hash_password`` (compared in constant time)."""
    try:
        kind, n, r, p, salt, digest = stored.split("$")
        if kind != "scrypt":
            return False
        expected = bytes.fromhex(digest)
        actual = _scrypt(password, bytes.fromhex(salt), int(n), int(r), int(p), len(expected))
    except ValueError:
        return False
    return hmac.compare_digest(actual, expected)


def needs_rehash(stored: str) -> bool:
    """True when a stored hash was made with weaker settings than the current ones."""
    parts = stored.split("$")
    return len(parts) != 6 or parts[0] != "scrypt" or (int(parts[1]), int(parts[2]), int(parts[3])) != (
        SCRYPT_N, SCRYPT_R, SCRYPT_P)


# Checked when the username does not exist, so a wrong username takes as long as a wrong password and the timing
# does not reveal which usernames exist.
_DUMMY_HASH = hash_password(secrets.token_hex(16))


def _too_simple(password: str) -> bool:
    """Repeated or sequential characters: fewer than 5 different characters, or at least half of the password made
    of runs of 4 or more from an alphabet, digit or keyboard row (forwards or backwards)."""
    lowered = password.lower()
    if len(set(lowered)) < 5:
        return True
    rows = [text for sequence in _SEQUENCES for text in (sequence, sequence[::-1])]
    in_run = [False] * len(lowered)
    for i in range(len(lowered) - 3):
        if any(lowered[i:i + 4] in row for row in rows):
            in_run[i:i + 4] = [True] * 4
    return sum(in_run) * 2 >= len(lowered)


def password_problem(password: str, username: str = "", display_name: str = "") -> str | None:
    """Why a new password is not acceptable, or None. NIST SP 800-63B rules (see the module docstring)."""
    if not PASSWORD_MIN <= len(password) <= PASSWORD_MAX:
        return (f"Use {PASSWORD_MIN} to {PASSWORD_MAX} characters. A few unrelated words make a long, "
                "memorable password.")
    lowered = unicodedata.normalize("NFKC", password).lower()
    if lowered in _BLOCKED or lowered.replace(" ", "") in _BLOCKED or _too_simple(lowered):
        return "This password is too common or too easy to guess. Choose something less predictable."
    names = [n.lower() for n in (username, *display_name.split()) if len(n) >= 3]
    if any(n in lowered for n in names):
        return "The password must not contain your username or name."
    if any(word in lowered and len(lowered.replace(word, "")) < PASSWORD_MIN for word in _CONTEXT_WORDS):
        return "The password leans too much on an obvious word (such as the app's name). Add more of your own."
    return None


def check_password_rules(password: str, field: str = "password", username: str = "", display_name: str = "") -> None:
    """Raise a 422 naming ``field`` when ``password_problem`` finds a problem."""
    problem = password_problem(password, username, display_name)
    if problem:
        raise ApiError(422, "validation_error", "1 field needs attention.", fields=[{"field": field,
                                                                                     "message": problem}])


# ----------------------------------------------------------------------------- security log
def audit(event: str, actor: str | None = None, target: str | None = None, address: str | None = None,
          details: str = "") -> None:
    """Write one security log entry; a logging failure is reported but never blocks the user's action."""
    try:
        db.insert_audit_event(event, actor, target, address, details)
    except Exception:  # noqa: BLE001 - the log must not take the app down with it
        logger.exception("could not write the security log entry %s", event)


def client_address(request: Request) -> str | None:
    """The caller's network address (behind a proxy, uvicorn's --proxy-headers makes this the real client)."""
    return request.client.host if request.client else None


# ----------------------------------------------------------------------------- sign-in limits
def _since(now: datetime, window: timedelta) -> str:
    return (now - window).strftime(db.TIME_FORMAT)


def _limit_keys(username: str, address: str | None) -> dict[str, str]:
    """The keys a sign-in attempt is counted under (an attempt without an address is counted by username only)."""
    keys = {"username": username}
    if address:
        keys["pair"] = f"{username}|{address}"
        keys["address"] = address
    return keys


def _wait_seconds(keys: dict[str, str], now: datetime) -> int:
    """Seconds until every limit allows another attempt (0 = allowed now)."""
    since = _since(now, FAILURE_WINDOW)
    wait = 0
    for kind, key in keys.items():
        times = db.login_failures(kind, key, since)
        if len(times) >= LIMITS[kind]:
            oldest_counted = db.parse_time(times[-LIMITS[kind]])
            wait = max(wait, int((oldest_counted + FAILURE_WINDOW - now).total_seconds()) + 1)
    return wait


# ----------------------------------------------------------------------------- sessions
def _token_hash(token: str) -> str:
    """The stored form of a session token. A fast hash is enough: the token is 256 random bits, not a password."""
    return hashlib.sha256(token.encode("ascii")).hexdigest()


def _later(hours: float) -> str:
    return (datetime.now(timezone.utc) + timedelta(hours=hours)).strftime(db.TIME_FORMAT)


def cookie_name(secure: bool) -> str:
    """The session cookie's name: with the ``__Host-`` prefix when it is sent over HTTPS only."""
    return SECURE_COOKIE_NAME if secure else COOKIE_NAME


def public_user(user: dict[str, Any]) -> dict[str, Any]:
    """The fields of an account the API may return (never the password hash)."""
    return {key: user[key] for key in ("id", "username", "display_name", "role", "active", "created_at")}


def login(username: str, password: str, session_hours: float, address: str | None = None) -> tuple[dict, str]:
    """Check a username and password; return the account and a new session token.

    Raises 429 while a limit is reached, and 401 for a wrong username, wrong password or a deactivated account. The
    401 message is the same in every case, so it does not reveal which usernames exist.
    """
    name = username.strip()
    keys = _limit_keys(name.lower(), address)
    now = datetime.now(timezone.utc)
    wait = _wait_seconds(keys, now)
    if wait:
        audit("sign_in_blocked", target=name.lower(), address=address)
        minutes = max(1, round(wait / 60))
        raise ApiError(429, "too_many_attempts",
                       f"Too many failed sign-ins. Try again in about {minutes} minute(s).")
    user = db.get_login(name)
    password_ok = verify_password(password, user["password_hash"] if user else _DUMMY_HASH)
    if not (user and password_ok and user["active"]):
        db.add_login_failures(list(keys.items()), now.strftime(db.TIME_FORMAT))
        db.prune_login_failures(_since(now, 2 * FAILURE_WINDOW))
        reason = "unknown username" if not user else "deactivated account" if password_ok else "wrong password"
        audit("sign_in_failed", target=name.lower(), address=address, details=reason)
        logger.info("failed sign-in for username %r from %s", name.lower(), address)
        raise ApiError(401, "invalid_credentials", "The username or password is not correct.")
    db.clear_login_failures("pair", keys.get("pair", ""))
    if needs_rehash(user["password_hash"]):
        db.update_user(user["id"], {"password_hash": hash_password(password)})   # upgrade to today's settings
    token = secrets.token_urlsafe(32)                                             # 256 random bits
    db.insert_session(_token_hash(token), user["id"], _later(session_hours))
    audit("sign_in", actor=user["username"], address=address)
    logger.info("signed in: %s", user["username"])
    return public_user(user), token


def logout(token: str | None, address: str | None = None) -> None:
    """End the session behind a token (nothing happens when there is none)."""
    if not token:
        return
    token_hash = _token_hash(token)
    user = db.session_user(token_hash, db.utc_now_text(), "")
    db.delete_session(token_hash)
    if user:
        audit("sign_out", actor=user["username"], address=address)


def user_for_token(token: str | None, session_hours: float, session_max_hours: float) -> dict[str, Any] | None:
    """The account behind a valid session token, extending its idle limit; None when not signed in."""
    if not token:
        return None
    token_hash = _token_hash(token)
    user = db.session_user(token_hash, db.utc_now_text(), _later(-session_max_hours))
    if user:
        db.extend_session(token_hash, _later(session_hours))
    return user


# ----------------------------------------------------------------------------- request checks (dependencies)
def session_token(request: Request) -> str | None:
    """The session token from the cookie of the current mode only.

    Over HTTPS only the ``__Host-`` cookie counts. The browser guarantees that cookie was set by this exact host
    over HTTPS; a plain ``fraudlens_session`` cookie could have been planted by a neighbouring subdomain or over
    plain HTTP, for example to sign the victim into the attacker's account. Turning HTTPS on therefore asks everyone
    to sign in once more.
    """
    return request.cookies.get(cookie_name(request.app.state.settings.cookie_secure))


async def require_user(request: Request) -> dict[str, Any]:
    """Dependency: the signed-in account, or a 401. Also records who is acting, for ``created_by``.

    ``async`` on purpose: it then runs in the request's own context, so the context variable it sets is visible
    to the endpoint, the services and any worker thread they start. Its database calls are short local queries.
    """
    settings = request.app.state.settings
    user = user_for_token(session_token(request), settings.session_hours, settings.session_max_hours)
    if user is None:
        raise ApiError(401, "not_authenticated", "Please sign in to continue.")
    request.state.user = user
    _acting_user.set(user["username"])
    return user


async def require_admin(request: Request) -> dict[str, Any]:
    """Dependency: like ``require_user``, but only for administrators (403 for an analyst)."""
    user = await require_user(request)
    if user["role"] != "admin":
        audit("forbidden", actor=user["username"], target=request.url.path, address=client_address(request))
        raise ApiError(403, "forbidden", "Only an administrator can do this.")
    return user


def acting_username() -> str | None:
    """Username of the account making the current request (None outside a request, for example in a script)."""
    return _acting_user.get()


# ----------------------------------------------------------------------------- account management
def create_user(username: str, display_name: str, password: str, role: str, actor: str | None = None,
                address: str | None = None) -> dict[str, Any]:
    """Create an account (409 when the username is taken, 422 for a bad password or role)."""
    if role not in ROLES:
        raise ApiError(422, "validation_error", "1 field needs attention.",
                       fields=[{"field": "role", "message": f"Choose one of: {', '.join(ROLES)}."}])
    check_password_rules(password, "password", username, display_name)
    try:
        user = db.insert_user(username.strip(), display_name.strip(), role, hash_password(password))
    except db.IntegrityError:
        raise ApiError(409, "conflict", f"The username '{username.strip()}' is already taken.") from None
    audit("user_created", actor=actor, target=user["username"], address=address, details=f"role={role}")
    logger.info("account created: %s (%s)", user["username"], role)
    return public_user(user)


def update_user(actor: dict[str, Any], user_id: int, changes: dict[str, Any], address: str | None = None
                ) -> dict[str, Any]:
    """An administrator changes an account: name, role, active flag or a new password.

    An administrator cannot remove their own admin role or deactivate themselves, so the app can never be left
    without an administrator by accident. Deactivating an account or setting its password ends its sessions.
    """
    target = db.get_user(user_id)
    if target is None:
        raise ApiError(404, "not_found", f"There is no account with id {user_id}.")
    if user_id == actor["id"] and (changes.get("role", "admin") != "admin" or changes.get("active", True) is False):
        raise ApiError(409, "conflict", "You cannot remove your own administrator access.")
    updates = {k: v for k, v in changes.items() if k in ("display_name", "role", "active")}
    if "display_name" in updates:
        updates["display_name"] = updates["display_name"].strip()
    if "password" in changes:
        check_password_rules(changes["password"], "password", target["username"],
                             updates.get("display_name", target["display_name"]))
        updates["password_hash"] = hash_password(changes["password"])
    if updates:
        db.update_user(user_id, updates)
    if changes.get("active") is False or "password" in changes:
        db.delete_user_sessions(user_id)
    # The log names what changed, never a password.
    described = ", ".join(f"{k}={v}" for k, v in changes.items() if k != "password")
    if "password" in changes:
        described = ", ".join(filter(None, [described, "password reset"]))
    audit("user_updated", actor=actor["username"], target=target["username"], address=address, details=described)
    return public_user(db.get_user(user_id))


def change_own_password(user: dict[str, Any], current: str, new: str, token: str | None,
                        address: str | None = None) -> None:
    """The signed-in user changes their password; their other sessions end, this one stays."""
    login_row = db.get_login(user["username"])
    if not login_row or not verify_password(current, login_row["password_hash"]):
        audit("password_change_failed", actor=user["username"], address=address)
        raise ApiError(422, "validation_error", "1 field needs attention.",
                       fields=[{"field": "current_password", "message": "This is not your current password."}])
    check_password_rules(new, "new_password", user["username"], user["display_name"])
    db.update_user(user["id"], {"password_hash": hash_password(new)})
    db.delete_user_sessions(user["id"], keep_token_hash=_token_hash(token) if token else None)
    audit("password_changed", actor=user["username"], address=address)
