"""Tests for ``services/factors.py``: ranking rules and the swap-to-typical method on a small dataset."""

from __future__ import annotations

import numpy as np
import pytest

from app.services import data_pack, factors, feature_builder, model_registry

NAMES = ["a", "b", "c", "d", "e"]
LABELS = {n: n.upper() for n in NAMES}


def test_rank_sorts_by_absolute_delta_keeps_three_and_drops_noise():
    # real score 0.5; deltas = 0.5 - copy score = [0.0, -1e-7, 0.4, -0.45, 0.2]
    moved = np.array([0.5, 0.5000001, 0.1, 0.95, 0.3])
    result = factors._rank(moved, NAMES, LABELS, 0.5)
    assert [f["field"] for f in result] == ["d", "c", "e"]
    assert [f["direction"] for f in result] == ["lowered", "raised", "raised"]
    assert result[0]["delta"] == pytest.approx(-0.45) and result[0]["label"] == "D"


def test_rank_returns_nothing_when_no_input_moves_the_score():
    assert factors._rank(np.array([0.3, 0.3, 0.3]), NAMES[:3], LABELS, 0.3) == []


def test_swapping_every_input_to_typical_removes_all_factors():
    # A payment equal to the typical row has no input that differs, so there is nothing to explain.
    typical = factors._typical_inputs("banksim")
    fields = {k: v for k, v in typical.items() if v is not None}
    tables = feature_builder.build_tables("banksim", fields)
    entry = next(m for m in data_pack.dataset("banksim")["models"] if m["key"] == "xgboost")
    score = float(model_registry.score("banksim", "xgboost", tables)[0])
    inputs = feature_builder.inputs_from_tables("banksim", tables)
    result = factors.top_factors("banksim", entry, score=score, tables=tables, fields=fields, base=None,
                                 history=None, history_source="none", inputs=inputs)
    assert result == []


def test_factor_delta_is_real_score_minus_swapped_score():
    fields = {"amount": 9000.0, "weekday": 3, "age": "3", "gender": "M", "merchant": "M348934600",
              "category": "es_transportation"}
    tables = feature_builder.build_tables("banksim", fields)
    entry = next(m for m in data_pack.dataset("banksim")["models"] if m["key"] == "xgboost")
    score = float(model_registry.score("banksim", "xgboost", tables)[0])
    inputs = feature_builder.inputs_from_tables("banksim", tables)
    result = factors.top_factors("banksim", entry, score=score, tables=tables, fields=fields, base=None,
                                 history=None, history_source="none", inputs=inputs)
    assert result, "an unusually large amount should move the score"
    top = result[0]
    typical = factors._typical_inputs("banksim")
    swapped = feature_builder.build_tables("banksim", {**fields, top["field"]: typical[top["field"]]})
    assert top["delta"] == pytest.approx(score - float(model_registry.score("banksim", "xgboost", swapped)[0]))
    assert top["label"] == next(f["label"] for f in data_pack.schema("banksim")["fields"]
                                if f["name"] == top["field"])
