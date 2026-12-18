"""The FastAPI application: ``create_app()`` builds it, ``app`` is what uvicorn serves.

Run it with ``uvicorn app.main:app --port 8000`` from the ``backend`` folder.

* Routers are found automatically: every module in ``app/routers`` that defines ``router`` is included, so a new
  endpoint file needs no change here.
* Every router needs a signed-in user (``auth.require_user``) except the ones in ``PUBLIC_ROUTERS``. Protection is
  the default, so a new endpoint file cannot be left open by mistake.
* Start-up only prepares the database. No model is loaded until the first prediction, so the server is ready in
  well under a second.
* Every request is logged in one line (method, path, status, duration). Payment values are never logged.
* Unexpected exceptions become the generic 500 error shape here, inside the CORS layer, so even a 500 reaches the
  browser with its CORS headers.
"""

from __future__ import annotations

import importlib
import logging
import pkgutil
import time
from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.responses import Response
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app import db, routers
from app.config import Settings
from app.errors import error_response, register_error_handlers, unexpected_error_response
from app.services import assistant, auth

request_logger = logging.getLogger("fraudlens.request")

# Router modules anyone may call without signing in: the status check and signing in itself.
PUBLIC_ROUTERS = {"health", "auth"}

API_DESCRIPTION = """
FraudLens scores a payment with the machine-learning models trained in Assignment 2 and explains the result in
plain English.

* A **flag** means *review this payment*, never *this is fraud*.
* Every result belongs to one dataset; datasets are never mixed.
* Errors always look like `{"error": {"code", "message", "fields"?, "rows"?}}`.
"""

TAGS_METADATA = [
    {"name": "health", "description": "Service status. Open to everyone."},
    {"name": "auth", "description": "Sign in and out. The session is an `HttpOnly` cookie; every other endpoint "
                                    "answers 401 without it."},
    {"name": "users", "description": "Account management, for administrators only."},
    {"name": "datasets", "description": "Datasets, their models, input schemas and sample payments."},
    {"name": "predictions", "description": "Score payments (one at a time or as a CSV batch), manage the saved "
                                           "results (review queue) and export them."},
    {"name": "analytics", "description": "Summaries of saved results (counts, flag rate, charts) and the "
                                         "Assignment 2 model metrics."},
    {"name": "thresholds", "description": "Precision, recall and alert counts for a model at any review "
                                          "threshold, from the validation scores."},
    {"name": "monitor", "description": "Live monitor: replay recorded test-period payments as a Server-Sent "
                                       "Events stream, scoring each one."},
    {"name": "assistant", "description": "Optional chatbot that explains a saved result in plain English. A "
                                          "language model answers when it is loaded; a template written from "
                                          "the saved result answers otherwise."},
]


class RequestLogMiddleware:
    """Log one line per request and turn unexpected exceptions into the generic 500 response.

    Written as plain ASGI middleware (not ``BaseHTTPMiddleware``) so that streaming responses, such as the live
    monitor's event stream added later, pass through untouched.
    """

    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        """Wrap one HTTP request: time it, remember the status, log it."""
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        started = time.perf_counter()
        status = {"code": 500}
        response_started = {"value": False}

        async def send_and_note(message: Message) -> None:
            """Pass a message on and remember the status code of the response."""
            if message["type"] == "http.response.start":
                status["code"] = message["status"]
                response_started["value"] = True
            await send(message)

        try:
            await self.app(scope, receive, send_and_note)
        except Exception as error:  # noqa: BLE001 - this is the last line of defence, it must catch everything
            response = unexpected_error_response(error)
            if response_started["value"]:
                raise  # the response is already on its way (streaming); nothing sensible can be sent
            status["code"] = response.status_code
            await response(scope, receive, send)
        finally:
            milliseconds = (time.perf_counter() - started) * 1000
            request_logger.info("%s %s -> %s in %.0f ms", scope["method"], scope["path"], status["code"],
                                milliseconds)


