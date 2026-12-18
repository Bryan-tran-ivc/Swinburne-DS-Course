"""pytest setup: import paths, and a private PostgreSQL schema for this test run.

* `app` lives in backend/; the Assignment 2 packages (utils, training_model, ...) live in backend/ml. The saved
  models are pickles that name their classes by module, so backend/ml must be importable as the top level.
* The web tests need PostgreSQL. They use the database in ``FRAUDLENS_TEST_DATABASE_URL`` (``backend/.env``), never
  the app's own database, and every run works in fresh schemas named ``t<run id>_...`` that are dropped at the end.
  The ML tests need no database.
"""

import os
import secrets
import sys
from pathlib import Path

from dotenv import load_dotenv

BACKEND = Path(__file__).resolve().parents[1]

for folder in (BACKEND, BACKEND / "ml"):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))

load_dotenv(BACKEND / ".env", override=False)
# Every schema this run creates starts with this prefix, so the clean-up never touches anything else.
RUN_PREFIX = f"t{secrets.token_hex(4)}"
_test_url = os.environ.get("FRAUDLENS_TEST_DATABASE_URL", "").strip()
# Point the app at the TEST database before it is imported, so no test can write to the real one. Without a test
# database the URL is emptied, and a web test fails with "No database is configured" instead of using the real one.
os.environ["FRAUDLENS_DATABASE_URL"] = _test_url
os.environ["FRAUDLENS_DB_SCHEMA"] = f"{RUN_PREFIX}_main"


def pytest_sessionfinish(session, exitstatus):
    """Drop every schema this run created."""
    if not _test_url:
        return
    import psycopg

    from app import db
    db.close()   # the app's pool holds connections into these schemas; closing it also lets Python exit at once
    with psycopg.connect(_test_url, autocommit=True) as conn:
        schemas = [r[0] for r in conn.execute("SELECT schema_name FROM information_schema.schemata "
                                              "WHERE schema_name LIKE %s", (RUN_PREFIX + "\\_%",))]
        for schema in schemas:
            conn.execute(f'DROP SCHEMA "{schema}" CASCADE')   # names come from this run's own prefix
