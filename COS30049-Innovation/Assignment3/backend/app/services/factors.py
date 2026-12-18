"""The inputs that moved a payment's score most ("factors"), using Assignment 2's swap-to-typical method.

Method (``training_model/export_risk_results.py`` in Assignment 2): for every input whose value differs from the
typical value, make a copy of the payment in which only that input is set to its typical value and score the
copy. The *delta* of an input is the real score minus the copy's score: positive means the input raised the
score. The inputs with the largest absolute deltas are the factors. Each input is measured on its own, so
effects between inputs are not captured; the explanation text does not claim they are.

All copies are scored in **one** batched model call, which keeps a prediction fast. A CSV batch goes one step
further: ``top_factors_many`` builds the copies of *every* payment, scores them together (in chunks of at most
``CHUNK_COPIES`` copies, so memory stays small) and splits the scores back per payment. ``top_factors`` is the same
code applied to one payment, so single and batch results cannot drift apart.

* Datasets with a form: the inputs are the schema fields the analyst can see (amount, hour, ...). A copy is built
  with ``feature_builder.build_tables_many``, so derived columns (``log_value``, the amount ratio) stay
  consistent with the swapped input.
* ``ieee_cis`` has no input fields (payments come from stored samples). The inputs are then the model's own
  columns, as in Assignment 2, and anonymised columns are named "input V258".
"""

from __future__ import annotations

import logging
import math
from dataclasses import dataclass
from functools import lru_cache
from typing import Any

import numpy as np
import pandas as pd

from app.services import data_pack, feature_builder, model_registry

logger = logging.getLogger("fraudlens.factors")

TOP_FACTORS = 3          # how many factors a result shows
MIN_EFFECT = 1e-6        # moves smaller than this are noise (the swapped copy scores the same)

# Column mode (``ieee_cis``) scores one copy per candidate column. The table has 264 to 433 columns, most of
# them anonymised, so only the 40 columns that deviate most from the typical value are tried. This keeps a
# prediction well under a second; a column that looks ordinary cannot be the reason a payment stands out.
MAX_COLUMN_CANDIDATES = 40

# Most swapped copies scored in one model call. 2,000 payments x ~10 candidate fields would be 20,000 copies; one
# frame of 10,000 copies is about 10,000 x 450 columns x 8 bytes = 36 MB at the very most (IEEE-CIS, the widest
# table; the other datasets are far narrower), which is small next to the 2 GB budget, and big enough that the
# per-call cost of the model (thread start-up, one-hot encoding set-up) is spread over thousands of rows.
CHUNK_COPIES = 10_000

# Plain-English names for the named IEEE-CIS columns, copied from Assignment 2's ``FACTOR_NAMES`` (without the
# leading "the ") so the wording matches. Every other column is "input <column name>".
_COLUMN_NAMES = {
    "TransactionAmt": "payment amount",
    "TransactionAmt_uid_mean": "client's average amount",
    "TransactionAmt_uid_std": "how much the client's amounts varied",
    "cents": "cents part of the amount",
    "ProductCD": "product code",
    "P_emaildomain": "purchaser's email domain",
    "R_emaildomain": "recipient's email domain",
    "DeviceType": "device type",
    "DeviceInfo": "device details",
}


def _differs(value: Any, typical: Any) -> bool:
    """True when two input values are different (numbers are compared with a tiny relative tolerance)."""
    if isinstance(value, bool) or isinstance(typical, bool) or isinstance(value, str) or isinstance(typical, str):
        return value != typical
    return not math.isclose(float(value), float(typical), rel_tol=1e-9, abs_tol=1e-9)


def _rank(moves: np.ndarray, names: list[str], labels: dict[str, str], real_score: float) -> list[dict]:
    """Turn the scores of the swapped copies into the (at most three) strongest factors.

    ``moves`` holds the copies' scores in the order of ``names``. Factors are sorted by absolute delta, largest
    first, and moves below ``MIN_EFFECT`` are dropped.
    """
    deltas = real_score - moves
    order = [i for i in np.argsort(-np.abs(deltas), kind="stable") if abs(deltas[i]) > MIN_EFFECT]
    return [{"field": names[i], "label": labels[names[i]],
             "direction": "raised" if deltas[i] > 0 else "lowered", "delta": float(deltas[i])}
            for i in order[:TOP_FACTORS]]


# ----------------------------------------------------------------------------- one payment's request
@dataclass
class FactorRequest:
    """Everything the factor method needs to know about one scored payment.

    ``score`` is the payment's real score, ``fields`` its (non-null) request fields, ``base``/``history``/
    ``history_source`` how its tables were built and ``inputs`` the payment as user-facing values. ``tables`` are
    its one-row model tables; only the column mode (``ieee_cis``) reads them, so other callers may pass None.
    """

    score: float
    fields: dict
    base: dict | None
    history: dict | None
    history_source: str
    inputs: dict
    tables: dict[str, pd.DataFrame] | None = None


