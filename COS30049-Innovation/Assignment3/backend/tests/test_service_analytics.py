"""Tests for ``services/analytics.py``: time filters, category choice, the overview and the model metrics."""

from __future__ import annotations

import pytest

from api_support import isolated_db, record  # noqa: F401  (isolated_db is a fixture)
from app import db
from app.services import analytics, data_pack, feature_builder


# ----------------------------------------------------------------------------- helpers
def test_parse_time_filter_accepts_zones_and_converts_to_utc():
    assert analytics.parse_time_filter("from", None) is None
    assert analytics.parse_time_filter("from", "  ") is None
    assert analytics.parse_time_filter("from", "2026-11-12T08:15:30Z") == "2026-11-12T08:15:30Z"
    assert analytics.parse_time_filter("from", "2026-11-12T08:15:30") == "2026-11-12T08:15:30Z"      # no zone: UTC
    assert analytics.parse_time_filter("from", "2026-11-12T18:15:30+10:00") == "2026-11-12T08:15:30Z"
    assert analytics.parse_time_filter("from", "2026-11-12") == "2026-11-12T00:00:00Z"


@pytest.mark.parametrize("bad", ["yesterday", "2026-13-40", "12:00"])
def test_parse_time_filter_rejects_garbage_with_the_parameter_name(bad):
    with pytest.raises(feature_builder.InputError) as error:
        analytics.parse_time_filter("to", bad)
    assert error.value.errors[0]["field"] == "to"


def test_default_category_field_per_dataset():
    defaults = {key: analytics.default_category_field(analytics.category_fields(key))
                for key in ("xente", "sparkov", "banksim", "ulb", "ieee_cis", "baf")}
    assert defaults["xente"] == "ProductCategory"
    assert defaults["sparkov"] == "category" and defaults["banksim"] == "category"
    assert defaults["ulb"] is None and defaults["ieee_cis"] is None
    assert defaults["baf"] == analytics.category_fields("baf")[0]["name"]       # the first category input


# ----------------------------------------------------------------------------- overview
def test_overview_of_an_empty_database_is_zeros_and_empty_lists(isolated_db):
    result = analytics.overview("xente")
    assert result["kpis"] == {"scored": 0, "flagged": 0, "flag_rate": 0.0, "unreviewed_high": 0,
                              "median_latency_ms": 0.0}
    assert result["timeseries"] == [] and result["scatter"] == []
    assert result["score_histogram"] == {"bin_edges": [], "counts": []}
    assert result["by_risk_level"] == {"low": 0, "medium": 0, "high": 0}
    assert result["by_category"] == {"field": "ProductCategory", "label": "Product category", "items": []}


def test_overview_counts_a_hand_made_set(isolated_db):
    rows = [
        # created_at, risk, flagged, score_ratio, latency, status, category, amount
        ("2026-11-12T08:15:05Z", "high", True, 2.5, 10, "new", "airtime", 500.0),
        ("2026-11-12T08:15:40Z", "low", False, 0.05, 20, "new", "airtime", 20.0),
        ("2026-11-12T08:16:10Z", "medium", True, 1.2, 30, "new", "financial_services", -75.0),
        ("2026-11-12T08:16:20Z", "high", True, 12.0, 40, "cleared", "financial_services", 900.0),
    ]
    for created, risk, flagged, ratio, latency, status, category, amount in rows:
        pid = db.insert_prediction(record(created_at=created, risk_level=risk, flagged=flagged, score_ratio=ratio,
                                          latency_ms=latency, inputs={"ProductCategory": category}, amount=amount))
        if status != "new":
            db.update_review(pid, status, "", "2026-11-12T09:00:00Z")
    db.insert_prediction(record(dataset="banksim", model_key="xgboost", created_at="2026-11-12T08:15:10Z"))   # ignored

    result = analytics.overview("xente")
    assert result["kpis"] == {"scored": 4, "flagged": 3, "flag_rate": 0.75, "unreviewed_high": 1,
                              "median_latency_ms": 25.0}
    assert result["timeseries"] == [{"t": "2026-11-12T08:15:00Z", "scored": 2, "flagged": 1},
                                    {"t": "2026-11-12T08:16:00Z", "scored": 2, "flagged": 2}]
    assert result["by_category"]["items"] == [{"value": "airtime", "scored": 2, "flagged": 1},
                                              {"value": "financial_services", "scored": 2, "flagged": 2}]
    assert [p["amount"] for p in result["scatter"]] == [500.0, 20.0, -75.0, 900.0]       # oldest first
    assert {p["risk_level"] for p in result["scatter"]} == {"high", "low", "medium"}
    assert result["by_risk_level"] == {"low": 1, "medium": 1, "high": 2}
    histogram = result["score_histogram"]
    assert len(histogram["bin_edges"]) == len(histogram["counts"]) and sum(histogram["counts"]) == 4
    edges = histogram["bin_edges"]
    assert histogram["counts"][edges.index(0.0)] == 1           # 0.05
    assert histogram["counts"][edges.index(1.0)] == 1           # 1.2 is in [1.0, 1.5)
    assert histogram["counts"][edges.index(2.0)] == 1           # 2.5 is in [2.0, 3.0)
    assert histogram["counts"][-1] == 1                         # 12.0 is above the last edge


