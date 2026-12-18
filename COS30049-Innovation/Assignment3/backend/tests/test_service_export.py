"""Tests for ``services/export.py``: the injection guard, the column list and paging."""

from __future__ import annotations

import csv
import io

import pytest

from api_support import isolated_db, record  # noqa: F401  (isolated_db is a fixture)
from app import db
from app.services import export


def parse(chunks) -> list[list[str]]:
    """Join the streamed pieces and read them back with ``csv.reader``."""
    return list(csv.reader(io.StringIO("".join(chunks), newline="")))


@pytest.mark.parametrize("text", ["=1+1", "+SUM(A1)", "-2+3", "@cmd", "\tTAB", "\rCR"])
def test_guard_prefixes_formula_starts(text):
    assert export.guard(text) == "'" + text


@pytest.mark.parametrize("text", ["plain", "a=b", "1-2", " =space first", "'quoted", ""])
def test_guard_leaves_other_text_alone(text):
    assert export.guard(text) == text


def test_guard_never_touches_numbers_booleans_or_none():
    assert export.guard(-250.0) == -250.0 and isinstance(export.guard(-250.0), float)
    assert export.guard(-3) == -3
    assert export.guard(True) == "true" and export.guard(False) == "false"
    assert export.guard(None) == ""


def test_describe_factors():
    text = export.describe_factors([{"label": "Amount", "direction": "raised", "delta": 0.62},
                                    {"label": "Hour", "direction": "lowered", "delta": -0.1}])
    assert text == "Amount raised (+0.62); Hour lowered (-0.10)"
    assert export.describe_factors([]) == ""


def test_input_columns_follow_schema_order_and_merge_datasets(isolated_db):
    db.insert_prediction(record(inputs={"hour": 5, "amount": 1.0, "ProductCategory": "x"}))
    db.insert_prediction(record(dataset="banksim", model_key="xgboost", inputs={"amount": 2.0, "merchant": "M1"}))
    xente_only = export.input_columns(dataset="xente")
    assert xente_only == ["amount", "hour", "ProductCategory"]          # the schema's order, not the dict's
    both = export.input_columns()
    assert both[:3] == ["amount", "hour", "ProductCategory"] and both[-1] == "merchant" and len(both) == 4


def test_csv_pages_cover_every_row_exactly_once_newest_first(isolated_db, monkeypatch):
    monkeypatch.setattr(export, "PAGE_SIZE", 2)
    ids = [db.insert_prediction(record(entity_id=f"E{i}", inputs={"amount": float(i)})) for i in range(5)]
    rows = parse(export.csv_chunks(["amount"]))
    header, body = rows[0], rows[1:]
    assert header[-1] == "input_amount"
    assert [int(r[0]) for r in body] == sorted(ids, reverse=True)
    assert len(rows[0]) == len(export.FIXED_COLUMNS) + 1 and all(len(r) == len(header) for r in body)


def test_open_export_names_the_file_and_rejects_an_unknown_dataset(isolated_db):
    name, chunks = export.open_export(dataset="xente")
    assert name.startswith("fraudlens-predictions-xente-") and name.endswith(".csv")
    assert export.open_export()[0].startswith("fraudlens-predictions-all-")
    with pytest.raises(KeyError):
        export.open_export(dataset="nope")
    assert next(iter(chunks)).startswith("id,created_at")
