"""PostgreSQL storage for saved predictions, reviews, accounts and the security log (psycopg 3).

All SQL of the project lives in this module. Design choices:

* ``predictions`` holds the saved results; ``users`` and ``sessions`` hold the accounts and their sign-ins (only a
  hash of each password and of each session token is stored); ``login_attempts`` counts failed sign-ins, so the
  limit holds across server processes and restarts; ``audit_events`` is the security log (who did what, when,
  from which address).
* Everything the review queue filters, sorts or charts on is a real column (``dataset``, ``score``, ``flagged``,
  ``status``, ``amount`` ...); the nested parts that are only displayed (factors, explanation, extras, inputs,
  warnings) are ``JSONB``.
* One connection pool per process (``psycopg_pool``). ``connection()`` borrows a connection for one transaction:
  commit on success, roll back on error, always returned to the pool.
* Every value reaches SQL as a bound parameter (``%s``), never as text, which is what stops SQL injection. The
  only text put into a statement is a column name or sort direction taken from a fixed whitelist in this module,
  and the schema name, which must match ``SCHEMA_PATTERN``.
* Tables live in one PostgreSQL schema (``public`` in production). The tests give every run, and every isolated
  test, its own empty schema; ``configure`` and ``use_schema`` choose it.
* The functions take and return plain dictionaries ("records"). Turning a record into the API's Prediction
  object (model name, nested review) is done by ``services/scoring.py``.
"""

from __future__ import annotations

import re
import threading
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Any, Iterator

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from psycopg_pool import ConnectionPool

TIME_FORMAT = "%Y-%m-%dT%H:%M:%SZ"  # UTC, to the second, sortable as text

# Raised when a unique column (a username) would be repeated; callers turn it into a 409.
IntegrityError = psycopg.errors.UniqueViolation

# Columns holding nested data as JSONB: record key -> column name.
_JSON_COLUMNS = {"factors": "factors_json", "explanation": "explanation_json", "extras": "extras_json",
                 "inputs": "inputs_json", "warnings": "warnings_json", "scoring_context": "scoring_context_json"}

# Plain columns written by ``insert_prediction`` (everything except ``id``, the review columns and the JSON ones).
_PLAIN_COLUMNS = ("created_at", "source", "dataset", "model_key", "score", "score_kind", "threshold",
                  "high_threshold", "score_ratio", "flagged", "risk_level", "amount", "entity_id",
                  "base_sample_id", "batch_id", "actual_label", "history_source", "latency_ms", "created_by")

# What the caller may sort by (API name -> column). Anything else is rejected before it reaches SQL.
SORT_COLUMNS = {"created_at": "created_at", "score": "score", "score_ratio": "score_ratio"}
SORT_ORDERS = {"asc": "ASC", "desc": "DESC"}