# Headers sent with every response. The API returns only JSON, CSV and an event stream, so its Content Security
# Policy allows nothing at all; the interactive documentation pages load Swagger UI from a CDN and are left out.
SECURITY_HEADERS = [
    (b"x-content-type-options", b"nosniff"),               # never guess a type (no JSON run as a script)
    (b"x-frame-options", b"DENY"),                          # never shown inside a frame (clickjacking)
    (b"referrer-policy", b"no-referrer"),
    (b"cross-origin-opener-policy", b"same-origin"),
    (b"permissions-policy", b"camera=(), microphone=(), geolocation=()"),
]
API_ONLY_HEADERS = [
    (b"content-security-policy", b"default-src 'none'; frame-ancestors 'none'"),
    (b"cache-control", b"no-store"),                        # results and account data are never cached
]
DOC_PATHS = ("/docs", "/redoc", "/openapi.json")
UNSAFE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}
# Largest request body accepted: the 2 MB CSV batch limit (services/batch.py MAX_BYTES) plus room for the
# multipart wrapping. Every other request is a small JSON body.
MAX_REQUEST_BYTES = 3 * 1024 * 1024


class _BodyTooLarge(Exception):
    """Raised inside the app's ``receive`` when a request body passes ``MAX_REQUEST_BYTES``."""


class BodySizeLimitMiddleware:
    """Refuse a request body larger than ``max_bytes`` with 413, before it is stored anywhere.

    FastAPI reads a request's body (and Starlette writes an uploaded file to a temporary file, with no size limit)
    *before* it runs the sign-in check, so without this anyone could fill the server's memory or disk with one
    request. A ``Content-Length`` above the limit is refused at once; a body sent without one (chunked) is counted
    as it arrives and refused as soon as it passes the limit, whatever the endpoint would have answered.
    """

    def __init__(self, app: ASGIApp, max_bytes: int = MAX_REQUEST_BYTES):
        self.app = app
        self.max_bytes = max_bytes

    def _too_large(self) -> Response:
        return error_response(413, "request_too_large",
                              f"The request is larger than {self.max_bytes // (1024 * 1024)} MB and was refused.")

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        """Check the declared length, then count the body as the app reads it."""
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        declared = dict(scope.get("headers") or []).get(b"content-length")
        if declared is not None and declared.isdigit() and int(declared) > self.max_bytes:
            await self._too_large()(scope, receive, send)
            return
        state = {"received": 0, "exceeded": False, "answered": False}

        async def counting_receive() -> Message:
            message = await receive()
            if message["type"] == "http.request":
                state["received"] += len(message.get("body", b""))
                if state["received"] > self.max_bytes:
                    state["exceeded"] = True
                    raise _BodyTooLarge
            return message

        async def guarded_send(message: Message) -> None:
            # Once the limit is passed, whatever the app answers (FastAPI turns the error into a 400) is replaced.
            if state["exceeded"]:
                if not state["answered"]:
                    state["answered"] = True
                    await self._too_large()(scope, receive, send)
                return
            await send(message)

        try:
            await self.app(scope, counting_receive, guarded_send)
        except Exception:
            if not state["exceeded"]:
                raise
        if state["exceeded"] and not state["answered"]:
            state["answered"] = True
            await self._too_large()(scope, receive, send)


class SecurityMiddleware:
    """Security headers on every response, and a cross-site request check on every state-changing request.

    Cross-site request forgery is stopped first by the ``SameSite=Lax`` session cookie, which the browser does not
    send with a form or script request from another site. As a second layer, a POST, PUT, PATCH or DELETE whose
    ``Origin`` header names a site that is not allowed (``FRAUDLENS_CORS_ORIGINS`` or the API's own address) is
    refused with 403 before it reaches any endpoint. Browsers always send ``Origin`` on such requests; a request
    without one (curl, the test client) did not come from another web page.
    """

    def __init__(self, app: ASGIApp, allowed_origins: tuple[str, ...], hsts: bool):
        self.app = app
        self.allowed = set(allowed_origins)
        self.hsts = hsts

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        """Check the origin of unsafe requests, then add the headers to the response."""
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        headers = dict(scope.get("headers") or [])
        origin = headers.get(b"origin", b"").decode("latin-1")
        # "null" (a sandboxed frame or a local file) is a foreign origin too: an attacker can produce it.
        foreign = origin and origin not in self.allowed and origin != self._own_origin(scope, headers)
        if scope["method"] in UNSAFE_METHODS and foreign:
            response = error_response(403, "cross_site_request", "This request came from another website and was "
                                                                  "refused.")
            await response(scope, receive, self._with_headers(send, scope))
            return
        await self.app(scope, receive, self._with_headers(send, scope))

    @staticmethod
    def _own_origin(scope: Scope, headers: dict) -> str:
        """The API's own origin as the browser sees it (scheme and Host header)."""
        return f"{scope.get('scheme', 'http')}://{headers.get(b'host', b'').decode('latin-1')}"

    def _with_headers(self, send: Send, scope: Scope) -> Send:
        extra = list(SECURITY_HEADERS)
        if not scope["path"].startswith(DOC_PATHS):
            extra += API_ONLY_HEADERS
        if self.hsts:
            extra.append((b"strict-transport-security", b"max-age=31536000; includeSubDomains"))

        async def send_with_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                present = {name.lower() for name, _ in message.get("headers", [])}
                message["headers"] = list(message.get("headers", [])) + [h for h in extra if h[0] not in present]
            await send(message)

        return send_with_headers


