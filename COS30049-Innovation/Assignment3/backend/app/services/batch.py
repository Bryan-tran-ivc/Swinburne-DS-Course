"""Batch scoring: read an uploaded CSV, validate every row, then score and save all rows as one batch.

The promise to the analyst is *all or nothing*: if even one row is invalid, no row is scored and nothing is
saved, and the error lists every problem (up to ``MAX_LISTED_ERRORS``) so the file can be fixed in one go.

Steps (the router only passes the raw bytes in and the result out):

1. check the dataset and model, the file size, the encoding and the header (HTTP 404 / 413 / 400 / 422);
2. check the row limit (413);
3. read every row, turn its text cells into typed fields (``feature_builder.parse_text_fields``) and validate
   them with the same functions a single payment uses, so a row is valid exactly when the single-payment form
   would accept it;
4. only then score all rows together with ``scoring.score_batch(source="batch", batch_id=...)``.

Why one call for the whole file: every model is called once for all rows (not once per row), which is what makes
a 1,000-row Xente file take seconds instead of minutes. The results are still those of entering the payments
one by one in file order: ``score_batch`` keeps a running history per ``entity_id``, so a row sees the earlier
rows of the same file, and it builds the Prediction with the same code as ``score_payment``.
"""

from __future__ import annotations

import csv
import io
import logging
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from app import db
from app.errors import ApiError
from app.services import data_pack, feature_builder, scoring

logger = logging.getLogger("fraudlens.batch")

MAX_BYTES = 2 * 1024 * 1024        # largest file accepted (2 MB)
MAX_ROWS = 2000                    # most data rows accepted (the header is not counted)
MAX_LISTED_ERRORS = 200            # row errors returned; the message still gives the full count
ENTITY_MAX_LENGTH = 100            # same limit as ``entity_id`` in the single-payment request
EXTRA_COLUMNS = ("entity_id", "base_sample_id")


@dataclass
class ParsedRow:
    """One validated data row, ready to score."""

    number: int                                     # 1 = first data row
    fields: dict[str, Any] = field(default_factory=dict)
    entity_id: str | None = None
    base_sample_id: int | None = None


# ----------------------------------------------------------------------------- reading the file
def check_model(dataset: str, model: str | None) -> None:
    """Reject an unknown or non-scoring model before the file is read (404 / 422), like the single endpoint."""
    if model is None:
        return
    models = {m["key"]: m for m in data_pack.dataset(dataset)["models"]}
    if model not in models:
        raise ApiError(404, "not_found", f"dataset '{dataset}' has no model '{model}'")
    if models[model]["family"] == "regression":
        raise feature_builder.InputError([{
            "field": "model", "message": "The expected-amount model predicts an amount, not a fraud score. "
                                         "Choose a classifier, clustering or anomaly model."}])


def read_csv(content: bytes, dataset: str) -> tuple[list[str], list[list[str]]]:
    """Decode and split the file into its header and data rows (lists of cell text).

    Blank lines are ignored. Raises ``ApiError``: 413 when the file or row count is over the limit, 400 when the
    file is empty, not UTF-8, not a readable CSV or has no usable header, 422 when it has unknown columns.
    """
    if len(content) > MAX_BYTES:
        raise ApiError(413, "file_too_large", "The file is larger than 2 MB. Split it into smaller files.")
    try:
        text = content.decode("utf-8-sig")        # "-sig" removes the byte-order mark Excel adds
    except UnicodeDecodeError:
        raise ApiError(400, "bad_request", "The file must be a UTF-8 CSV file. In Excel, choose "
                                           "'CSV UTF-8' when you save.") from None
    try:
        lines = [cells for cells in csv.reader(io.StringIO(text, newline="")) if any(c.strip() for c in cells)]
    except csv.Error:
        raise ApiError(400, "bad_request", "The file could not be read as CSV.") from None
    if not lines:
        raise ApiError(400, "bad_request", "The file is empty. It needs a header row and at least one data row.")

    header = [name.strip() for name in lines[0]]
    if any(name == "" for name in header):
        raise ApiError(400, "bad_request", "The header row has a column with no name.")
    if len(set(header)) != len(header):
        raise ApiError(400, "bad_request", "The header row repeats a column name.")
    allowed = [f["name"] for f in data_pack.schema(dataset)["fields"]] + list(EXTRA_COLUMNS)
    unknown = [name for name in header if name not in allowed]
    if unknown:
        raise ApiError(422, "validation_error", f"{len(unknown)} column{'s' if len(unknown) != 1 else ''} not "
                       f"recognised for {dataset}. Allowed columns: {', '.join(allowed)}.",
                       fields=[{"field": name, "message": "Unknown column."} for name in unknown])

    rows = lines[1:]
    if not rows:
        raise ApiError(400, "bad_request", "The file has a header but no data rows.")
    if len(rows) > MAX_ROWS:
        raise ApiError(413, "file_too_large", f"The file has {len(rows):,} data rows; the limit is {MAX_ROWS:,}. "
                                              "Split it into smaller files.")
    return header, rows


# ----------------------------------------------------------------------------- validating the rows
def _sample_ids(dataset: str) -> set[int]:
    """The ids of the dataset's stored samples (valid ``base_sample_id`` values)."""
    return {int(s["sample_id"]) for s in data_pack.samples(dataset)}


def _parse_base_id(text: str, valid_ids: set[int]) -> tuple[int | None, str | None]:
    """Read a ``base_sample_id`` cell: returns ``(id, None)`` or ``(None, message)``."""
    try:
        number = float(text)
    except ValueError:
        return None, "Enter a whole number."
    if number != number or number in (float("inf"), float("-inf")) or number != int(number):
        return None, "Enter a whole number."
    sample_id = int(number)
    if sample_id not in valid_ids:
        return None, f"There is no sample with this id (valid ids are {min(valid_ids)} to {max(valid_ids)})."
    return sample_id, None


