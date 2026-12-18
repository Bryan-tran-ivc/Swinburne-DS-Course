"""Analytics: the overview of saved predictions and the Assignment 2 metrics of every model.

* ``overview`` reads *saved predictions* (what analysts and the monitor scored in this app) for one dataset.
* ``model_metrics`` / ``all_model_metrics`` read the *catalogue* (Assignment 2's results). They never score.

The functions only read; nothing here changes stored data.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from app import db
from app.services import data_pack, dataset_views, feature_builder

TIMESERIES_LIMIT = 500          # most minute buckets returned (the latest ones)
SCATTER_LIMIT = 2000            # most scatter points returned (the latest ones)
CATEGORY_LIMIT = 25             # most category values returned (the most common ones)

# Fixed bins for the score-ratio histogram. score_ratio = score / threshold, so 1 is exactly "at the threshold".
# Fine steps below 1 and a long tail above, because flagged payments (ratio >= 1) are the rare, interesting ones.
# The last bin is open-ended (10 and above).
SCORE_RATIO_EDGES = [0.0, 0.1, 0.25, 0.5, 0.75, 1.0, 1.5, 2.0, 3.0, 5.0, 10.0]

# Category inputs that describe a payment best, in order of preference, when the caller does not choose one.
PREFERRED_CATEGORY_FIELDS = ("ProductCategory", "category")


# ----------------------------------------------------------------------------- helpers
def parse_time_filter(name: str, text: str | None) -> str | None:
    """Convert an ISO 8601 timestamp to the stored format (UTC, to the second), or None when not given.

    A timestamp without a zone is taken as UTC. Raises ``InputError`` (HTTP 422) naming the query parameter
    ``name`` when the text cannot be read.
    """
    if text is None or text.strip() == "":
        return None
    try:
        moment = datetime.fromisoformat(text.strip().replace("Z", "+00:00").replace("z", "+00:00"))
    except ValueError:
        raise feature_builder.InputError([{
            "field": name, "message": "Use an ISO 8601 time such as 2026-11-12T08:15:00Z."}]) from None
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return moment.astimezone(timezone.utc).strftime(db.TIME_FORMAT)


def category_fields(dataset: str) -> list[dict[str, str]]:
    """The dataset's category input fields as ``{"name", "label"}`` (empty for ulb and ieee_cis)."""
    return [{"name": f["name"], "label": f["label"]} for f in data_pack.schema(dataset)["fields"]
            if f["type"] == "category"]


def default_category_field(fields: list[dict[str, str]]) -> str | None:
    """The most useful category field: a preferred name if present, else the first category field, else None."""
    names = [f["name"] for f in fields]
    for preferred in PREFERRED_CATEGORY_FIELDS:
        if preferred in names:
            return preferred
    return names[0] if names else None


def parse_time_range(time_from: str | None, time_to: str | None) -> tuple[str | None, str | None]:
    """Both ends of a time range in the stored format (None when not given).

    Raises ``InputError`` (HTTP 422) for a time that cannot be read or a ``from`` later than ``to``. The
    overview, the queue and the export all use this, so the three agree on what a range means.
    """
    created_from = parse_time_filter("from", time_from)
    created_to = parse_time_filter("to", time_to)
    if created_from and created_to and created_from > created_to:
        raise feature_builder.InputError([{"field": "from", "message": "'from' must not be later than 'to'."}])
    return created_from, created_to


def check_category_field(dataset: str, category_field: str) -> None:
    """Raise ``InputError`` (422) unless ``category_field`` is a category input of ``dataset``.

    This is the whitelist that stands between a query parameter and the JSON path used in SQL.
    """
    names = [f["name"] for f in category_fields(dataset)]
    if category_field not in names:
        allowed = ", ".join(names) or "none (this dataset has no category inputs)"
        raise feature_builder.InputError([{"field": "category_field",
                                           "message": f"Not a category input of {dataset}. Choose one of: {allowed}."}])


def list_filters(dataset: str | None, time_from: str | None, time_to: str | None, category_field: str | None,
                 category_value: str | None) -> dict[str, str | None]:
    """Check the time and category filters of the queue and the export and return them for ``db``.

    The result has the keys ``created_from``, ``created_to``, ``category_field`` and ``category_value``.
    ``category_field`` and ``category_value`` are valid only together and only with a ``dataset`` (a field name
    means nothing across datasets); the field must be a category input of that dataset. Raises ``InputError``
    (422) for any problem and ``KeyError`` (404) for an unknown dataset.
    """
    if dataset is not None:
        data_pack.dataset(dataset)                              # 404 first, as for the other filters
    created_from, created_to = parse_time_range(time_from, time_to)
    if category_field is None and category_value is None:
        return {"created_from": created_from, "created_to": created_to,
                "category_field": None, "category_value": None}
    if category_field is None:
        raise feature_builder.InputError([{"field": "category_field",
                                           "message": "Send category_field together with category_value."}])
    if category_value is None:
        raise feature_builder.InputError([{"field": "category_value",
                                           "message": "Send category_value together with category_field."}])
    if dataset is None:
        raise feature_builder.InputError([{"field": "dataset",
                                           "message": "A category filter needs a dataset, because fields differ "
                                                      "between datasets."}])
    check_category_field(dataset, category_field)
    return {"created_from": created_from, "created_to": created_to,
            "category_field": category_field, "category_value": category_value}


