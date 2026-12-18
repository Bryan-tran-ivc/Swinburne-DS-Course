"""Scoring: the one place that turns a payment request into a saved Prediction.

Routers call these functions and contain no model, pandas or SQL code. Later packages reuse them:

* the form calls ``score_payment`` once per payment;
* the CSV batch upload calls ``score_batch`` once for the whole file (``source="batch"``, ``batch_id=...``);
* the live monitor calls ``score_payment`` with ``base_payment=<a replay payment>`` and ``source="monitor"``.

Both functions run the same building blocks (``_prepare`` and ``_predict``), which work on a *list* of payments;
``score_payment`` simply passes a list of one. That keeps one definition of how a Prediction is assembled, and
makes the batch fast: every model is called once for all rows instead of once per row.

The flow: validate -> resolve the base sample -> resolve the history -> build the
model tables -> score -> risk level -> factors -> extras (expected amount, cluster group) -> explanation -> save ->
return the Prediction. The Prediction is a plain dictionary shaped like the API response.
"""

from __future__ import annotations

import logging
import math
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from functools import lru_cache
from typing import Any

import numpy as np
import pandas as pd

from app import db
from app.errors import ApiError
from app.services import analytics, auth, data_pack, explanation, factors, feature_builder, history, model_registry

logger = logging.getLogger("fraudlens.scoring")


# ----------------------------------------------------------------------------- catalogue helpers
@lru_cache(maxsize=None)
def _catalog_index(dataset: str) -> tuple[str, dict[str, dict]]:
    """The dataset's display name and a ``{model_key: model entry}`` map, read once per dataset.

    Cached because presenting a page of 200 results would otherwise copy the whole catalogue entry 200 times.
    The catalogue only changes when the data pack is rebuilt, which needs a server restart anyway.
    """
    entry = data_pack.dataset(dataset)
    return entry["name"], {m["key"]: m for m in entry["models"]}


def _model_ref(model: dict) -> dict[str, Any]:
    """The short model description used in responses."""
    return {"key": model["key"], "name": model["name"], "family": model["family"],
            "is_final": bool(model["is_final"])}


def _choose_model(dataset: str, model_key: str | None) -> dict:
    """Find the catalogue entry of the model to score with (the final model when none was named).

    Raises ``ApiError`` 404 for an unknown model and ``InputError`` (422) for the expected-amount regressor,
    which predicts money, not a fraud score.
    """
    _, models = _catalog_index(dataset)
    key = model_key or data_pack.dataset(dataset)["final_model"]
    if key not in models:
        raise ApiError(404, "not_found", f"dataset '{dataset}' has no model '{key}'")
    if models[key]["family"] == "regression":
        raise feature_builder.InputError([{
            "field": "model", "message": "The expected-amount model predicts an amount, not a fraud score. "
                                         "Choose a classifier, clustering or anomaly model."}])
    return models[key]


# ----------------------------------------------------------------------------- shared preparation
@dataclass
class PaymentRequest:
    """One payment to score: its input fields and where its base row and its history come from.

    ``base_sample_id`` names a stored sample; ``base_payment`` is an already loaded sample or replay payment (the
    monitor). ``entity_id`` selects the server-side history of an account, card or customer.
    """

    fields: dict[str, Any]
    base_sample_id: int | None = None
    entity_id: str | None = None
    base_payment: dict | None = None


def _same_value(sent: Any, stored: Any) -> bool:
    """True when a sent field value equals the base payment's value (numbers with a tiny tolerance)."""
    numbers = (int, float)
    if (isinstance(sent, numbers) and not isinstance(sent, bool) and isinstance(stored, numbers)
            and not isinstance(stored, bool)):
        return math.isclose(float(sent), float(stored), rel_tol=1e-9, abs_tol=1e-9)
    return str(sent) == str(stored)


def _amount_of(inputs: dict, rows: dict[str, dict]) -> float | None:
    """The payment amount for charts: the ``amount`` input, or IEEE-CIS's ``TransactionAmt``; None if neither.

    ``rows`` are the payment's model rows, one dictionary per table.
    """
    if inputs.get("amount") is not None:
        return float(inputs["amount"])
    for row in rows.values():
        if "TransactionAmt" in row:
            return float(row["TransactionAmt"])
    return None