# Statements run in order by ``init_db``; each is safe to run again on an existing schema.
_SCHEMA = [
    """CREATE TABLE IF NOT EXISTS predictions (
        id               BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
        created_at       TEXT             NOT NULL,
        source           TEXT             NOT NULL CHECK (source IN ('form', 'batch', 'monitor')),
        dataset          TEXT             NOT NULL,
        model_key        TEXT             NOT NULL,
        score            DOUBLE PRECISION NOT NULL,
        score_kind       TEXT             NOT NULL,
        threshold        DOUBLE PRECISION NOT NULL,
        high_threshold   DOUBLE PRECISION NOT NULL,
        score_ratio      DOUBLE PRECISION NOT NULL,
        flagged          SMALLINT         NOT NULL CHECK (flagged IN (0, 1)),
        risk_level       TEXT             NOT NULL CHECK (risk_level IN ('low', 'medium', 'high')),
        amount           DOUBLE PRECISION,
        entity_id        TEXT,
        base_sample_id   INTEGER,
        batch_id         TEXT,
        actual_label     TEXT,
        history_source   TEXT             NOT NULL,
        latency_ms       INTEGER          NOT NULL,
        status           TEXT             NOT NULL DEFAULT 'new'
                         CHECK (status IN ('new', 'confirmed_fraud', 'cleared', 'escalated')),
        note             TEXT             NOT NULL DEFAULT '',
        reviewed_at      TEXT,
        created_by       TEXT,
        reviewed_by      TEXT,
        factors_json     JSONB            NOT NULL,
        explanation_json JSONB            NOT NULL,
        extras_json      JSONB            NOT NULL,
        inputs_json      JSONB            NOT NULL,
        warnings_json    JSONB            NOT NULL
    )""",
    "ALTER TABLE predictions ADD COLUMN IF NOT EXISTS scoring_context_json JSONB",
    "CREATE INDEX IF NOT EXISTS idx_predictions_dataset_created ON predictions (dataset, created_at)",
    "CREATE INDEX IF NOT EXISTS idx_predictions_entity ON predictions (dataset, entity_id)",
    "CREATE INDEX IF NOT EXISTS idx_predictions_status ON predictions (status)",
    "CREATE INDEX IF NOT EXISTS idx_predictions_batch ON predictions (batch_id)",
    """CREATE TABLE IF NOT EXISTS users (
        id               BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
        username         TEXT    NOT NULL,
        display_name     TEXT    NOT NULL,
        role             TEXT    NOT NULL CHECK (role IN ('analyst', 'admin')),
        password_hash    TEXT    NOT NULL,
        active           BOOLEAN NOT NULL DEFAULT TRUE,
        created_at       TEXT    NOT NULL
    )""",
    # Usernames are unique ignoring case ("Ana" and "ana" are the same account).
    "CREATE UNIQUE INDEX IF NOT EXISTS idx_users_username ON users (lower(username))",
    """CREATE TABLE IF NOT EXISTS sessions (
        token_hash       TEXT    PRIMARY KEY,
        user_id          BIGINT  NOT NULL REFERENCES users (id) ON DELETE CASCADE,
        created_at       TEXT    NOT NULL,
        expires_at       TEXT    NOT NULL
    )""",
    "CREATE INDEX IF NOT EXISTS idx_sessions_user ON sessions (user_id)",
    """CREATE TABLE IF NOT EXISTS login_attempts (
        id               BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
        kind             TEXT    NOT NULL CHECK (kind IN ('pair', 'username', 'address')),
        key              TEXT    NOT NULL,
        attempted_at     TEXT    NOT NULL
    )""",
    "CREATE INDEX IF NOT EXISTS idx_login_attempts_key ON login_attempts (kind, key, attempted_at)",
    """CREATE TABLE IF NOT EXISTS audit_events (
        id               BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
        at               TEXT    NOT NULL,
        event            TEXT    NOT NULL,
        actor            TEXT,
        target           TEXT,
        address          TEXT,
        details          TEXT    NOT NULL DEFAULT ''
    )""",
    "CREATE INDEX IF NOT EXISTS idx_audit_events_at ON audit_events (at)",
]

SCHEMA_PATTERN = re.compile(r"^[a-z_][a-z0-9_]{0,62}$")

_url: str | None = None                 # set by configure()
_schema: str = "public"                 # the schema in use; tests switch it
_pool: ConnectionPool | None = None
_ready_schemas: set[tuple[str, str]] = set()   # (url, schema) pairs whose tables exist
_lock = threading.Lock()


# ----------------------------------------------------------------------------- connection and schema
def configure(url: str, schema: str = "public") -> None:
    """Choose the database and schema (called when the app starts) and create the tables if they do not exist."""
    global _url, _schema, _pool
    if not url:
        raise RuntimeError("No database is configured. Set FRAUDLENS_DATABASE_URL (see the README, section 2).")
    with _lock:
        if url != _url:
            if _pool is not None:
                _pool.close()
            # Small pool: the API runs one process, and PostgreSQL's default limit is 100 connections.
            _pool = ConnectionPool(url, min_size=1, max_size=10, kwargs={"row_factory": dict_row}, open=True)
            _url = url
    use_schema(schema)


def close() -> None:
    """Close the connection pool; scripts call this before exiting, or the pool's threads delay the exit."""
    global _url, _pool
    with _lock:
        if _pool is not None:
            _pool.close()
        _pool, _url = None, None


def use_schema(schema: str) -> None:
    """Switch to another schema of the same database (tests), creating its tables when missing."""
    global _schema
    if not SCHEMA_PATTERN.match(schema):
        raise ValueError(f"not a valid schema name: {schema!r}")
    _schema = schema
    init_db()


def _ensure_pool() -> ConnectionPool:
    """The pool, configured from the environment when nothing configured it yet (scripts, tests)."""
    if _pool is None:
        from app.config import Settings   # here, not at the top, to avoid a circular import
        settings = Settings.from_env()
        configure(settings.database_url, settings.db_schema)
    return _pool


def init_db() -> None:
    """Create the schema, tables and indexes when missing (safe to call again)."""
    pool = _ensure_pool()
    with _lock, pool.connection() as conn:
        conn.execute(f'CREATE SCHEMA IF NOT EXISTS "{_schema}"')   # name checked by SCHEMA_PATTERN
        conn.execute("SELECT set_config('search_path', %s, true)", (_schema,))
        for statement in _SCHEMA:
            conn.execute(statement)
        _ready_schemas.add((_url, _schema))