# ----------------------------------------------------------------------------- overview
def score_ranges(bins: str | None, dataset: str | None):
    if bins is None:
        return None
    indices = bins.split(",")
    edges = SCORE_RATIO_EDGES
    if not dataset or len(indices) > len(edges) or any(i not in {str(n) for n in range(len(edges))} for i in indices):
        raise feature_builder.InputError([{"field": "score_bins", "message": "Choose valid score bands for one dataset."}])
    return [(edges[i], edges[i + 1] if i + 1 < len(edges) else None) for i in sorted({int(i) for i in indices})]


def overview(dataset: str, *, source: str | None = None, time_from: str | None = None, time_to: str | None = None,
             category_field: str | None = None, score_bins: str | None = None) -> dict[str, Any]:
    """KPIs and chart data of the saved predictions of one dataset.

    ``time_from`` and ``time_to`` are ISO timestamps (inclusive). Raises ``KeyError`` (404) for an unknown dataset
    and ``InputError`` (422) for a bad time, a ``time_from`` after ``time_to`` or a ``category_field`` that is
    not a category input of the dataset. An empty database gives zeros and empty lists.
    """
    data_pack.dataset(dataset)                                  # 404 for an unknown dataset
    created_from, created_to = parse_time_range(time_from, time_to)

    fields = category_fields(dataset)
    if category_field is not None:
        check_category_field(dataset, category_field)
    chosen = category_field or default_category_field(fields)

    filters = {"dataset": dataset, "source": source, "created_from": created_from, "created_to": created_to}
    bands = score_ranges(score_bins, dataset)
    population = None
    if bands:
        population = {"bin_edges": SCORE_RATIO_EDGES, "counts": db.score_ratio_histogram(SCORE_RATIO_EDGES, **filters)}
        filters["score_ranges"] = bands
    totals = db.overview_totals(**filters)
    scored = totals["scored"]

    by_category = None
    if chosen is not None:
        label = next(f["label"] for f in fields if f["name"] == chosen)
        counts = db.input_value_counts(chosen, CATEGORY_LIMIT, **filters)
        by_category = {"field": chosen, "label": label,
                       "items": [{"value": str(c["value"]), "scored": c["scored"], "flagged": int(c["flagged"])}
                                 for c in counts]}

    if scored:
        histogram = {"bin_edges": SCORE_RATIO_EDGES, "counts": db.score_ratio_histogram(SCORE_RATIO_EDGES, **filters)}
    else:
        histogram = {"bin_edges": [], "counts": []}

    return {
        "dataset": dataset,
        "kpis": {"scored": scored, "flagged": totals["flagged"],
                 "flag_rate": totals["flagged"] / scored if scored else 0.0,
                 "unreviewed_high": totals["unreviewed_high"],
                 "median_latency_ms": db.median_latency(**filters) if scored else 0.0},
        "timeseries": [{"t": f"{b['minute']}:00Z", "scored": b["scored"], "flagged": int(b["flagged"])}
                       for b in db.minute_buckets(TIMESERIES_LIMIT, **filters)],
        "by_category": by_category,
        "category_fields": fields,
        # Each point carries its category so the page can filter the scatter without asking again.
        "scatter": db.latest_points(SCATTER_LIMIT, chosen, **filters),
        "score_histogram": histogram,
        **({"brush_histogram": population} if population is not None else {}),
        "by_risk_level": {"low": totals["low"], "medium": totals["medium"], "high": totals["high"]},
    }


# ----------------------------------------------------------------------------- Assignment 2 metrics
def _model_row(model: dict) -> dict[str, Any]:
    """One catalogue model as the API shows it (metrics are passed on exactly as Assignment 2 logged them)."""
    return {"key": model["key"], "name": model["name"], "family": model["family"], "is_final": bool(model["is_final"]),
            "score_kind": model["score_kind"], "threshold": model.get("threshold"),
            "description": model.get("description", ""),
            "validation": model["metrics"]["validation"], "test": model["metrics"]["test"]}


def model_metrics(dataset: str) -> dict[str, Any]:
    """Every model of one dataset (classifiers, clustering, anomaly and the regressor), final model first.

    The others keep the catalogue order (``sorted`` is stable). Raises ``KeyError`` (404) for an unknown dataset.
    """
    entry = data_pack.dataset(dataset)
    ordered = sorted(entry["models"], key=lambda m: not m["is_final"])
    return {"dataset": dataset, "dataset_name": entry["name"], "models": [_model_row(m) for m in ordered]}


def all_model_metrics() -> dict[str, Any]:
    """The metrics of every dataset (real datasets first), for the F1 heat map of dataset by model."""
    return {"datasets": [model_metrics(entry["key"]) for entry in dataset_views.list_datasets()]}
