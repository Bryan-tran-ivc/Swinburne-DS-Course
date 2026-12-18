"""One IEEE-CIS test (its models are the largest; every other test uses a small dataset)."""

from __future__ import annotations

import pytest

from api_support import client, score_payment  # noqa: F401  (client is a fixture)
from app.services import data_pack, factors, feature_builder, model_registry


def test_ieee_sample_is_scored_with_column_factors(client):
    prediction = score_payment(client, "ieee_cis", {}, base_sample_id=1)
    try:
        assert prediction["model"]["key"] == "boosted_blend" and prediction["inputs"] == {}
        sample = data_pack.sample("ieee_cis", 1)
        expected = float(model_registry.score("ieee_cis", "boosted_blend",
                                              feature_builder.build_tables("ieee_cis", {}, base=sample))[0])
        assert prediction["score"] == pytest.approx(expected, abs=1e-9)
        assert prediction["actual_label"] == sample["label"] and prediction["history_source"] == "none"
        found = prediction["factors"]
        assert len(found) <= 3
        assert [abs(f["delta"]) for f in found] == sorted((abs(f["delta"]) for f in found), reverse=True)
        for factor in found:
            assert factor["field"] and (factor["label"].startswith("input ") or factor["label"] in
                                        factors._COLUMN_NAMES.values())
        assert "earlier payments" not in prediction["explanation"]["text"]  # IEEE-CIS has no history
        assert prediction["extras"].keys() <= {"cluster"}
        assert prediction["latency_ms"] < 5000
    finally:
        model_registry.unload_all()  # the IEEE-CIS blend is the biggest model set; free it for the other tests


def test_ieee_amount_is_stored_for_charts(client):
    prediction = score_payment(client, "ieee_cis", {}, base_sample_id=2, model="xgboost")
    try:
        assert prediction["model"]["key"] == "xgboost"
        from app import db
        assert db.get_prediction(prediction["id"])["amount"] is not None
    finally:
        model_registry.unload_all()