@contextmanager
def connection() -> Iterator[psycopg.Connection]:
    """Borrow a connection for one transaction; commit on success, roll back on error, always give it back.

    The tables are created on first use, so code that never ran the app's start-up (a script, a test) still works.
    Rows come back as dictionaries.
    """
    pool = _ensure_pool()
    if (_url, _schema) not in _ready_schemas:
        init_db()
    with pool.connection() as conn:
        # Local to this transaction, so a connection returned to the pool keeps no setting.
        conn.execute("SELECT set_config('search_path', %s, true)", (_schema,))
        yield conn


def utc_now_text() -> str:
    """The current UTC time in the format stored in ``created_at``."""
    return datetime.now(timezone.utc).strftime(TIME_FORMAT)


def parse_time(text: str) -> datetime:
    """Read a stored timestamp back as an aware UTC datetime."""
    return datetime.strptime(text, TIME_FORMAT).replace(tzinfo=timezone.utc)


# ----------------------------------------------------------------------------- records
def _record(row: dict[str, Any]) -> dict[str, Any]:
    """Turn a database row into a record: JSON columns under their record names, ``flagged`` a real boolean."""
    record = {key: value for key, value in row.items() if not key.endswith("_json")}
    for key, column in _JSON_COLUMNS.items():
        record[key] = row[column]
    record["flagged"] = bool(record["flagged"])
    return record


def _insert_values(record: dict[str, Any]) -> list[Any]:
    """The parameters of one ``INSERT INTO predictions`` in ``_INSERT_SQL`` order."""
    values = [record.get(c) for c in _PLAIN_COLUMNS] + [Jsonb(record.get(k)) for k in _JSON_COLUMNS]
    values[_PLAIN_COLUMNS.index("flagged")] = int(bool(record["flagged"]))
    return values


_INSERT_COLUMNS = list(_PLAIN_COLUMNS) + list(_JSON_COLUMNS.values())
_INSERT_SQL = (f"INSERT INTO predictions ({', '.join(_INSERT_COLUMNS)}) "
               f"VALUES ({', '.join('%s' for _ in _INSERT_COLUMNS)}) RETURNING id")


def insert_prediction(record: dict[str, Any]) -> int:
    """Save one prediction (a new one always starts with status ``new``) and return its id."""
    with connection() as conn:
        return int(conn.execute(_INSERT_SQL, _insert_values(record)).fetchone()["id"])


def get_prediction(prediction_id: int) -> dict[str, Any] | None:
    """Return one record, or None when the id does not exist."""
    with connection() as conn:
        row = conn.execute("SELECT * FROM predictions WHERE id = %s", (prediction_id,)).fetchone()
    return _record(row) if row else None


def _like_pattern(text: str) -> str:
    """Wrap a search text for ``LIKE``, escaping ``%`` and ``_`` so they match themselves."""
    escaped = text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def list_predictions(*, dataset: str | None = None, risk_level: str | None = None, status: str | None = None,
                     flagged: bool | None = None, source: str | None = None, batch_id: str | None = None,
                     q: str | None = None, sort: str = "created_at", order: str = "desc", page: int = 1,
                     page_size: int = 25, created_from: str | None = None, created_to: str | None = None,
                     category_field: str | None = None, category_value: str | None = None, score_ranges=None, utc_slot=None,
                     min_ratio: float | None = None) -> tuple[list[dict[str, Any]], int]:
    """Return one page of records and the total number of matches.

    Filters are combined with AND. ``q`` matches the entity ID or the analyst's note. ``created_from`` /
    ``created_to`` (stored format, inclusive) and ``category_field`` + ``category_value`` are described at
    ``_filters_sql``; the caller must already have checked the field name against the dataset's schema. ``sort``
    and ``order`` must be in the whitelists above (a ``ValueError`` otherwise). Ties are broken by id so paging
    is stable.
    """
    if sort not in SORT_COLUMNS or order not in SORT_ORDERS:
        raise ValueError(f"cannot sort by '{sort}' in order '{order}'")
    # One WHERE builder for every query, so the queue, the export and the overview can never disagree.
    where, params = _filters_sql(dataset=dataset, risk_level=risk_level, status=status, flagged=flagged,
                                 source=source, batch_id=batch_id, q=q, created_from=created_from,
                                 created_to=created_to, category_field=category_field,
                                 category_value=category_value, score_ranges=score_ranges, utc_slot=utc_slot,
                                 min_ratio=min_ratio)
    direction = SORT_ORDERS[order]
    sql = (f"SELECT * FROM predictions{where} ORDER BY {SORT_COLUMNS[sort]} {direction}, id {direction} "
           "LIMIT %s OFFSET %s")
    with connection() as conn:
        total = conn.execute(f"SELECT COUNT(*) AS n FROM predictions{where}", params).fetchone()["n"]
        rows = conn.execute(sql, params + [page_size, (page - 1) * page_size]).fetchall()
    return [_record(r) for r in rows], int(total)