class _ClientResetFilter(logging.Filter):
    """Drop asyncio's traceback for a browser that closed a connection abruptly.

    On Windows the default event loop logs ``ConnectionResetError: [WinError 10054]`` (from
    ``_call_connection_lost``) whenever a browser drops a keep-alive or event-stream connection, for example when the
    analyst navigates away from the live monitor. Nothing is wrong and nothing is lost, but it looks like a crash in
    the console. Only that one error is hidden; every other asyncio message still shows.
    """

    def filter(self, record: logging.LogRecord) -> bool:
        """Return False (drop the record) for the harmless connection-reset traceback."""
        error = record.exc_info[1] if record.exc_info else None
        return not (isinstance(error, ConnectionResetError) and "_call_connection_lost" in record.getMessage())


def configure_logging(level: str) -> None:
    """Show the app's log lines when nothing else has set logging up (it does not override uvicorn or pytest)."""
    logging.getLogger("asyncio").addFilter(_ClientResetFilter())
    if not logging.getLogger().handlers:
        logging.basicConfig(level=level, format="%(asctime)s %(levelname)-7s %(name)s: %(message)s")
    logging.getLogger("fraudlens").setLevel(level)


def include_all_routers(app: FastAPI) -> None:
    """Include the ``router`` of every module in ``app/routers`` (alphabetical order, ``_``-prefixed skipped).

    Every router except those in ``PUBLIC_ROUTERS`` gets the sign-in check.
    """
    for module_info in sorted(pkgutil.iter_modules(routers.__path__), key=lambda m: m.name):
        if module_info.name.startswith("_"):
            continue
        module = importlib.import_module(f"{routers.__name__}.{module_info.name}")
        if hasattr(module, "router"):
            guard = [] if module_info.name in PUBLIC_ROUTERS else [Depends(auth.require_user)]
            app.include_router(module.router, dependencies=guard)


def create_app(settings: Settings | None = None) -> FastAPI:
    """Build the application. Pass ``Settings`` to override the environment (tests use a temporary database)."""
    settings = settings or Settings.from_env()
    configure_logging(settings.log_level)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        """Start-up: connect to PostgreSQL and create the tables when missing. No model is loaded here."""
        db.configure(settings.database_url, settings.db_schema)
        assistant.start(app)   # loads the optional chatbot in the background; a no-op while it is off
        yield

    # The interactive documentation is off on a public HTTPS server unless asked for (Settings.docs_enabled).
    docs = settings.docs_enabled
    app = FastAPI(title="FraudLens API", version=settings.version, description=API_DESCRIPTION,
                  openapi_tags=TAGS_METADATA, lifespan=lifespan, docs_url="/docs" if docs else None,
                  redoc_url="/redoc" if docs else None, openapi_url="/openapi.json" if docs else None)
    app.state.settings = settings
    app.state.assistant_status = "off"   # the optional chatbot package changes this when it loads

    # Order matters: the last middleware added is the outermost. CORS is outermost so that every response,
    # including errors, carries its headers. The body limit is innermost, so its 413 is logged and gets the
    # security and CORS headers like any other answer.
    app.add_middleware(BodySizeLimitMiddleware)
    app.add_middleware(RequestLogMiddleware)
    app.add_middleware(SecurityMiddleware, allowed_origins=settings.cors_origins, hsts=settings.cookie_secure)
    # allow_credentials lets the browser send the session cookie from the front end's port to this one. It is
    # only safe with an explicit origin list, which cors_origins always is (never "*").
    app.add_middleware(CORSMiddleware, allow_origins=list(settings.cors_origins), allow_methods=["*"],
                       allow_headers=["*"], allow_credentials=True,
                       # Browsers hide this header from scripts unless it is exposed; the front end reads the
                       # export file's name from it.
                       expose_headers=["Content-Disposition"])
    register_error_handlers(app)
    include_all_routers(app)
    return app


app = create_app()
