"""Turn what an analyst types into the exact model tables, and model rows back into inputs.

The analyst never types model columns such as ``log_value`` or ``acct_amt_to_prev_mean``. Each dataset has an
*input schema* (``data/schema/<dataset>.json``): a short list of fields. This module

* validates the fields (hard limits are errors, training-range misses are warnings),
* starts from a base row (a stored sample payment, or the dataset's typical row),
* recomputes only the model columns that the sent fields control, using the same transforms as Assignment 2's
  ``preprocess_data/data_loaders.py``,
* resolves the history columns (earlier payments of the same account, card or customer), and
* returns one-row frames with exactly the columns, order and dtypes each model table has.

Why "recompute only what changed": a stored sample was produced by Assignment 2's full pipeline (for example the
ratio ``value / previous mean`` was computed in 64-bit before it was stored as 32-bit). Re-deriving every column
from the printed inputs would move the score by a rounding error. Leaving untouched columns alone makes "a sample
scored with no changed fields" give the Assignment 2 score exactly.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np
import pandas as pd

from app.services import data_pack

# ----------------------------------------------------------------------------- constants
# Datasets whose payments have a history (earlier payments of the same entity). The prefix names the columns
# (``acct_prev_mean_amt``) and the window is part of two column names (``acct_count_1D``). The windows are the
# ones used in Assignment 2: one day for Xente and Sparkov, seven days for BankSim (its time step is a day).
HISTORY: dict[str, tuple[str, str]] = {
    "xente": ("acct", "1D"),
    "sparkov": ("card", "1D"),
    "banksim": ("cust", "7D"),
}

# Datasets whose amounts are always positive: an amount of 0 or less is an input error. Xente amounts are signed
# (negative = money into the account) so it only refuses 0.
POSITIVE_AMOUNT = {"ulb", "sparkov", "banksim"}
# ULB and BankSim contain real or simulated payments of exactly 0 (their training minimum is 0), and the sample list
# offers some of them, so an amount of 0 must score there; only a negative amount is an error. Sparkov's minimum is 1.
ZERO_AMOUNT_OK = {"ulb", "banksim"}

# Fields that can never be negative (a negative value would make log1p undefined or the history meaningless).
NON_NEGATIVE_FIELDS = {"value", "city_pop", "dist_km"}

# Largest absolute number accepted. Model columns are 32-bit floats; far larger numbers would overflow to
# infinity there, which no model can read.
ABSOLUTE_LIMIT = 1e12

# Order of preference when several sources supplied the history (reported in ``history_source``).
_SOURCE_RANK = {"none": 0, "sample": 1, "server": 2, "provided": 3}

# Fields copied straight into model columns: dataset -> field -> {table: column}. Fields that are derived
# (amount, value, city_pop and the history fields) are handled in code below.
_CATEGORIES_BOTH = {c: {"benchmark": c, "optimized": c}
                    for c in ("ProviderId", "ProductId", "ProductCategory", "ChannelId", "PricingStrategy")}
_DIRECT: dict[str, dict[str, dict[str, str]]] = {
    "xente": {"hour": {"benchmark": "hour"}, "weekday": {"benchmark": "weekday"}, **_CATEGORIES_BOTH},
    "sparkov": {c: {"benchmark": c} for c in
                ("hour", "weekday", "category", "gender", "state", "age", "dist_km")},
    "banksim": {c: {"benchmark": c} for c in ("weekday", "age", "gender", "merchant", "category")},
    "ulb": {c: {"benchmark": c} for c in ["hour"] + [f"V{i}" for i in range(1, 29)]},
    "ieee_cis": {},
    # baf has no derived columns: every field is a model column of the same name (filled in by _direct_map).
    "baf": {},
}


class InputError(ValueError):
    """Invalid input fields. ``errors`` is a list of ``{"field": str, "message": str}`` (HTTP 422)."""

    def __init__(self, errors: list[dict]):
        self.errors = errors
        count = len(errors)
        super().__init__(f"{count} field{'s' if count != 1 else ''} need{'' if count != 1 else 's'} attention: "
                         + "; ".join(f"{e['field']}: {e['message']}" for e in errors))


# ----------------------------------------------------------------------------- schema helpers
def _fields(key: str) -> dict[str, dict]:
    """The schema's field definitions of a dataset, by field name (raises KeyError for an unknown dataset)."""
    return {f["name"]: f for f in data_pack.schema(key)["fields"]}