def update_review(prediction_id: int, status: str, note: str, reviewed_at: str,
                  reviewed_by: str | None = None, expected=None) -> bool:
    """Save the analyst's decision and who made it. Returns False when the id does not exist. Dataset labels are
    never touched."""
    with connection() as conn:
        sql = "UPDATE predictions SET status = %s, note = %s, reviewed_at = %s, reviewed_by = %s WHERE id = %s"
        params = [status, note, reviewed_at, reviewed_by, prediction_id]
        if expected:
            sql += " AND status = %s AND note = %s AND reviewed_at IS NOT DISTINCT FROM %s AND reviewed_by IS NOT DISTINCT FROM %s"
            params.extend(expected[k] for k in ("status", "note", "reviewed_at", "reviewed_by"))
        cursor = conn.execute(sql, params)
        return cursor.rowcount > 0


def delete_prediction(prediction_id: int) -> bool:
    """Delete one record. Returns False when the id does not exist."""
    with connection() as conn:
        return conn.execute("DELETE FROM predictions WHERE id = %s", (prediction_id,)).rowcount > 0


def entity_stats(dataset: str, entity_id: str, window_start: str) -> dict[str, Any]:
    """Summarise the earlier saved payments of one entity (for the server-side history).

    Returns the number and total of all earlier amounts, the time of the latest one, and the number and total
    inside the window that starts at ``window_start``. Amounts are absolute values (Xente amounts are signed).
    Payments without an amount are ignored. ``count`` is 0 when the entity has no earlier payments.
    """
    sql = ("SELECT COUNT(amount) AS count, COALESCE(SUM(ABS(amount)), 0) AS total, MAX(created_at) AS last_at, "
           "COUNT(CASE WHEN created_at >= %s THEN amount END) AS window_count, "
           "COALESCE(SUM(CASE WHEN created_at >= %s THEN ABS(amount) END), 0) AS window_total "
           "FROM predictions WHERE dataset = %s AND entity_id = %s AND amount IS NOT NULL")
    with connection() as conn:
        row = conn.execute(sql, (window_start, window_start, dataset, entity_id)).fetchone()
    return dict(row)


# ============================================================================= queries added by package B2
# Read-only queries for the export, analytics and monitor features, plus two helpers for batch uploads. They
# share ``_filters_sql`` below; the functions above are unchanged.
#
# Every filter is optional. ``created_from`` and ``created_to`` are stored-format timestamps (``TIME_FORMAT``)
# and are both inclusive.
def _filters_sql(*, dataset: str | None = None, risk_level: str | None = None, status: str | None = None,
                 flagged: bool | None = None, source: str | None = None, batch_id: str | None = None,
                 q: str | None = None, created_from: str | None = None, created_to: str | None = None,
                 category_field: str | None = None, category_value: str | None = None,
                 score_ranges=None, prediction_id: int | None = None, utc_slot: int | None = None,
                 min_ratio: float | None = None) -> tuple[str, list[Any]]:
    """Build the ``WHERE`` text (with a leading space, or empty) and its parameters for the B2 queries.

    Same meaning as the filters of ``list_predictions``, plus a time range and an optional category filter.
    Column names come from the fixed tuple below; every value goes through a ``%s`` placeholder.

    ``category_field`` + ``category_value`` keep the results whose saved input ``category_field`` equals
    ``category_value``. The field name is a bound *parameter* (the JSON key), never SQL text, and the caller
    checks it against the dataset's schema. The stored value is compared as text (``->>``), because a numeric
    category such as ``PricingStrategy`` may have been saved as a number or as a string.
    Both must be given together (``ValueError`` otherwise).
    """
    clauses: list[str] = []
    params: list[Any] = []
    if utc_slot is not None:
        clauses.append(f"{UTC_SLOT_SQL} = %s")
        params.append(utc_slot)
    if prediction_id is not None:
        clauses.append("id = %s")
        params.append(prediction_id)
    if min_ratio is not None:
        clauses.append("score_ratio >= %s")
        params.append(min_ratio)
    if score_ranges:
        bands = []
        for low, high in score_ranges:
            bands.append("(score_ratio >= %s AND score_ratio < %s)" if high is not None else "score_ratio >= %s")
            params.append(low)
            if high is not None:
                params.append(high)
        clauses.append("(" + " OR ".join(bands) + ")")
    for column, value in (("dataset", dataset), ("risk_level", risk_level), ("status", status),
                          ("source", source), ("batch_id", batch_id)):
        if value is not None:
            clauses.append(f"{column} = %s")
            params.append(value)
    if flagged is not None:
        clauses.append("flagged = %s")
        params.append(int(flagged))
    if q:
        clauses.append("(entity_id LIKE %s ESCAPE '\\' OR note LIKE %s ESCAPE '\\')")
        params += [_like_pattern(q)] * 2
    if created_from is not None:
        clauses.append("created_at >= %s")
        params.append(created_from)
    if created_to is not None:
        clauses.append("created_at <= %s")
        params.append(created_to)
    if (category_field is None) != (category_value is None):
        raise ValueError("category_field and category_value must be given together")
    if category_field is not None:
        clauses.append("inputs_json ->> %s::text = %s")
        params += [category_field, category_value]
    return (f" WHERE {' AND '.join(clauses)}" if clauses else ""), params