def _row_dicts(tables: dict[str, pd.DataFrame]) -> list[dict[str, dict]]:
    """Split the frames of many payments into one ``{table: row dictionary}`` per payment (one pass per table)."""
    records = {name: frame.to_dict("records") for name, frame in tables.items()}
    count = len(next(iter(records.values())))
    return [{name: rows[i] for name, rows in records.items()} for i in range(count)]


@dataclass
class _Payment:
    """One validated payment and everything learned about it while its model rows were built."""

    request: PaymentRequest
    fields: dict[str, Any]                  # the request's fields without the nulls (null means "not sent")
    base: dict | None
    history: dict[str, float | None] | None
    history_source: str
    inputs: dict[str, Any]
    warnings: list[dict]
    amount: float | None
    actual_label: str | None                # the base's label, only while the payment still equals the base


@dataclass
class _Prepared:
    """A set of validated payments ready to score: the payments and their model tables (one row per payment)."""

    dataset: str
    entry: dict
    payments: list[_Payment]
    tables: dict[str, pd.DataFrame]


def _resolve_bases(dataset: str, requests: list[PaymentRequest]) -> list[dict | None]:
    """The base row of each request: a stored sample (read once per id), the given payment, or None."""
    samples: dict[int, dict] = {}
    bases: list[dict | None] = []
    for request in requests:
        if request.base_sample_id is None:
            bases.append(request.base_payment)
            continue
        if request.base_sample_id not in samples:
            samples[request.base_sample_id] = data_pack.sample(dataset, request.base_sample_id)  # KeyError -> 404
        bases.append(samples[request.base_sample_id])
    return bases


def _validate_all(dataset: str, fields: list[dict], bases: list[dict | None]) -> None:
    """Validate every payment before the database or a model is touched; raise one ``InputError`` for all.

    With several payments each error carries its 1-based ``row`` (the router reports those under ``error.rows``).
    """
    errors: list[dict] = []
    for number, (payment_fields, base) in enumerate(zip(fields, bases), start=1):
        found = feature_builder.validate_fields(dataset, payment_fields, require_all=base is None)
        errors += [{**e, "row": number} for e in found] if len(fields) > 1 else found
    if errors:
        raise feature_builder.InputError(errors)


def _amounts_without_history(dataset: str, positions: list[int], fields: list[dict],
                             bases: list[dict | None]) -> dict[int, float | None]:
    """The saved amount of the payments at ``positions``, found by building their rows once without history.

    A payment's amount does not depend on its history (history only fills the history columns), so this is
    the amount that will be saved with it. The history of an entity's *next* row needs it.
    """
    if not positions:
        return {}
    tables = feature_builder.build_tables_many(dataset, [{"fields": fields[i], "base": bases[i]} for i in positions])
    amounts = {}
    for position, rows in zip(positions, _row_dicts(tables)):
        amounts[position] = _amount_of(feature_builder.inputs_from_tables(dataset, rows), rows)
    return amounts


def _server_histories(dataset: str, requests: list[PaymentRequest], fields: list[dict], bases: list[dict | None],
                      now: datetime) -> list[dict[str, float | None] | None]:
    """The server-side history each payment sees, in file order, as if the payments were scored one by one.

    Payment *k* of an entity sees the saved payments of that entity and also payments 1 to *k-1* of this same
    set. Their amounts are known before any scoring (see ``_amounts_without_history``), so the history of every
    payment can be worked out first, in one cheap pass, and all payments can then be built and scored together.
    The last payment of each entity needs no amount: nobody reads it afterwards.
    """
    histories: list[dict[str, float | None] | None] = [None] * len(requests)
    if not history.has_history(dataset):
        return histories
    entities = [request.entity_id or None for request in requests]
    last_row = {entity: i for i, entity in enumerate(entities) if entity}
    if not last_row:
        return histories

    running = history.RunningHistory(dataset, last_row, now)
    feeders = [i for i, entity in enumerate(entities) if entity and last_row[entity] != i]
    amounts = _amounts_without_history(dataset, feeders, fields, bases)
    for i, entity in enumerate(entities):
        if entity:
            histories[i] = running.history_for(entity)
            if i in amounts:
                running.record(entity, amounts[i])
    return histories