def _direct_map(key: str) -> dict[str, dict[str, str]]:
    """Fields copied unchanged into model columns. For ``baf`` that is every field."""
    if key == "baf":
        return {name: {"benchmark": name} for name in _fields(key)}
    return _DIRECT[key]


def history_fields(key: str) -> list[str]:
    """Names of the four history input fields of a dataset (empty list when the dataset has no history)."""
    if key not in HISTORY:
        return []
    prefix, window = HISTORY[key]
    return [f"{prefix}_prev_mean_amt", f"{prefix}_secs_since_prev", f"{prefix}_count_{window}",
            f"{prefix}_amt_sum_{window}"]


def _history_columns(key: str) -> tuple[str, str, str, str, str]:
    """(prev_mean, secs_since_prev, count, amt_sum, ratio) column names of a dataset's history."""
    prefix, window = HISTORY[key]
    return (f"{prefix}_prev_mean_amt", f"{prefix}_secs_since_prev", f"{prefix}_count_{window}",
            f"{prefix}_amt_sum_{window}", f"{prefix}_amt_to_prev_mean")


# ----------------------------------------------------------------------------- value helpers
def _is_number(value: Any) -> bool:
    """True for real numbers (int, float and NumPy numbers), but not for booleans or text."""
    return isinstance(value, (int, float, np.integer, np.floating)) and not isinstance(value, (bool, np.bool_))


def _is_missing(value: Any) -> bool:
    """True for None and NaN (how a missing model value looks in a record)."""
    return value is None or (isinstance(value, float) and math.isnan(value))


def _normalise(spec: dict, value: Any) -> Any:
    """Convert a validated field value into the Python type the model column needs."""
    kind = spec["type"]
    if kind == "number":
        return float(value)
    if kind == "integer":
        return int(round(float(value)))
    if kind == "boolean":
        return int(bool(value))
    return str(value)  # category


def _present(value: Any, dtype: str, kind: str) -> Any:
    """Convert a model-table value into a user-facing input value (None for a missing value)."""
    if _is_missing(value):
        return None
    if kind == "integer":
        return int(round(float(value)))
    if kind == "boolean":
        return bool(int(value))
    if kind == "category":
        return str(value)
    if dtype == "float32":
        # The shortest decimal that reads back as the same 32-bit number: tidy for people, exact for the model.
        return float(np.format_float_positional(np.float32(value), unique=True, trim="-"))
    return float(value)


# ----------------------------------------------------------------------------- validation
def _check_type(spec: dict, value: Any) -> str | None:
    """Return an error message when ``value`` has the wrong type for the field, otherwise None."""
    kind = spec["type"]
    if kind in ("number", "integer"):
        if not _is_number(value):
            return "Enter a number."
        if not math.isfinite(float(value)):
            return "Enter a finite number."
        if abs(float(value)) > ABSOLUTE_LIMIT:
            return "This number is too large."
        if kind == "integer" and float(value) != int(float(value)):
            return "Enter a whole number."
        return None
    if kind == "boolean":
        return None if isinstance(value, (bool, np.bool_)) else "Choose yes or no."
    # category: text, or a whole number that is read as its text (PricingStrategy 2 is "2")
    if isinstance(value, str) or (_is_number(value) and float(value) == int(float(value))):
        options = spec.get("options")
        if options and str(value if isinstance(value, str) else int(value)) not in options:
            return "Choose one of the listed options."
        return None
    return "Choose one of the listed options."


