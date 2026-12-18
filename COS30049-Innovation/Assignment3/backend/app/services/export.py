"""CSV export of saved predictions (``GET /api/predictions/export``).

The export writes one row per saved prediction, newest first, in pages so a large table never has to fit in
memory. Two details matter:

* **Column list first.** A CSV needs its header before the first row, but the inputs differ between datasets
  (``amount`` and ``hour`` for Xente, ``V1`` to ``V28`` for ULB ...). ``db.export_input_keys`` asks which inputs
  occur in the matching rows, and each becomes an ``input_<name>`` column.
* **Formula injection guard.** Spreadsheet programs run a cell that starts with ``=``, ``+``, ``-`` or ``@`` as a
  formula, and an analyst's note or an uploaded category could be crafted to exploit that. Every *text* cell that
  starts with one of those characters (or a tab or carriage return) gets a leading apostrophe, which the
  spreadsheet shows as plain text. Numbers are written as numbers and are never changed, so a negative amount
  stays ``-250.0``.
"""

from __future__ import annotations

import csv
import io
from datetime import datetime, timezone
from typing import Any, Iterator

from app import db
from app.services import analytics, data_pack, dataset_views, scoring

PAGE_SIZE = 500                                   # rows read from the database per step
FORMULA_STARTS = ("=", "+", "-", "@", "\t", "\r")

# Fixed columns, in order. Text columns are guarded; the others are numbers or booleans.
FIXED_COLUMNS = ("id", "created_at", "source", "dataset", "model_key", "model_name", "score", "threshold",
                 "score_ratio", "flagged", "risk_level", "top_factors", "explanation", "review_status", "note",
                 "reviewed_at", "entity_id", "batch_id", "actual_label")
INPUT_PREFIX = "input_"


def guard(value: Any) -> Any:
    """Make a text cell safe to open in a spreadsheet; numbers, booleans and empty values are returned as they are.

    ``None`` becomes an empty cell and a boolean becomes ``true`` or ``false``. A string that starts with a
    formula character gets a leading apostrophe.
    """
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return value
    text = str(value)
    return "'" + text if text.startswith(FORMULA_STARTS) else text


def describe_factors(factors: list[dict]) -> str:
    """The top factors as one line of text: ``Amount raised (+0.62); Hour lowered (-0.10)``."""
    return "; ".join(f"{f['label']} {f['direction']} ({f['delta']:+.2f})" for f in factors)


def input_columns(**filters: Any) -> list[str]:
    """Input names for the ``input_<name>`` columns: each dataset's schema order, real datasets first.

    Only inputs that occur in the matching rows are listed. Names that a schema does not know (should not
    happen) come last in alphabetical order.
    """
    present: dict[str, set[str]] = {}
    for dataset, name in db.export_input_keys(**filters):
        present.setdefault(dataset, set()).add(name)
    ordered: list[str] = []
    for entry in dataset_views.list_datasets():
        names = present.pop(entry["key"], set())
        for field in data_pack.schema(entry["key"])["fields"]:
            if field["name"] in names and field["name"] not in ordered:
                ordered.append(field["name"])
                names.discard(field["name"])
        ordered += [n for n in sorted(names) if n not in ordered]
    for names in present.values():              # a dataset that is no longer in the catalogue
        ordered += [n for n in sorted(names) if n not in ordered]
    return ordered


def _row(prediction: dict, inputs: list[str]) -> list[Any]:
    """One CSV row (a presented Prediction) in column order, with text cells guarded."""
    review = prediction["review"]
    cells = [
        prediction["id"], prediction["created_at"], prediction["source"], prediction["dataset"],
        prediction["model"]["key"], prediction["model"]["name"], prediction["score"], prediction["threshold"],
        prediction["score_ratio"], prediction["flagged"], prediction["risk_level"],
        describe_factors(prediction["factors"]), prediction["explanation"]["text"], review["status"],
        review["note"], review["reviewed_at"], prediction["entity_id"], prediction["batch_id"],
        prediction["actual_label"],
    ]
    cells += [prediction["inputs"].get(name) for name in inputs]
    return [guard(c) for c in cells]


def csv_chunks(inputs: list[str], **filters: Any) -> Iterator[str]:
    """Yield the CSV text in pieces: the header, then one piece per page of ``PAGE_SIZE`` predictions."""
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(list(FIXED_COLUMNS) + [INPUT_PREFIX + name for name in inputs])
    yield buffer.getvalue()

    before_id: int | None = None
    while True:
        records = db.export_page(before_id, PAGE_SIZE, **filters)
        if not records:
            return
        buffer.seek(0)
        buffer.truncate()
        for record in records:
            writer.writerow(_row(scoring.present(record), inputs))
        yield buffer.getvalue()
        before_id = records[-1]["id"]


def open_export(*, dataset: str | None = None, risk_level: str | None = None, status: str | None = None,
                flagged: bool | None = None, source: str | None = None, batch_id: str | None = None,
                q: str | None = None, time_from: str | None = None, time_to: str | None = None,
                category_field: str | None = None, category_value: str | None = None,
                score_bins: str | None = None, prediction_id: int | None = None, utc_slot: int | None = None,
                min_ratio: float | None = None) -> tuple[str, Iterator[str]]:
    """Prepare an export: return the download file name and the iterator that produces the CSV text.

    Everything that can fail (an unknown dataset gives a 404) happens here, before the response starts, so the
    caller can still answer with a normal JSON error. The time range and category filter follow the same rules as
    ``GET /api/predictions`` (``analytics.list_filters``): an unknown dataset is a 404, a bad range or category
    filter a 422.
    """
    extra = analytics.list_filters(dataset, time_from, time_to, category_field, category_value)
    filters = {"dataset": dataset, "risk_level": risk_level, "status": status, "flagged": flagged,
               "source": source, "batch_id": batch_id, "q": q, "prediction_id": prediction_id,
               "score_ranges": analytics.score_ranges(score_bins, dataset), "utc_slot": utc_slot, "min_ratio": min_ratio, **extra}
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    filename = f"fraudlens-predictions-{dataset or 'all'}-{stamp}.csv"
    return filename, csv_chunks(input_columns(**filters), **filters)