UTC_SLOT_SQL = "((EXTRACT(ISODOW FROM created_at::timestamp)::int - 1) * 24 + EXTRACT(HOUR FROM created_at::timestamp)::int)"


def review_patterns(**filters):
    where, params = _filters_sql(**filters)
    with connection() as conn:
        flows = conn.execute(f"SELECT risk_level, status, COUNT(*) AS count FROM predictions{where} "
                             "GROUP BY risk_level, status ORDER BY risk_level, status", params).fetchall()
        cells = conn.execute(f"SELECT {UTC_SLOT_SQL} AS slot, SUM(flagged) AS count FROM predictions{where} "
                             "GROUP BY slot ORDER BY slot", params).fetchall()
    return {"flows": flows, "cells": cells}


def export_page(before_id: int | None, limit: int, **filters: Any) -> list[dict[str, Any]]:
    """Return up to ``limit`` records, newest first, with ``id`` below ``before_id`` (None = from the newest).

    The export streams in pages of this size ("keyset paging": each page asks for ids below the last one it
    saw), so it never holds a database connection open while the response is being sent, and a result deleted
    meanwhile cannot shift the pages.
    """
    where, params = _filters_sql(**filters)
    if before_id is not None:
        where += (" AND" if where else " WHERE") + " id < %s"
        params.append(before_id)
    with connection() as conn:
        rows = conn.execute(f"SELECT * FROM predictions{where} ORDER BY id DESC LIMIT %s", params + [limit]).fetchall()
    return [_record(r) for r in rows]


def export_input_keys(**filters: Any) -> list[tuple[str, str]]:
    """The distinct ``(dataset, input name)`` pairs found in the inputs of the matching records.

    The export needs its column list before it writes the first row; the pairs let it build one column per input.
    """
    where, params = _filters_sql(**filters)
    sql = ("SELECT DISTINCT dataset, k AS name FROM predictions, jsonb_object_keys(predictions.inputs_json) AS k"
           f"{where}")
    with connection() as conn:
        return [(r["dataset"], r["name"]) for r in conn.execute(sql, params).fetchall()]


def overview_totals(**filters: Any) -> dict[str, Any]:
    """Counts for the overview KPIs: scored, flagged, unreviewed high-risk, and the three risk levels."""
    where, params = _filters_sql(**filters)
    sql = ("SELECT COUNT(*) AS scored, COALESCE(SUM(flagged), 0) AS flagged, "
           "COALESCE(SUM(CASE WHEN risk_level = 'high' AND status = 'new' THEN 1 ELSE 0 END), 0) AS unreviewed_high, "
           "COALESCE(SUM(CASE WHEN risk_level = 'low' THEN 1 ELSE 0 END), 0) AS low, "
           "COALESCE(SUM(CASE WHEN risk_level = 'medium' THEN 1 ELSE 0 END), 0) AS medium, "
           "COALESCE(SUM(CASE WHEN risk_level = 'high' THEN 1 ELSE 0 END), 0) AS high "
           f"FROM predictions{where}")
    with connection() as conn:
        return dict(conn.execute(sql, params).fetchone())