def _check_limits(key: str, spec: dict, value: float) -> str | None:
    """Hard limits that apply to a field whose type is already valid; returns an error message or None."""
    name = spec["name"]
    if name == "hour" and not 0 <= value <= 24:
        return "Hour must be between 0 and 24."
    if name == "weekday" and not 0 <= value <= 6:
        return "Weekday must be between 0 (Monday) and 6 (Sunday)."
    if name == "amount":
        if key in ZERO_AMOUNT_OK and value < 0:
            return "Enter an amount of 0 or more."
        if key in POSITIVE_AMOUNT and key not in ZERO_AMOUNT_OK and value <= 0:
            return "Enter an amount above 0."
        if key == "xente" and value == 0:
            return "Enter an amount other than 0 (a negative amount is money into the account)."
    if (name in NON_NEGATIVE_FIELDS or name in history_fields(key)) and value < 0:
        return "This value cannot be negative."
    return None


def validate_fields(key: str, fields: dict, require_all: bool) -> list[dict]:
    """Check the input fields of one payment against the dataset's schema.

    ``require_all`` is True when no base sample is used: every field marked ``required`` must then be sent.
    Returns a list of ``{"field", "message"}`` errors, empty when the input is valid. A value of None counts as
    "not sent". Raises ``KeyError`` for an unknown dataset.
    """
    schema_fields = _fields(key)
    errors: list[dict] = []
    if not isinstance(fields, dict):
        return [{"field": "fields", "message": "Fields must be an object of name and value pairs."}]

    if key == "ieee_cis" and require_all:
        # IEEE-CIS rows have hundreds of anonymised columns, so it can only be scored from a stored sample.
        errors.append({"field": "base_sample_id",
                       "message": "IEEE-CIS payments can only be scored from a sample: choose a sample."})

    for name in fields:
        if name not in schema_fields:
            errors.append({"field": str(name), "message": "Unknown field."})

    for name, spec in schema_fields.items():
        value = fields.get(name)
        if value is None:
            if require_all and spec.get("required"):
                errors.append({"field": name, "message": "This field is required."})
            continue
        message = _check_type(spec, value)
        if message is None and spec["type"] in ("number", "integer"):
            message = _check_limits(key, spec, float(value))
        if message is not None:
            errors.append({"field": name, "message": message})
    return errors


def field_warnings(key: str, fields: dict) -> list[dict]:
    """Warn about valid values that fall outside the training range (the model may be unreliable there).

    Numbers below ``min`` or above ``max`` and categories never seen in training give a warning, not an error.
    Fields that are unknown or invalid are skipped here: ``validate_fields`` reports them.
    """
    warnings: list[dict] = []
    for name, spec in _fields(key).items():
        value = fields.get(name)
        if value is None or _check_type(spec, value) is not None:
            continue
        if spec["type"] in ("number", "integer"):
            low, high = spec.get("min"), spec.get("max")
            if high is not None and float(value) > high:
                warnings.append({"field": name, "message": f"Larger than any training value (largest {high:g})."})
            elif low is not None and float(value) < low:
                warnings.append({"field": name, "message": f"Smaller than any training value (smallest {low:g})."})
        elif spec["type"] == "category" and spec.get("train_options"):
            if str(value) not in spec["train_options"]:
                warnings.append({"field": name, "message": "Not seen in the training data; the model treats it "
                                                           "as unfamiliar."})
    return warnings


def parse_text_fields(key: str, raw: dict[str, str]) -> tuple[dict, list[dict]]:
    """Convert text values (a CSV row) into typed field values, following the schema's field types.

    Empty cells are left out (not sent). Returns ``(fields, errors)`` where ``errors`` lists the cells that could
    not be read as their field's type. Unknown column names are kept as text so ``validate_fields`` reports them.
    """
    schema_fields = _fields(key)
    fields: dict[str, Any] = {}
    errors: list[dict] = []
    for name, text in raw.items():
        text = "" if text is None else str(text).strip()
        if text == "":
            continue
        spec = schema_fields.get(name)
        kind = spec["type"] if spec else "category"
        try:
            if kind == "number":
                fields[name] = float(text)
            elif kind == "integer":
                number = float(text)
                fields[name] = int(number) if number == int(number) else number
            elif kind == "boolean":
                lowered = text.lower()
                if lowered not in ("true", "false", "1", "0", "yes", "no"):
                    raise ValueError(text)
                fields[name] = lowered in ("true", "1", "yes")
            else:
                fields[name] = text
        except (ValueError, OverflowError):
            errors.append({"field": name, "message": "Enter a number." if kind in ("number", "integer")
                           else "Choose yes or no."})
    return fields, errors