def _chunks(sizes: list[int]) -> list[list[int]]:
    """Group consecutive positions of ``sizes`` so that each group's total stays within ``CHUNK_COPIES``.

    A single item larger than the limit still gets a group of its own.
    """
    groups: list[list[int]] = []
    current: list[int] = []
    total = 0
    for position, size in enumerate(sizes):
        if current and total + size > CHUNK_COPIES:
            groups.append(current)
            current, total = [], 0
        current.append(position)
        total += size
    if current:
        groups.append(current)
    return groups


# ----------------------------------------------------------------------------- datasets with a form
@lru_cache(maxsize=None)
def _typical_inputs(dataset: str) -> dict[str, Any]:
    """The typical payment as user-facing inputs (the schema's typical row turned back into fields)."""
    return feature_builder.inputs_from_tables(dataset, data_pack.schema(dataset)["typical"])


@lru_cache(maxsize=None)
def _field_specs(dataset: str) -> dict[str, dict]:
    """The dataset's schema fields by name, read once (``data_pack.schema`` copies the whole schema each call)."""
    return {f["name"]: f for f in data_pack.schema(dataset)["fields"]}


def has_input_fields(dataset: str) -> bool:
    """True when the dataset has a form (factors are over its fields); False for IEEE-CIS (factors over columns)."""
    return bool(_field_specs(dataset))


@dataclass
class _Plan:
    """The swapped copies to score for one payment: the candidate fields and the rows to build their tables."""

    names: list[str]
    rows: list[dict]


def _input_plan(dataset: str, request: FactorRequest) -> _Plan | None:
    """Choose the candidate fields of one payment and describe the copies to build (None = no factors at all)."""
    typical = _typical_inputs(dataset)
    specs = _field_specs(dataset)
    inputs, fields = request.inputs, request.fields
    # A field with no value (e.g. the previous mean of a first payment) or no typical value is skipped: there
    # is nothing to swap, and "missing history" is reported separately in the explanation.
    # Xente's "value" follows the amount unless the analyst typed it, and swapping the amount already swaps the
    # value, so listing both would show the same effect twice.
    follows_amount = {"value"} if dataset == "xente" and "value" not in fields else set()
    names = [n for n in specs if n not in follows_amount and inputs.get(n) is not None
             and typical.get(n) is not None and _differs(inputs[n], typical[n])]
    if not names:
        return None

    # Swapping the amount makes a stored sample's history stale, so build_tables would drop it. Pass the
    # sample's own history values explicitly so the copy changes only the amount.
    sample_history = None
    if request.history_source == "sample":
        sample_history = {n: inputs[n] for n in feature_builder.history_fields(dataset)}
    amount_fields = {"amount", "value"}
    rows = [{"fields": {**fields, name: typical[name]}, "base": request.base,
             "history": sample_history if name in amount_fields and sample_history is not None else request.history}
            for name in names]
    return _Plan(names, rows)


def _score_input_chunk(dataset: str, model_key: str, requests: list[FactorRequest],
                       plans: list[_Plan]) -> list[list[dict]]:
    """Build and score the copies of several payments in one go and rank each payment's factors.

    Raises ``InputError`` when a copy cannot be built; the caller then retries the payments one by one.
    """
    copies = feature_builder.build_tables_many(dataset, [row for plan in plans for row in plan.rows])
    moved = model_registry.score(dataset, model_key, copies)
    specs = _field_specs(dataset)
    results, start = [], 0
    for request, plan in zip(requests, plans):
        stop = start + len(plan.names)
        results.append(_rank(moved[start:stop], plan.names, {n: specs[n]["label"] for n in plan.names},
                             request.score))
        start = stop
    return results


def _input_factors_many(dataset: str, model_key: str, requests: list[FactorRequest]) -> list[list[dict]]:
    """Factors over the dataset's input fields for many payments (see the module docstring)."""
    plans = [_input_plan(dataset, request) for request in requests]
    results: list[list[dict]] = [[] for _ in requests]
    wanted = [i for i, plan in enumerate(plans) if plan is not None]
    for group in _chunks([len(plans[i].names) for i in wanted]):
        indices = [wanted[g] for g in group]
        try:
            ranked = _score_input_chunk(dataset, model_key, [requests[i] for i in indices],
                                        [plans[i] for i in indices])
        except feature_builder.InputError as error:
            # The typical values come from the training data, so this is not the analyst's mistake. Find out which
            # payment is the problem by trying them alone; the others keep their factors, and the bad one is
            # shown without factors instead of failing the whole request.
            logger.warning("Typical values for %s were rejected: %s", dataset, error)
            ranked = []
            for i in indices:
                try:
                    ranked += _score_input_chunk(dataset, model_key, [requests[i]], [plans[i]])
                except feature_builder.InputError:
                    ranked.append([])
        for i, factors_of_payment in zip(indices, ranked):
            results[i] = factors_of_payment
    return results