def _prepare(dataset: str, requests: list[PaymentRequest], now: datetime) -> _Prepared:
    """Validate payments and build their model tables: the single place that does this for one payment or many.

    Order: validate -> base rows -> server history -> build all tables in one call ->
    user-facing inputs, history source and range warnings per payment. History is "provided fields > the server's
    own history > the sample's values > none".
    """
    entry = data_pack.dataset(dataset)              # raises KeyError (HTTP 404) for an unknown dataset
    bases = _resolve_bases(dataset, requests)
    fields = [{k: v for k, v in request.fields.items() if v is not None} for request in requests]
    _validate_all(dataset, fields, bases)
    histories = _server_histories(dataset, requests, fields, bases, now)
    tables = feature_builder.build_tables_many(
        dataset, [{"fields": f, "base": b, "history": h} for f, b, h in zip(fields, bases, histories)])

    base_inputs: dict[int, dict] = {}               # a base's inputs, worked out once however many rows use it
    payments = []
    for request, payment_fields, base, payment_history, rows in zip(requests, fields, bases, histories,
                                                                    _row_dicts(tables)):
        inputs = feature_builder.inputs_from_tables(dataset, rows)
        actual_label = None
        if base is not None:
            if id(base) not in base_inputs:
                base_inputs[id(base)] = feature_builder.inputs_from_tables(dataset, base["tables"])
            if all(_same_value(v, base_inputs[id(base)].get(k)) for k, v in payment_fields.items()):
                actual_label = base["label"]
        payments.append(_Payment(
            request=request, fields=payment_fields, base=base, history=payment_history,
            history_source=feature_builder.history_source(dataset, payment_fields, base, payment_history),
            inputs=inputs, warnings=feature_builder.field_warnings(dataset, payment_fields),
            amount=_amount_of(inputs, rows), actual_label=actual_label))
    return _Prepared(dataset, entry, payments, tables)


def _extras_many(prepared: _Prepared, kmeans_scores: np.ndarray | None = None) -> list[dict[str, dict]]:
    """Expected amount (datasets with a regressor) and KMeans group (datasets with KMeans), one dict per payment.

    ``kmeans_scores`` lets the compare endpoint pass the KMeans distances it already has so they are not
    computed twice. Each model is called once for all payments.
    """
    dataset, tables = prepared.dataset, prepared.tables
    extras: list[dict[str, dict]] = [{} for _ in prepared.payments]
    expected = model_registry.expected_amount(dataset, tables)
    if expected is not None:
        for payment, extra, expected_value in zip(prepared.payments, extras, expected):
            inputs = payment.inputs
            # Xente's "value" is the size of the payment; its "amount" is signed. Others use the amount.
            actual = abs(float(inputs["value"] if inputs.get("value") is not None else inputs["amount"]))
            expected_value = float(expected_value)
            extra["expected_amount"] = {"expected": expected_value, "actual": actual,
                                        "ratio": actual / expected_value if expected_value > 0 else None,
                                        "currency": prepared.entry["currency"]}
    groups = model_registry.cluster_group(dataset, tables)
    if groups is not None:
        _, models = _catalog_index(dataset)
        distances = kmeans_scores if kmeans_scores is not None else model_registry.score(dataset, "kmeans", tables)
        threshold = float(models["kmeans"]["threshold"])
        for extra, group, distance in zip(extras, groups, distances):
            extra["cluster"] = {"group": int(group), "distance": float(distance), "threshold": threshold,
                                "flagged": float(distance) >= threshold}
    return extras


def _risk_level(model: dict, score: float) -> str:
    """``low`` below the model's threshold, ``high`` from its high threshold, else ``medium``.

    The same rule as ``model_registry.risk_level`` but on the catalogue entry already in hand: the registry
    function re-reads (and deep-copies) the whole dataset catalogue on every call, which adds up over a batch.
    """
    if score < float(model["threshold"]):
        return "low"
    return "high" if score >= float(model["high_threshold"]) else "medium"