# ----------------------------------------------------------------------------- records <-> frames
def _record(table: Any) -> dict:
    """One model row as a plain dictionary, from a one-row DataFrame, a Series or a dictionary."""
    if isinstance(table, pd.DataFrame):
        if len(table) != 1:
            raise ValueError(f"expected a one-row table, got {len(table)} rows")
        return table.iloc[0].to_dict()
    if isinstance(table, pd.Series):
        return table.to_dict()
    return dict(table)


def _base_tables(base: dict) -> dict:
    """The table dictionary of a base: accepts a sample/replay payment (``{"tables": ...}``) or the tables."""
    return base["tables"] if "tables" in base else base


def _starting_records(key: str, base: dict | None) -> dict[str, dict]:
    """Copy the base sample's model rows, or the dataset's typical rows when there is no base."""
    schema = data_pack.schema(key)
    source = _base_tables(base) if base is not None else schema["typical"]
    records = {}
    for table, info in schema["tables"].items():
        if table not in source:
            raise KeyError(f"base for dataset '{key}' has no '{table}' table")
        record = _record(source[table])
        missing = [c for c in info["columns"] if c not in record]
        if missing:
            raise KeyError(f"'{table}' table of dataset '{key}' lacks columns {missing[:5]}")
        records[table] = {c: record[c] for c in info["columns"]}
    return records


def _to_frames(key: str, records: list[dict[str, dict]]) -> dict[str, pd.DataFrame]:
    """Build one frame per table from a list of records, with the table's exact column order and dtypes."""
    tables = data_pack.schema(key)["tables"]
    frames = {}
    for table, info in tables.items():
        columns = info["columns"]
        frame = pd.DataFrame([r[table] for r in records], columns=columns)
        # Missing values arrive as None; astype turns them into NaN for the float columns.
        frames[table] = frame.astype({c: info["dtypes"][c] for c in columns})
    return frames


def inputs_from_tables(key: str, tables: dict) -> dict:
    """Turn one payment's model rows back into the user-facing input fields of the dataset.

    ``tables`` maps table name to a one-row DataFrame or a dictionary (as returned by ``data_pack.sample``).
    The result has one entry per schema field, in schema order; missing values are None. Inverse of the
    derivations in ``build_tables``: for example ``amount = expm1(log_amt)``, rounded to cents, which recovers
    the original amount because it had at most two decimals.
    """
    info = data_pack.schema(key)
    rows = {name: _record(t) for name, t in tables.items()}
    bench = rows.get("benchmark")
    if bench is None:
        raise KeyError("tables must contain 'benchmark'")
    derived: dict[str, Any] = {}

    if key == "xente":
        opt = rows.get("optimized")
        if opt is not None:  # the optimized table stores Amount and Value exactly
            derived["amount"], derived["value"] = float(opt["Amount"]), float(opt["Value"])
        else:  # otherwise rebuild them from log_value and the credit flag
            value = float(round(math.expm1(float(bench["log_value"]))))
            derived["value"] = value
            derived["amount"] = -value if float(bench["is_credit"]) >= 0.5 else value
    elif key in ("ulb", "banksim", "sparkov"):
        log_col = {"ulb": "log_amount", "banksim": "log_amount", "sparkov": "log_amt"}[key]
        derived["amount"] = round(math.expm1(float(bench[log_col])), 2)
        if key == "sparkov":
            derived["city_pop"] = round(math.expm1(float(bench["log_city_pop"])))
    if key in HISTORY:
        for column, name in zip(_history_columns(key)[:4], history_fields(key)):
            derived[name] = bench[column]

    direct = _direct_map(key)
    inputs: dict[str, Any] = {}
    for spec in info["fields"]:
        name = spec["name"]
        if name in derived:
            raw, dtype = derived[name], "float64"
            if name in history_fields(key):
                dtype = "float32"
        else:
            table, column = next(iter(direct[name].items()))
            raw, dtype = rows.get(table, bench)[column], info["tables"][table]["dtypes"][column]
        inputs[name] = _present(raw, dtype, spec["type"])
    return inputs