def median_latency(**filters: Any) -> float:
    """The median ``latency_ms`` of the matching records (0.0 when there are none).

    Done in SQL with an offset so the latencies of a large table never leave the database: the middle one for an
    odd count, the mean of the two middle ones for an even count.
    """
    where, params = _filters_sql(**filters)
    with connection() as conn:
        count = conn.execute(f"SELECT COUNT(*) AS n FROM predictions{where}", params).fetchone()["n"]
        if count == 0:
            return 0.0
        rows = conn.execute(f"SELECT latency_ms FROM predictions{where} ORDER BY latency_ms LIMIT %s OFFSET %s",
                            params + [2 - count % 2, (count - 1) // 2]).fetchall()
    return sum(r["latency_ms"] for r in rows) / len(rows)


def minute_buckets(limit: int, **filters: Any) -> list[dict[str, Any]]:
    """Scored and flagged counts per minute for the latest ``limit`` minutes that have data, oldest first.

    ``created_at`` is stored to the second, so its first 16 characters (``YYYY-MM-DDTHH:MM``) name the minute.
    Minutes without any prediction are not returned.
    """
    where, params = _filters_sql(**filters)
    sql = ("SELECT * FROM (SELECT substr(created_at, 1, 16) AS minute, COUNT(*) AS scored, "
           f"SUM(flagged) AS flagged FROM predictions{where} GROUP BY minute ORDER BY minute DESC LIMIT %s) "
           "AS latest ORDER BY minute")
    with connection() as conn:
        return [dict(r) for r in conn.execute(sql, params + [limit]).fetchall()]


def input_value_counts(field: str, limit: int, **filters: Any) -> list[dict[str, Any]]:
    """Scored and flagged counts per value of one saved input (for example ``ProductCategory``).

    Results with no value for that input are skipped. The ``limit`` most common values are returned, most common
    first. ``field`` must be a schema field name; it is a bound parameter (the JSON key), never SQL text.
    The value keeps its JSON type (a number stays a number). A JSON ``null`` counts as no value.
    """
    where, params = _filters_sql(**filters)
    extra = f"{' AND' if where else ' WHERE'} NULLIF(inputs_json -> %s::text, 'null'::jsonb) IS NOT NULL"
    sql = ("SELECT inputs_json -> %s::text AS value, COUNT(*) AS scored, SUM(flagged) AS flagged "
           f"FROM predictions{where}{extra} GROUP BY value ORDER BY scored DESC, value LIMIT %s")
    with connection() as conn:
        rows = conn.execute(sql, [field] + params + [field, limit]).fetchall()
    return [dict(r) for r in rows]


def latest_points(limit: int, category_field: str | None = None, **filters: Any) -> list[dict[str, Any]]:
    """The latest ``limit`` results that have an amount: ``id``, ``amount``, ``score_ratio``, ``risk_level``, ``category``.

    Oldest first, so a chart draws them in time order. Results without an amount (for example BAF) are skipped
    because the scatter plots amount on one axis. ``category`` is the saved value of the input ``category_field``
    as text, or None when no field is given or the result has no value for it, so the page can filter the
    scatter without asking for each result again. ``category_field`` must be a schema field name (checked by
    the caller); it is a bound parameter (the JSON key), not SQL text.
    """
    where, params = _filters_sql(**filters)
    where += (" AND" if where else " WHERE") + " amount IS NOT NULL"
    if category_field is None:
        select, select_params = "NULL", []
    else:
        select, select_params = "NULLIF(inputs_json -> %s::text, 'null'::jsonb)", [category_field]
    sql = (f"SELECT id, amount, score_ratio, risk_level, {select} AS category FROM predictions{where} "
           "ORDER BY id DESC LIMIT %s")
    with connection() as conn:
        rows = conn.execute(sql, select_params + params + [limit]).fetchall()
    points = [dict(r) for r in reversed(rows)]
    for point in points:
        if point["category"] is not None:
            point["category"] = str(point["category"])      # same text form as by_category.items[].value
    return points


def score_ratio_histogram(edges: list[float], **filters: Any) -> list[int]:
    """Count results per ``score_ratio`` bin: bin ``i`` is ``edges[i] <= ratio < edges[i + 1]``.

    The last bin has no upper limit (everything at or above the last edge). One query counts all bins; each column
    gets its own name, because rows are dicts and unnamed columns would all be called "count".
    """
    where, params = _filters_sql(**filters)
    parts: list[str] = []
    bin_params: list[float] = []
    for i, low in enumerate(edges):
        if i + 1 < len(edges):
            parts.append(f"COUNT(*) FILTER (WHERE score_ratio >= %s AND score_ratio < %s) AS bin{i}")
            bin_params += [low, edges[i + 1]]
        else:
            parts.append(f"COUNT(*) FILTER (WHERE score_ratio >= %s) AS bin{i}")
            bin_params.append(low)
    with connection() as conn:
        row = conn.execute(f"SELECT {', '.join(parts)} FROM predictions{where}", bin_params + params).fetchone()
    return [int(v) for v in row.values()]


def batch_id_exists(batch_id: str) -> bool:
    """True when at least one saved result carries this batch id."""
    with connection() as conn:
        return conn.execute("SELECT 1 FROM predictions WHERE batch_id = %s LIMIT 1", (batch_id,)).fetchone() is not None


def delete_batch(batch_id: str) -> int:
    """Delete every result of one batch (used to undo a batch that failed half way). Returns how many."""
    with connection() as conn:
        return conn.execute("DELETE FROM predictions WHERE batch_id = %s", (batch_id,)).rowcount


# ============================================================================= bulk functions added by the performance package
# A CSV batch saves up to 2,000 results and needs the history of many entities. These functions do that in one
# connection and one transaction each; the single-row functions above are unchanged.
ENTITY_CHUNK = 500   # entity ids per query, so one query never carries thousands of parameters


def insert_predictions(records: list[dict[str, Any]]) -> list[int]:
    """Save many predictions in ONE transaction and return their ids in the order given.

    All or nothing: if any row fails, the transaction is rolled back and no row is saved. One transaction also
    means one disk sync instead of one per row, and ``executemany`` sends the rows in one pipeline instead of
    one round trip each.
    """
    if not records:
        return []
    ids: list[int] = []
    with connection() as conn, conn.cursor() as cursor:
        cursor.executemany(_INSERT_SQL, [_insert_values(r) for r in records], returning=True)
        while True:
            ids.append(int(cursor.fetchone()["id"]))
            if not cursor.nextset():
                break
    return ids


def batch_records(batch_id: str) -> list[dict[str, Any]]:
    """Return every record of one batch in the order it was saved (oldest id first)."""
    with connection() as conn:
        rows = conn.execute("SELECT * FROM predictions WHERE batch_id = %s ORDER BY id", (batch_id,)).fetchall()
    return [_record(row) for row in rows]


def entity_stats_many(dataset: str, entity_ids: list[str], window_start: str) -> dict[str, dict[str, Any]]:
    """``entity_stats`` for many entities at once: ``{entity_id: stats}`` with the same keys as ``entity_stats``.

    An entity with no saved payment gets the same answer ``entity_stats`` gives (``count`` 0, totals 0,
    ``last_at`` None), so callers need no special case.
    """
    empty = {"count": 0, "total": 0, "last_at": None, "window_count": 0, "window_total": 0}
    found: dict[str, dict[str, Any]] = {}
    ids = sorted(set(entity_ids))
    with connection() as conn:
        for start in range(0, len(ids), ENTITY_CHUNK):
            chunk = ids[start:start + ENTITY_CHUNK]
            # Only the number of placeholders is built into the text; the values travel as parameters.
            sql = ("SELECT entity_id, COUNT(amount) AS count, COALESCE(SUM(ABS(amount)), 0) AS total, "
                   "MAX(created_at) AS last_at, COUNT(CASE WHEN created_at >= %s THEN amount END) AS window_count, "
                   "COALESCE(SUM(CASE WHEN created_at >= %s THEN ABS(amount) END), 0) AS window_total "
                   "FROM predictions WHERE dataset = %s AND amount IS NOT NULL "
                   f"AND entity_id IN ({', '.join('%s' for _ in chunk)}) GROUP BY entity_id")
            for row in conn.execute(sql, (window_start, window_start, dataset, *chunk)):
                stats = dict(row)
                found[stats.pop("entity_id")] = stats
    return {entity: found.get(entity, dict(empty)) for entity in ids}


# ----------------------------------------------------------------------------- accounts and sessions
_USER_COLUMNS = ("id", "username", "display_name", "role", "active", "created_at")   # never the password hash
_USER_SELECT = ", ".join(_USER_COLUMNS)


def _user(row: dict[str, Any] | None) -> dict[str, Any] | None:
    """A users row as a plain dict with ``active`` a real boolean (None stays None)."""
    if row is None:
        return None
    user = dict(row)
    user["active"] = bool(user["active"])
    return user


def insert_user(username: str, display_name: str, role: str, password_hash: str) -> dict[str, Any]:
    """Create an account and return it. Raises ``IntegrityError`` when the username is taken (ignoring case)."""
    with connection() as conn:
        return _user(conn.execute(
            "INSERT INTO users (username, display_name, role, password_hash, created_at) VALUES (%s, %s, %s, %s, %s) "
            f"RETURNING {_USER_SELECT}", (username, display_name, role, password_hash, utc_now_text())).fetchone())


def get_user(user_id: int) -> dict[str, Any] | None:
    """One account by id (without its password hash), or None."""
    with connection() as conn:
        return _user(conn.execute(f"SELECT {_USER_SELECT} FROM users WHERE id = %s", (user_id,)).fetchone())


def get_login(username: str) -> dict[str, Any] | None:
    """One account by username (not case-sensitive) WITH its password hash, only for checking a password."""
    with connection() as conn:
        return _user(conn.execute(f"SELECT {_USER_SELECT}, password_hash FROM users WHERE lower(username) = lower(%s)",
                                  (username,)).fetchone())


def list_users() -> list[dict[str, Any]]:
    """Every account, oldest first, without password hashes."""
    with connection() as conn:
        return [_user(r) for r in conn.execute(f"SELECT {_USER_SELECT} FROM users ORDER BY id").fetchall()]


def update_user(user_id: int, changes: dict[str, Any]) -> bool:
    """Change some of ``display_name``, ``role``, ``active``, ``password_hash``. False when the id does not exist."""
    allowed = {"display_name", "role", "active", "password_hash"}
    if not changes or set(changes) - allowed:
        raise ValueError(f"can only change {sorted(allowed)}")
    values = [bool(v) if k == "active" else v for k, v in changes.items()]
    assignments = ", ".join(f"{k} = %s" for k in changes)   # keys checked against the whitelist above
    with connection() as conn:
        return conn.execute(f"UPDATE users SET {assignments} WHERE id = %s", (*values, user_id)).rowcount > 0


def insert_session(token_hash: str, user_id: int, expires_at: str) -> None:
    """Record a new login."""
    with connection() as conn:
        conn.execute("INSERT INTO sessions (token_hash, user_id, created_at, expires_at) VALUES (%s, %s, %s, %s)",
                     (token_hash, user_id, utc_now_text(), expires_at))


def session_user(token_hash: str, now: str, started_after: str) -> dict[str, Any] | None:
    """The active account behind a valid session, or None. Expired sessions are removed on the way.

    A session is valid while it has been used recently (``expires_at`` after ``now``, the idle limit) and was
    created after ``started_after`` (the absolute limit, so even a constantly used session ends).
    """
    columns = ", ".join(f"u.{c}" for c in _USER_COLUMNS)
    with connection() as conn:
        conn.execute("DELETE FROM sessions WHERE expires_at <= %s OR created_at <= %s", (now, started_after))
        row = conn.execute(f"SELECT {columns} FROM sessions s JOIN users u ON u.id = s.user_id "
                           "WHERE s.token_hash = %s AND u.active", (token_hash,)).fetchone()
    return _user(row)


def extend_session(token_hash: str, expires_at: str) -> None:
    """Move a session's expiry later (sliding expiry: a login ends after a stretch of inactivity)."""
    with connection() as conn:
        conn.execute("UPDATE sessions SET expires_at = %s WHERE token_hash = %s", (expires_at, token_hash))


def delete_session(token_hash: str) -> None:
    """End one login (logout)."""
    with connection() as conn:
        conn.execute("DELETE FROM sessions WHERE token_hash = %s", (token_hash,))


def delete_user_sessions(user_id: int, keep_token_hash: str | None = None) -> None:
    """End every login of one account, except ``keep_token_hash`` (the caller's own) when given."""
    with connection() as conn:
        conn.execute("DELETE FROM sessions WHERE user_id = %s AND token_hash IS DISTINCT FROM %s",
                     (user_id, keep_token_hash))


# ----------------------------------------------------------------------------- failed sign-ins
def add_login_failures(keys: list[tuple[str, str]], at: str) -> None:
    """Record one failed sign-in under each ``(kind, key)``: for example the username and the network address."""
    with connection() as conn, conn.cursor() as cursor:
        cursor.executemany("INSERT INTO login_attempts (kind, key, attempted_at) VALUES (%s, %s, %s)",
                           [(kind, key, at) for kind, key in keys])


def login_failures(kind: str, key: str, since: str) -> list[str]:
    """Times of the failed sign-ins recorded under ``(kind, key)`` at or after ``since``, oldest first."""
    with connection() as conn:
        rows = conn.execute("SELECT attempted_at FROM login_attempts WHERE kind = %s AND key = %s "
                            "AND attempted_at >= %s ORDER BY attempted_at", (kind, key, since)).fetchall()
    return [r["attempted_at"] for r in rows]


def clear_login_failures(kind: str, key: str) -> None:
    """Forget the failures under ``(kind, key)`` (after a successful sign-in)."""
    with connection() as conn:
        conn.execute("DELETE FROM login_attempts WHERE kind = %s AND key = %s", (kind, key))


def prune_login_failures(before: str) -> None:
    """Delete failures older than ``before``; they no longer count towards any limit."""
    with connection() as conn:
        conn.execute("DELETE FROM login_attempts WHERE attempted_at < %s", (before,))


# ----------------------------------------------------------------------------- security log
def insert_audit_event(event: str, actor: str | None, target: str | None, address: str | None,
                       details: str = "") -> None:
    """Append one entry to the security log. Entries are never updated or deleted by the application."""
    with connection() as conn:
        conn.execute("INSERT INTO audit_events (at, event, actor, target, address, details) "
                     "VALUES (%s, %s, %s, %s, %s, %s)", (utc_now_text(), event, actor, target, address, details))


def list_audit_events(limit: int) -> list[dict[str, Any]]:
    """The latest ``limit`` security log entries, newest first."""
    with connection() as conn:
        return conn.execute("SELECT id, at, event, actor, target, address, details FROM audit_events "
                            "ORDER BY id DESC LIMIT %s", (limit,)).fetchall()