def _judge(model: dict, score: float) -> dict[str, Any]:
    """Threshold facts of one score: ratio, flagged and risk level."""
    level = _risk_level(model, score)
    return {"score_kind": model["score_kind"], "threshold": float(model["threshold"]),
            "high_threshold": float(model["high_threshold"]), "score_ratio": score / float(model["threshold"]),
            "flagged": level != "low", "risk_level": level}


def _now() -> datetime:
    """The current UTC time, to the second (the resolution stored in ``created_at``)."""
    return datetime.now(timezone.utc).replace(microsecond=0)


# ----------------------------------------------------------------------------- assembling Predictions
def _one_row(tables: dict[str, pd.DataFrame], position: int) -> dict[str, pd.DataFrame]:
    """The one-row tables of the payment at ``position`` (dtypes kept)."""
    return {name: frame.iloc[[position]] for name, frame in tables.items()}


def _predict(dataset: str, model_entry: dict, requests: list[PaymentRequest], *, now: datetime, source: str,
             batch_id: str | None) -> list[dict]:
    """Score payments with one model and return their database records (not saved yet, latency not set).

    This is the one place that defines how a Prediction is put together; ``score_payment`` calls it with one
    payment and ``score_batch`` with up to 2,000. Every model is called once for all payments: the score, the
    swapped copies of the factors, the expected amount and the KMeans group.
    Flow: prepare -> score -> risk level -> factors -> extras -> explanation -> record.
    """
    prepared = _prepare(dataset, requests, now)
    scores = [float(s) for s in model_registry.score(dataset, model_entry["key"], prepared.tables)]
    judged = [_judge(model_entry, score) for score in scores]
    column_mode = not factors.has_input_fields(dataset)     # only IEEE-CIS factors read the model rows
    tops = factors.top_factors_many(dataset, model_entry, [
        factors.FactorRequest(score=score, fields=p.fields, base=p.base, history=p.history,
                              history_source=p.history_source, inputs=p.inputs,
                              tables=_one_row(prepared.tables, i) if column_mode else None)
        for i, (p, score) in enumerate(zip(prepared.payments, scores))])
    extras = _extras_many(prepared)

    entity = prepared.entry["entity"]
    records = []
    for payment, score, judge, top, extra in zip(prepared.payments, scores, judged, tops, extras):
        text = explanation.build_explanation(
            risk_level=judge["risk_level"], score=score, threshold=judge["threshold"], flagged=judge["flagged"],
            factors=top, history_missing=entity is not None and payment.history_source == "none",
            entity_label=entity["label"] if entity else None, score_kind=judge["score_kind"])
        records.append({
            "created_at": now.strftime(db.TIME_FORMAT), "source": source, "dataset": dataset,
            "model_key": model_entry["key"], "score": score, **judge, "amount": payment.amount,
            "entity_id": payment.request.entity_id, "base_sample_id": payment.request.base_sample_id,
            "batch_id": batch_id, "actual_label": payment.actual_label, "history_source": payment.history_source,
            "factors": top, "explanation": text, "extras": extra, "inputs": payment.inputs,
            "warnings": payment.warnings,
            "scoring_context": {"fields": payment.fields, "history": payment.history,
                                "replay_row": payment.base.get("row") if source == "monitor" and payment.base else None},
        })
    return records