# ----------------------------------------------------------------------------- building
def _log1p32(value: float) -> float:
    """``log1p`` rounded to 32 bits, as Assignment 2 stored its log columns."""
    return float(np.float32(math.log1p(value)))


def _apply_amounts(key: str, fields: dict, records: dict[str, dict], before: dict) -> tuple[float | None, bool]:
    """Recompute the amount-controlled columns. Returns (amount used for history ratios, amount changed?).

    ``before`` holds the base row's inputs, to tell whether the amount really changed. With no amount field
    sent, the base row's columns stay as they are and the amount counts as unchanged.
    """
    bench = records["benchmark"]
    if key == "xente":
        sent_amount, sent_value = "amount" in fields, "value" in fields
        if not (sent_amount or sent_value):
            return before["value"], False
        amount = float(fields["amount"]) if sent_amount else before["amount"]
        # Value is the size of the payment: it defaults to |amount| unless the analyst types it.
        value = float(fields["value"]) if sent_value else (abs(amount) if sent_amount else before["value"])
        value = float(round(value))  # the Value column is a whole number of UGX
        bench["log_value"] = _log1p32(value)
        records["optimized"]["Value"] = int(value)
        if sent_amount:
            bench["is_credit"] = 1.0 if amount < 0 else 0.0
            records["optimized"]["Amount"] = amount
        changed = not math.isclose(value, before["value"], rel_tol=1e-9, abs_tol=1e-9)
        return value, changed

    if key in ("ulb", "sparkov", "banksim"):
        log_col = "log_amt" if key == "sparkov" else "log_amount"
        if key == "sparkov" and "city_pop" in fields:
            bench["log_city_pop"] = _log1p32(float(fields["city_pop"]))
        if "amount" not in fields:
            return before["amount"], False
        amount = float(fields["amount"])
        bench[log_col] = _log1p32(amount)
        changed = not math.isclose(amount, before["amount"], rel_tol=1e-9, abs_tol=1e-9)
        return amount, changed
    return None, False


def _resolve_history(key: str, fields: dict, base_inputs: dict | None, history: dict | None,
                     amount_changed: bool) -> dict[str, tuple[Any, str]]:
    """Pick a value and a source for each of the four history fields (in this order).

    1. ``provided``: the field was sent in the request;
    2. ``server``: the caller passed ``history`` (the app's own earlier payments for this entity);
    3. ``sample``: a base sample is used and the amount was not changed, so its stored values still fit;
    4. ``none``: no earlier payments, as for a first payment in training (mean and seconds missing, count and
       sum zero).
    """
    names = history_fields(key)
    none_value = {names[0]: None, names[1]: None, names[2]: 0.0, names[3]: 0.0}
    resolved = {}
    for name in names:
        if fields.get(name) is not None:
            resolved[name] = (float(fields[name]), "provided")
        elif history is not None:
            value = history.get(name)
            resolved[name] = (none_value[name] if value is None else float(value), "server")
        elif base_inputs is not None and not amount_changed:
            resolved[name] = (base_inputs[name], "sample")
        else:
            resolved[name] = (none_value[name], "none")
    return resolved


def _amount_unchanged_flag(key: str, fields: dict, base_inputs: dict | None) -> bool:
    """True when the amount fields sent equal the base row's (so the base row's history still applies)."""
    if base_inputs is None:
        return False
    if key == "xente":
        sent = {n: fields[n] for n in ("amount", "value") if fields.get(n) is not None}
        return all(math.isclose(float(v), base_inputs[n], rel_tol=1e-9, abs_tol=1e-9) for n, v in sent.items())
    if fields.get("amount") is None:
        return True
    return math.isclose(float(fields["amount"]), base_inputs["amount"], rel_tol=1e-9, abs_tol=1e-9)


def history_source(key: str, fields: dict, base: dict | None = None, history: dict | None = None) -> str:
    """Report which source the history came from: ``provided``, ``server``, ``sample`` or ``none``.

    When the four history values came from different sources, the highest-priority one is reported
    (provided, then server, then sample, then none). Datasets without history always report ``none``.
    """
    if key not in HISTORY:
        return "none"
    fields = {k: v for k, v in fields.items() if v is not None}
    base_inputs = inputs_from_tables(key, _base_tables(base)) if base is not None else None
    unchanged = _amount_unchanged_flag(key, fields, base_inputs)
    resolved = _resolve_history(key, fields, base_inputs, history, amount_changed=not unchanged)
    return max((source for _, source in resolved.values()), key=_SOURCE_RANK.__getitem__)