def validate_rows(dataset: str, header: list[str], rows: list[list[str]]) -> list[ParsedRow]:
    """Validate every row; return them parsed, or raise a 422 ``ApiError`` listing the problems.

    Nothing is scored here. A row is valid when ``validate_fields`` accepts it (with the sample as base when a
    ``base_sample_id`` is given), so the rules are those of the single-payment form.
    """
    valid_ids = _sample_ids(dataset)
    parsed: list[ParsedRow] = []
    errors: list[dict] = []
    for number, cells in enumerate(rows, start=1):
        row_errors: list[dict] = []
        if len(cells) > len(header):
            row_errors.append({"field": "(row)", "message": f"This row has {len(cells)} values but the header has "
                                                            f"{len(header)} columns."})
        raw = {name: (cells[i].strip() if i < len(cells) else "") for i, name in enumerate(header)}
        entity_text = raw.pop("entity_id", "")
        base_text = raw.pop("base_sample_id", "")

        base_id = None
        if base_text:
            base_id, message = _parse_base_id(base_text, valid_ids)
            if message:
                row_errors.append({"field": "base_sample_id", "message": message})
        if len(entity_text) > ENTITY_MAX_LENGTH:
            row_errors.append({"field": "entity_id", "message": f"Use at most {ENTITY_MAX_LENGTH} characters."})

        fields, cell_errors = feature_builder.parse_text_fields(dataset, raw)
        row_errors += cell_errors
        if not cell_errors:
            # A base sample makes the required fields optional. A base id that was sent but is wrong has already
            # been reported, so it must not also cause "required" errors for every other field.
            row_errors += feature_builder.validate_fields(dataset, fields, require_all=not base_text)

        errors += [{"row": number, **e} for e in row_errors]
        parsed.append(ParsedRow(number, fields, entity_text or None, base_id))

    if not errors:
        errors = _build_check(dataset, parsed)
    if errors:
        raise _row_error(errors)
    return parsed


def _build_check(dataset: str, parsed: list[ParsedRow]) -> list[dict]:
    """Safety net: build every row's model tables once, in one call, and return any row errors it finds.

    ``validate_fields`` should already catch everything, but building is what scoring will do; checking here
    guarantees that scoring cannot fail on a row after earlier rows were saved.
    """
    samples: dict[int, dict] = {}
    entries = []
    for row in parsed:
        if row.base_sample_id is not None and row.base_sample_id not in samples:
            samples[row.base_sample_id] = data_pack.sample(dataset, row.base_sample_id)
        entries.append({"fields": row.fields, "base": samples.get(row.base_sample_id)})
    try:
        feature_builder.build_tables_many(dataset, entries)
    except feature_builder.InputError as error:
        return error.errors
    return []


def _row_error(errors: list[dict]) -> ApiError:
    """The 422 for invalid rows: the first ``MAX_LISTED_ERRORS`` problems, with the full count in the message."""
    errors = sorted(errors, key=lambda e: e["row"])        # stable: keeps the order of fields within a row
    bad_rows = len({e["row"] for e in errors})
    noun = "problem" if len(errors) == 1 else "problems"
    message = f"{len(errors)} {noun} in {bad_rows} row{'s' if bad_rows != 1 else ''}. Nothing was scored."
    if len(errors) > MAX_LISTED_ERRORS:
        message += f" The first {MAX_LISTED_ERRORS} are listed."
    return ApiError(422, "validation_error", message, rows=errors[:MAX_LISTED_ERRORS])


# ----------------------------------------------------------------------------- scoring
def new_batch_id() -> str:
    """A batch id like ``b-20261112-081530``; a ``-2``, ``-3`` ... suffix keeps two uploads in one second apart."""
    base = "b-" + datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    candidate, n = base, 1
    while db.batch_id_exists(candidate):
        n += 1
        candidate = f"{base}-{n}"
    return candidate


def run_batch(dataset: str, model: str | None, content: bytes) -> dict:
    """Validate and score an uploaded CSV; return ``{"batch_id", "summary", "items"}``.

    If scoring fails (for example a model file turns out to be broken) nothing is saved, and any row of this
    batch that did reach the database is deleted before the error is raised, so a failed upload never leaves
    half a batch behind.
    """
    data_pack.dataset(dataset)                      # unknown dataset -> 404 before anything else
    check_model(dataset, model)
    header, raw_rows = read_csv(content, dataset)
    rows = validate_rows(dataset, header, raw_rows)

    batch_id = new_batch_id()
    requests = [scoring.PaymentRequest(row.fields, row.base_sample_id, row.entity_id) for row in rows]
    try:
        items = scoring.score_batch(dataset, requests, model=model, source="batch", batch_id=batch_id)
    except BaseException:
        # Scoring finishes before the rows are saved and the save is one transaction, so normally nothing is
        # left; deleting the batch id is the safety net that keeps the all-or-nothing promise whatever fails.
        removed = db.delete_batch(batch_id)
        logger.warning("batch %s failed; %d saved rows removed", batch_id, removed)
        raise

    by_level = {"low": 0, "medium": 0, "high": 0}
    for item in items:
        by_level[item["risk_level"]] += 1
    logger.info("batch %s: dataset=%s rows=%d flagged=%d", batch_id, dataset, len(items),
                sum(1 for i in items if i["flagged"]))
    return {"batch_id": batch_id,
            "summary": {"rows": len(items), "flagged": sum(1 for i in items if i["flagged"]),
                        "by_risk_level": by_level},
            "items": items}