# ----------------------------------------------------------------------------- scoring one payment
def score_payment(dataset: str, fields: dict[str, Any], *, model: str | None = None,
                  base_sample_id: int | None = None, base_payment: dict | None = None,
                  entity_id: str | None = None, source: str = "form", batch_id: str | None = None) -> dict:
    """Score one payment with one model, save it and return the Prediction.

    ``fields`` are the dataset's input fields. ``model`` is a model key (None = the dataset's final model).
    The base row is a stored sample (``base_sample_id``) or an already loaded sample/replay payment
    (``base_payment``, used by the monitor). ``source`` is ``form``, ``batch`` or ``monitor``.

    Raises ``KeyError``/``ApiError`` (404) for an unknown dataset, model or sample, ``InputError`` (422) for
    invalid fields or the regressor as model, and ``ModelUnavailable`` (503) for a broken model file.
    """
    started = time.perf_counter()
    now = _now()
    model_entry = _choose_model(dataset, model)
    [record] = _predict(dataset, model_entry, [PaymentRequest(fields, base_sample_id, entity_id, base_payment)],
                        now=now, source=source, batch_id=batch_id)
    record["created_by"] = auth.acting_username()
    # Latency covers everything the caller waits for, except writing the row.
    record["latency_ms"] = round((time.perf_counter() - started) * 1000)
    prediction_id = db.insert_prediction(record)
    logger.info("scored prediction %s: dataset=%s model=%s risk=%s source=%s latency_ms=%s", prediction_id,
                dataset, model_entry["key"], record["risk_level"], source, record["latency_ms"])
    return get_prediction(prediction_id)


def score_batch(dataset: str, payments: list[PaymentRequest], *, model: str | None = None, source: str = "batch",
                batch_id: str | None = None) -> list[dict]:
    """Score many payments with one model, save them all in one transaction and return the Predictions in order.

    The result of every payment is what ``score_payment`` would give if the payments were entered one by one in
    this order: a payment sees the history left by the earlier payments of the same ``entity_id``, including the
    earlier ones of this list. Differences from calling ``score_payment`` in a loop: all payments share one
    ``created_at`` (and so "seconds since the previous payment" between them is 0), and ``latency_ms`` is the
    batch time divided by the number of payments.

    All or nothing: scoring finishes before anything is saved, and the save is one transaction. Raises what
    ``score_payment`` raises; an ``InputError`` names the bad payment under ``row`` (1 = the first).
    """
    started = time.perf_counter()
    now = _now()
    model_entry = _choose_model(dataset, model)
    if not payments:
        return []
    records = _predict(dataset, model_entry, payments, now=now, source=source, batch_id=batch_id)
    latency = round((time.perf_counter() - started) * 1000 / len(records))
    created_by = auth.acting_username()
    for record in records:
        record["latency_ms"] = latency
        record["created_by"] = created_by
    ids = db.insert_predictions(records)
    # Read the rows back so the result is exactly what GET returns (the JSON round trip included).
    saved = db.batch_records(batch_id) if batch_id is not None else [db.get_prediction(i) for i in ids]
    logger.info("scored %d payments: dataset=%s model=%s source=%s batch=%s in %.2f s", len(ids), dataset,
                model_entry["key"], source, batch_id, time.perf_counter() - started)
    return [present(record) for record in saved]


def compare_payment(dataset: str, fields: dict[str, Any], *, base_sample_id: int | None = None,
                    entity_id: str | None = None) -> dict:
    """Score one payment with every classification, clustering and anomaly model of its dataset (not saved).

    The dataset's final model comes first, the others follow in catalogue order. The expected-amount regressor
    is not a scoring model; its result is in ``extras``.
    """
    started = time.perf_counter()
    prepared = _prepare(dataset, [PaymentRequest(fields, base_sample_id, entity_id)], _now())
    results, scores = compare_tables(dataset, prepared.tables)
    known = np.array([scores["kmeans"]]) if "kmeans" in scores else None
    return {"dataset": dataset, "results": results, "extras": _extras_many(prepared, known)[0],
            "warnings": prepared.payments[0].warnings,
            "latency_ms": round((time.perf_counter() - started) * 1000)}

def compare_tables(dataset, tables):
    """Evaluate one frozen model row against every scoring model in this portfolio."""
    scores = {key: float(values[0]) for key, values in model_registry.score_all(dataset, tables).items()}
    _, models = _catalog_index(dataset)
    ordered = sorted((models[key] for key in scores), key=lambda m: not m["is_final"])  # stable: final first
    results = [{"model": _model_ref(m), "score": scores[m["key"]],
                **{k: v for k, v in _judge(m, scores[m["key"]]).items() if k != "high_threshold"}}
               for m in ordered]
    return results, scores