def _build_records(key: str, fields: dict, base: dict | None, history: dict | None) -> dict[str, dict]:
    """Validate the fields and return the model rows (as dictionaries) of one payment."""
    fields = {k: v for k, v in fields.items() if v is not None}
    errors = validate_fields(key, fields, require_all=base is None)
    if errors:
        raise InputError(errors)

    schema_fields = _fields(key)
    clean = {name: _normalise(schema_fields[name], value) for name, value in fields.items()}
    records = _starting_records(key, base)
    base_inputs = inputs_from_tables(key, records) if base is not None else None

    # Direct copies: a sent field replaces its model column(s).
    for name, value in clean.items():
        for table, column in _direct_map(key).get(name, {}).items():
            records[table][column] = value

    # Derived columns that depend on the amount.
    if key in ("xente", "ulb", "sparkov", "banksim"):
        before = base_inputs if base_inputs is not None else inputs_from_tables(key, records)
        amount, _ = _apply_amounts(key, clean, records, before)
        # A sample's stored history only fits while its amount is unchanged; with a typical row there is none.
        unchanged = _amount_unchanged_flag(key, clean, base_inputs)
    else:
        amount, unchanged = None, base is not None

    # History columns, including the ratio of the amount to the previous mean.
    if key in HISTORY:
        prev_col, secs_col, count_col, sum_col, ratio_col = _history_columns(key)
        resolved = _resolve_history(key, clean, base_inputs, history, amount_changed=not unchanged)
        names = history_fields(key)
        bench = records["benchmark"]
        for column, name in zip((prev_col, secs_col, count_col, sum_col), names):
            bench[column] = resolved[name][0]
        prev_mean, prev_source = resolved[names[0]]
        if prev_source == "sample":
            pass  # the sample's own ratio is still right: amount and previous mean are both unchanged
        elif prev_mean is not None and prev_mean > 0 and amount is not None:
            bench[ratio_col] = float(np.float32(amount / prev_mean))
        else:
            bench[ratio_col] = None  # no earlier payments: the ratio is missing, as in training
    return records


def build_tables(key: str, fields: dict, base: dict | None = None, history: dict | None = None) -> dict[str, pd.DataFrame]:
    """Build the one-row model tables of a payment from its input fields.

    ``fields`` are the schema fields the request sent. ``base`` is a stored sample or replay payment (the dict
    returned by ``data_pack.sample``) or None; with a base, only the columns controlled by the sent fields are
    recomputed, without one the dataset's typical row is the start and every ``required`` field must be sent.
    ``history`` holds the server's own history for the entity under the history field names (for example
    ``{"acct_prev_mean_amt": 900.0, "acct_secs_since_prev": 60, "acct_count_1D": 3, "acct_amt_sum_1D": 2700}``);
    pass None when the server has no earlier payments. Raises ``InputError`` for invalid fields.
    """
    return _to_frames(key, [_build_records(key, fields, base, history)])


def build_tables_many(key: str, rows: list[dict]) -> dict[str, pd.DataFrame]:
    """Batch version of ``build_tables``: one frame per table with one row per entry of ``rows``.

    Each entry is ``{"fields": {...}, "base": payment | None, "history": dict | None}`` (``base`` and ``history``
    are optional). If several rows are invalid, the ``InputError`` lists the errors of every bad row, each with a
    ``row`` key (1-based), so the caller can report all bad rows at once.
    """
    records, errors = [], []
    for number, row in enumerate(rows, start=1):
        try:
            records.append(_build_records(key, row.get("fields", {}), row.get("base"), row.get("history")))
        except InputError as error:
            errors += [{"field": e["field"], "message": e["message"], "row": number} for e in error.errors]
    if errors:
        raise InputError(errors)
    if not records:
        raise ValueError("build_tables_many needs at least one row")
    return _to_frames(key, records)
