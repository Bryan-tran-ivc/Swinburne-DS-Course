"""Read-only sensitivity analysis; each waterfall step is a real model evaluation."""
import math
import sys

import pandas as pd

from app import db
from app.errors import ApiError
from app.services import data_pack, factors, feature_builder, model_registry, scoring


def _unavailable():
    return ApiError(409, "context_unavailable", "The original model inputs could not be reproduced. "
                    "Open a new check to explore a scenario. The saved assessment is still available.")


def _context(record):
    dataset = record["dataset"]
    context = record.get("scoring_context")
    base = None
    if record["base_sample_id"] is not None:
        base = data_pack.sample(dataset, record["base_sample_id"])
    elif record["source"] == "monitor":
        row = (context or {}).get("replay_row")
        if row is None:
            raise _unavailable()
        base = next((p for p in data_pack.replay_view(dataset) if p["row"] == row), None)
        if base is None:
            raise _unavailable()
    if context is not None:
        return base, context["fields"], context["history"]
    base_inputs = feature_builder.inputs_from_tables(dataset, base["tables"]) if base else {}
    fields = {k: v for k, v in record["inputs"].items() if v is not None and v != base_inputs.get(k)}
    return base, fields, None


def _waterfall(dataset, model, tables, inputs, top, score):
    """Start at the typical row. Restore the ranked fields in order, holding the others at case values."""
    table = model["table"]
    typical = data_pack.schema(dataset)["typical"]
    reference = feature_builder.build_tables(dataset, {}, base=typical)[table]
    frames = [reference]
    labels = ["Other inputs together"]
    names = [f["field"] for f in top]
    if factors.has_input_fields(dataset):
        typical_inputs = feature_builder.inputs_from_tables(dataset, typical)
        history = {k: inputs[k] for k in feature_builder.history_fields(dataset)}
        for index in range(len(names)):
            overrides = {k: typical_inputs[k] for k in names[index:]}
            frames.append(feature_builder.build_tables(dataset, overrides, base=tables, history=history)[table])
    else:
        for index in range(len(names)):
            copy = tables[table].copy()
            for name in names[index:]:
                copy[name] = reference[name]
            frames.append(copy)
    labels.extend(f["label"] for f in top)
    values = list(model_registry.score(dataset, model["key"], {table: pd.concat(frames, ignore_index=True)}))
    values.append(score)
    steps = [{"label": label, "delta": float(b - a)} for label, a, b in zip(labels, values, values[1:])]
    return float(values[0]), steps


def _saved_row(prediction_id):
    record = db.get_prediction(prediction_id)
    if record is None:
        raise ApiError(404, "not_found", "This saved result could not be found.")
    dataset = record["dataset"]
    model = next((m for m in data_pack.dataset(dataset)["models"] if m["key"] == record["model_key"]), None)
    if model is None:
        raise _unavailable()
    base, fields, history = _context(record)
    original = feature_builder.build_tables(dataset, fields, base, history)
    baseline = float(model_registry.score(dataset, model["key"], original)[0])
    if not math.isclose(baseline, record["score"], rel_tol=1e-6, abs_tol=1e-8):
        raise _unavailable()
    return record, model, original, baseline


def compare_saved(prediction_id):
    record, _, tables, _ = _saved_row(prediction_id)
    results, _ = scoring.compare_tables(record["dataset"], tables)
    return {"dataset": record["dataset"], "results": results}


def preview(prediction_id, changes):
    record, model, original, baseline = _saved_row(prediction_id)
    dataset = record["dataset"]
    allowed = {f["name"] for f in data_pack.schema(dataset)["fields"] if f["type"] in ("number", "integer")}
    if any(k not in allowed or type(v) not in (float, int) or not -sys.float_info.max <= v <= sys.float_info.max for k, v in changes.items()):
        raise feature_builder.InputError([{"field": "fields", "message": "Choose a numeric input from this portfolio."}])
    # Start from the exact prepared row so analytic previews never consult more recent account history.
    frozen = {k: record["inputs"].get(k) for k in feature_builder.history_fields(dataset)}
    tables = feature_builder.build_tables(dataset, changes, original, frozen) if changes else original
    inputs = feature_builder.inputs_from_tables(dataset, tables)
    score = float(model_registry.score(dataset, model["key"], tables)[0]) if changes else baseline
    top = factors.top_factors(dataset, model, score=score, tables=tables, fields=changes, base=original,
                              history=frozen, history_source="provided", inputs=inputs) if changes else record["factors"]
    reference, steps = _waterfall(dataset, model, tables, inputs, top, score)
    level = "low" if score < record["threshold"] else "high" if score >= record["high_threshold"] else "medium"
    return {"dataset": dataset, "score": score, "risk_level": level, "factors": top,
            "reference_score": reference, "steps": steps}


def profiles(prediction_id):
    """A small reference set, selected by proximity to typical inputs in this dataset."""
    case = scoring.get_prediction(prediction_id)
    dataset = case["dataset"]
    schema = data_pack.schema(dataset)
    typical = feature_builder.inputs_from_tables(dataset, schema["typical"])
    rank = {f["field"]: i for i, f in enumerate(case["factors"])}
    fields = sorted((f for f in schema["fields"] if f["type"] in ("number", "integer")
                     and all(isinstance(v, (float, int)) and math.isfinite(v) for v in
                             (case["inputs"].get(f["name"]), typical.get(f["name"]), f.get("min"), f.get("max")))
                     and f["max"] > f["min"]), key=lambda f: rank.get(f["name"], 100))[:3]
    rows = []
    if len(fields) >= 2:
        for sample in data_pack.samples(dataset):
            if sample["sample_id"] == case["base_sample_id"]:
                continue
            inputs = feature_builder.inputs_from_tables(dataset, sample["tables"])
            values = [inputs[f["name"]] for f in fields]
            if any(v is None or not math.isfinite(v) for v in values):
                continue
            distance = sum(abs(v - typical[f["name"]]) / (f["max"] - f["min"]) for f, v in zip(fields, values))
            rows.append((distance, sample["sample_id"], values))
    return {"dataset": dataset, "fields": [{"label": f["label"], "unit": f.get("unit")} for f in fields],
            "case": [case["inputs"][f["name"]] for f in fields],
            "peers": [{"sample_id": i, "values": v} for _, i, v in sorted(rows)[:6]]}