def test_overview_filters_by_source_and_time(isolated_db):
    db.insert_prediction(record(created_at="2026-11-12T08:00:00Z", source="form"))
    db.insert_prediction(record(created_at="2026-11-12T09:00:00Z", source="monitor"))
    db.insert_prediction(record(created_at="2026-11-12T10:00:00Z", source="monitor"))
    assert analytics.overview("xente", source="monitor")["kpis"]["scored"] == 2
    assert analytics.overview("xente", time_from="2026-11-12T09:00:00Z")["kpis"]["scored"] == 2   # inclusive
    assert analytics.overview("xente", time_to="2026-11-12T09:00:00Z")["kpis"]["scored"] == 2     # inclusive
    both = analytics.overview("xente", source="monitor", time_from="2026-11-12T09:30:00Z",
                              time_to="2026-11-12T11:00:00Z")
    assert both["kpis"]["scored"] == 1


def test_overview_limits_keep_the_latest(isolated_db, monkeypatch):
    monkeypatch.setattr(analytics, "TIMESERIES_LIMIT", 3)
    monkeypatch.setattr(analytics, "SCATTER_LIMIT", 4)
    for minute in range(6):
        db.insert_prediction(record(created_at=f"2026-11-12T08:0{minute}:30Z"))
    result = analytics.overview("xente")
    assert [p["t"] for p in result["timeseries"]] == ["2026-11-12T08:03:00Z", "2026-11-12T08:04:00Z",
                                                      "2026-11-12T08:05:00Z"]
    assert len(result["scatter"]) == 4 and result["kpis"]["scored"] == 6


def test_overview_skips_results_without_an_amount_or_category(isolated_db):
    db.insert_prediction(record(amount=None, inputs={}))
    result = analytics.overview("xente")
    assert result["scatter"] == [] and result["by_category"]["items"] == []
    assert result["kpis"]["scored"] == 1


def test_overview_category_field_choice_and_errors(isolated_db):
    db.insert_prediction(record(inputs={"ProductCategory": "airtime", "ChannelId": "ChannelId_3"}))
    chosen = analytics.overview("xente", category_field="ChannelId")["by_category"]
    assert chosen["field"] == "ChannelId" and chosen["items"] == [{"value": "ChannelId_3", "scored": 1, "flagged": 1}]
    with pytest.raises(feature_builder.InputError) as bad:
        analytics.overview("xente", category_field="amount")                  # a number, not a category
    assert bad.value.errors[0]["field"] == "category_field"
    with pytest.raises(feature_builder.InputError):
        analytics.overview("ulb", category_field="anything")                  # ulb has no category inputs
    assert analytics.overview("ulb")["by_category"] is None
    assert analytics.overview("ulb")["category_fields"] == []
    with pytest.raises(feature_builder.InputError) as order:
        analytics.overview("xente", time_from="2026-11-13T00:00:00Z", time_to="2026-11-12T00:00:00Z")
    assert order.value.errors[0]["field"] == "from"
    with pytest.raises(KeyError):
        analytics.overview("nope")


def test_overview_only_reads(isolated_db):
    db.insert_prediction(record())
    before = db.list_predictions()
    analytics.overview("xente")
    assert db.list_predictions() == before


# ----------------------------------------------------------------------------- model metrics
def test_model_metrics_puts_the_final_model_first_and_includes_every_model():
    result = analytics.model_metrics("xente")
    entry = data_pack.dataset("xente")
    assert result["models"][0]["key"] == entry["final_model"] and result["models"][0]["is_final"] is True
    assert sorted(m["key"] for m in result["models"]) == sorted(m["key"] for m in entry["models"])
    families = {m["family"] for m in result["models"]}
    assert families == {"classification", "clustering", "anomaly", "regression"}
    regressor = next(m for m in result["models"] if m["family"] == "regression")
    assert regressor["threshold"] is None and "mae_amount" in regressor["test"]


def test_all_model_metrics_covers_every_dataset_real_first():
    result = analytics.all_model_metrics()
    keys = [d["dataset"] for d in result["datasets"]]
    assert sorted(keys) == sorted(data_pack.catalog()["datasets"])
    kinds = [data_pack.dataset(k)["kind"] for k in keys]
    assert kinds == sorted(kinds, key=lambda k: k != "real")