# ----------------------------------------------------------------------------- ieee_cis (model columns)
def _deviation(value: Any, typical: Any) -> float:
    """How far a column's value is from the typical value, from 0 (same) to 1 (very different or a category)."""
    if isinstance(value, str) or isinstance(typical, str):
        return float(value != typical)
    if pd.isna(value):
        return 1.0
    return abs(float(value) - float(typical)) / (abs(float(value)) + abs(float(typical)) + 1e-12)


def _column_copies(dataset: str, model_entry: dict,
                   tables: dict[str, pd.DataFrame]) -> tuple[list[str], pd.DataFrame | None]:
    """The candidate columns of one payment and a frame with one swapped copy per candidate (``[]``, None = none)."""
    table = model_entry["table"]
    row = tables[table].iloc[0]
    typical = data_pack.schema(dataset)["typical"][table]
    candidates = []
    for column, typical_value in typical.items():
        if typical_value is None or (isinstance(typical_value, float) and math.isnan(typical_value)):
            continue  # no typical value to swap in
        value = row[column]
        if not isinstance(value, str) and pd.isna(value):
            deviation = 1.0  # a missing value is a real difference from a typical payment
        elif _differs(value, typical_value):
            deviation = _deviation(value, typical_value)
        else:
            continue
        candidates.append((deviation, column))
    # Largest deviation first; the stable sort keeps the column order for ties.
    names = [c for _, c in sorted(candidates, key=lambda item: -item[0])[:MAX_COLUMN_CANDIDATES]]
    if not names:
        return [], None

    copies = tables[table].iloc[[0] * len(names)].reset_index(drop=True)
    for i, column in enumerate(names):
        copies.loc[i, column] = typical[column]
    return names, copies


def _column_factors_many(dataset: str, model_entry: dict, requests: list[FactorRequest]) -> list[list[dict]]:
    """Factors over the columns of the table the model reads, for many payments (datasets without input fields)."""
    table = model_entry["table"]
    results: list[list[dict]] = [[] for _ in requests]
    # Each payment has at most MAX_COLUMN_CANDIDATES copies, so groups of that size bound the memory used.
    for group in _chunks([MAX_COLUMN_CANDIDATES] * len(requests)):
        parts = []
        for i in group:
            names, copies = _column_copies(dataset, model_entry, requests[i].tables)
            if names:
                parts.append((i, names, copies))
        if not parts:
            continue
        frame = parts[0][2] if len(parts) == 1 else pd.concat([copies for _, _, copies in parts], ignore_index=True)
        moved = model_registry.score(dataset, model_entry["key"], {table: frame})
        start = 0
        for i, names, _ in parts:
            labels = {c: _COLUMN_NAMES.get(c, f"input {c}") for c in names}
            results[i] = _rank(moved[start:start + len(names)], names, labels, requests[i].score)
            start += len(names)
    return results


# ----------------------------------------------------------------------------- public functions
def top_factors_many(dataset: str, model_entry: dict, requests: list[FactorRequest]) -> list[list[dict]]:
    """Factors of many payments at once: one list per request, in the order given.

    ``model_entry`` is the catalogue entry of the model that produced the scores. Each result is exactly what
    ``top_factors`` returns for that payment alone.
    """
    if not requests:
        return []
    if not _field_specs(dataset):
        return _column_factors_many(dataset, model_entry, requests)
    return _input_factors_many(dataset, model_entry["key"], requests)


def top_factors(dataset: str, model_entry: dict, *, score: float, tables: dict[str, pd.DataFrame], fields: dict,
                base: dict | None, history: dict | None, history_source: str, inputs: dict) -> list[dict]:
    """Return up to three factors, strongest first: ``{"field", "label", "direction", "delta"}``.

    ``model_entry`` is the catalogue entry of the model that produced ``score``. ``tables`` are the payment's
    model tables, ``fields`` the (non-null) fields of the request, ``base``/``history``/``history_source`` how
    the tables were built, and ``inputs`` the payment as user-facing input values.
    """
    request = FactorRequest(score=score, fields=fields, base=base, history=history, history_source=history_source,
                            inputs=inputs, tables=tables)
    return top_factors_many(dataset, model_entry, [request])[0]
