"""Settings of the web layer, read from environment variables with safe defaults.

Settings are plain values (database address, allowed browser origins, version, log level, sign-in limits). They
are read when the app is created, not when this module is imported, so tests can pass their own ``Settings`` to
``create_app`` (for example another database schema).

Secrets are never written in the code or the repository. Put them in ``backend/.env`` (ignored by git; copy
``backend/.env.example``) or in the real environment, which wins over the file.

Environment variables:

* ``FRAUDLENS_DATABASE_URL`` **required**: the PostgreSQL address, for example
  ``postgresql://fraudlens:PASSWORD@localhost:5432/fraudlens``
* ``FRAUDLENS_DB_SCHEMA``    PostgreSQL schema holding the tables; default ``public``
* ``FRAUDLENS_CORS_ORIGINS`` comma-separated browser origins; default ``http://localhost:5173`` and ``http://127.0.0.1:5173``
* ``FRAUDLENS_VERSION``      version string shown by ``/api/health``; default ``1.0.0``
* ``FRAUDLENS_LOG_LEVEL``    ``DEBUG``, ``INFO`` (default), ``WARNING`` ...
* ``FRAUDLENS_ASSISTANT``    ``off`` (default) or ``on``: load the optional language-model chatbot in the background
* ``FRAUDLENS_ASSISTANT_DEVICE`` torch device for the chatbot, e.g. ``cuda:0`` or ``cpu``; default: the NVIDIA GPU
* ``FRAUDLENS_SESSION_HOURS`` hours of inactivity after which a sign-in ends; default ``8``
* ``FRAUDLENS_SESSION_MAX_HOURS`` hours after which a sign-in ends even if it is used all the time; default ``24``
* ``FRAUDLENS_COOKIE_SECURE`` ``on`` sends the sign-in cookie over HTTPS only and adds HSTS (use it whenever the app
  is served over HTTPS); default ``off``, because the local development servers use plain HTTP
* ``FRAUDLENS_API_DOCS``     ``on`` or ``off``: serve the interactive API documentation (``/docs``, ``/redoc``,
  ``/openapi.json``); default: on locally, off when ``FRAUDLENS_COOKIE_SECURE`` is on, so a public server does not
  hand outsiders a map of the API
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

# backend/app/config.py -> backend
BACKEND_DIR: Path = Path(__file__).resolve().parents[1]
# Read backend/.env once; variables already set in the environment are kept (the environment wins).
load_dotenv(BACKEND_DIR / ".env", override=False)

# Vite serves the front end on "localhost", but a browser opened on 127.0.0.1 is a different origin to CORS, so
# both are allowed by default (the front end reads from port 8000 whatever host it is opened on).
DEFAULT_ORIGINS: tuple[str, ...] = ("http://localhost:5173", "http://127.0.0.1:5173")
_TRUE = ("on", "1", "true", "yes")


def _env_url() -> str:
    return os.environ.get("FRAUDLENS_DATABASE_URL", "").strip()


def _env_schema() -> str:
    return os.environ.get("FRAUDLENS_DB_SCHEMA", "public").strip() or "public"


@dataclass(frozen=True)
class Settings:
    """All run-time settings of the back end (immutable, so nothing changes them behind a request's back)."""

    database_url: str = field(default_factory=_env_url, repr=False)   # repr=False: it contains a password
    db_schema: str = field(default_factory=_env_schema)
    cors_origins: tuple[str, ...] = DEFAULT_ORIGINS
    version: str = "1.0.0"
    log_level: str = "INFO"
    # The chatbot is optional and costs 6.4 GB of GPU memory, so it is off unless someone turns it on.
    assistant: str = "off"
    assistant_device: str | None = None
    session_hours: float = 8.0
    session_max_hours: float = 24.0
    cookie_secure: bool = False
    # None follows cookie_secure: documentation on for local HTTP, off for a public HTTPS server (see docs_enabled).
    api_docs: bool | None = None

    @property
    def docs_enabled(self) -> bool:
        """Whether /docs, /redoc and /openapi.json are served."""
        return (not self.cookie_secure) if self.api_docs is None else self.api_docs

    @classmethod
    def from_env(cls) -> "Settings":
        """Build the settings from environment variables, falling back to the defaults above."""
        origins = os.environ.get("FRAUDLENS_CORS_ORIGINS")
        docs = os.environ.get("FRAUDLENS_API_DOCS", "").strip().lower()
        return cls(
            database_url=_env_url(),
            db_schema=_env_schema(),
            # Split on commas and drop blanks so "a, b," works the way a person expects.
            cors_origins=tuple(o.strip() for o in origins.split(",") if o.strip()) if origins else DEFAULT_ORIGINS,
            version=os.environ.get("FRAUDLENS_VERSION", "1.0.0"),
            log_level=os.environ.get("FRAUDLENS_LOG_LEVEL", "INFO").upper(),
            # Anything but a clear "on" keeps the assistant off, so a typo can never start a 6.4 GB download.
            assistant="on" if os.environ.get("FRAUDLENS_ASSISTANT", "off").strip().lower() in _TRUE else "off",
            assistant_device=os.environ.get("FRAUDLENS_ASSISTANT_DEVICE", "").strip() or None,
            session_hours=float(os.environ.get("FRAUDLENS_SESSION_HOURS", "8")),
            session_max_hours=float(os.environ.get("FRAUDLENS_SESSION_MAX_HOURS", "24")),
            cookie_secure=os.environ.get("FRAUDLENS_COOKIE_SECURE", "off").strip().lower() in _TRUE,
            api_docs=(docs in _TRUE) if docs else None,
        )