# ----------------------------------------------------------------------------- reading and managing results
def present(record: dict[str, Any]) -> dict[str, Any]:
    """Turn a stored record into the API's Prediction object (adds the model and dataset names, nests the review)."""
    dataset_name, models = _catalog_index(record["dataset"])
    model = models.get(record["model_key"]) or {"key": record["model_key"], "name": record["model_key"],
                                                "family": "classification", "is_final": False}
    return {
        "id": record["id"], "created_at": record["created_at"], "source": record["source"],
        "dataset": record["dataset"], "dataset_name": dataset_name, "model": _model_ref(model),
        "score": record["score"], "score_kind": record["score_kind"], "threshold": record["threshold"],
        "high_threshold": record["high_threshold"], "score_ratio": record["score_ratio"],
        "flagged": record["flagged"], "risk_level": record["risk_level"], "factors": record["factors"],
        "explanation": record["explanation"], "extras": record["extras"], "inputs": record["inputs"],
        "warnings": record["warnings"], "history_source": record["history_source"],
        "entity_id": record["entity_id"], "base_sample_id": record["base_sample_id"],
        "actual_label": record["actual_label"], "batch_id": record["batch_id"],
        "review": {"status": record["status"], "note": record["note"], "reviewed_at": record["reviewed_at"],
                   "reviewed_by": record.get("reviewed_by")},
        "latency_ms": record["latency_ms"], "created_by": record.get("created_by"),
    }


def _missing(prediction_id: int) -> ApiError:
    """The 404 for a prediction id that does not exist."""
    return ApiError(404, "not_found", f"There is no saved result with id {prediction_id}.")


def get_prediction(prediction_id: int) -> dict:
    """Return one saved Prediction; raises a 404 ``ApiError`` when the id does not exist."""
    record = db.get_prediction(prediction_id)
    if record is None:
        raise _missing(prediction_id)
    return present(record)


def list_predictions(*, dataset: str | None = None, risk_level: str | None = None, status: str | None = None,
                     flagged: bool | None = None, source: str | None = None, batch_id: str | None = None,
                     q: str | None = None, sort: str = "created_at", order: str = "desc", page: int = 1,
                     page_size: int = 25, time_from: str | None = None, time_to: str | None = None,
                     category_field: str | None = None, category_value: str | None = None,
                     score_bins: str | None = None, utc_slot: int | None = None, min_ratio: float | None = None) -> dict:
    """Return one page of saved Predictions (``items``, ``total``, ``page``, ``page_size``).

    ``time_from`` / ``time_to`` (ISO 8601, inclusive) and ``category_field`` + ``category_value`` are checked by
    ``analytics.list_filters``: an unknown dataset is a 404, a bad time range or category filter a 422.
    """
    extra = analytics.list_filters(dataset, time_from, time_to, category_field, category_value)
    records, total = db.list_predictions(dataset=dataset, risk_level=risk_level, status=status, flagged=flagged,
                                         source=source, batch_id=batch_id, q=q, sort=sort, order=order,
                                         page=page, page_size=page_size, utc_slot=utc_slot, min_ratio=min_ratio,
                                         score_ranges=analytics.score_ranges(score_bins, dataset), **extra)
    return {"items": [present(r) for r in records], "total": total, "page": page, "page_size": page_size}


def review_prediction(prediction_id: int, status: str, note: str, reviewed_by: str | None = None, expected=None) -> dict:
    """Save the analyst's decision, note and username (the review time is now) and return the updated Prediction."""
    if not db.update_review(prediction_id, status, note, db.utc_now_text(), reviewed_by, expected):
        if expected and db.get_prediction(prediction_id) is not None:
            raise ApiError(409, "review_changed", "Another review was saved. Reopen the result to see the latest decision.")
        raise _missing(prediction_id)
    return get_prediction(prediction_id)


def delete_prediction(prediction_id: int) -> None:
    """Delete a saved Prediction; raises a 404 ``ApiError`` when the id does not exist."""
    if not db.delete_prediction(prediction_id):
        raise _missing(prediction_id)
