"""Tests for ``services/history.py`` and the SQL behind it (``db.entity_stats``)."""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from api_support import isolated_db, record  # noqa: F401  (isolated_db is a fixture)
from app import db
from app.services import history

NOW = datetime(2026, 11, 12, 12, 0, 0, tzinfo=timezone.utc)


def save(created_at: str, amount: float | None, **overrides) -> None:
    """Insert one payment of the entity ``ACC`` in the Xente dataset."""
    db.insert_prediction(record(created_at=created_at, amount=amount, entity_id="ACC", **overrides))


def test_no_entity_or_unknown_entity_or_dataset_without_history_gives_none(isolated_db):
    save("2026-11-12T11:00:00Z", 100.0)
    assert history.server_history("xente", None, NOW) is None
    assert history.server_history("xente", "", NOW) is None
    assert history.server_history("xente", "someone-else", NOW) is None
    assert history.server_history("ulb", "ACC", NOW) is None          # ULB has no history features
    assert history.server_history("baf", "ACC", NOW) is None


def test_values_follow_the_assignment_2_definitions(isolated_db):
    save("2026-11-10T12:00:00Z", 600.0)    # two days ago: counts for the mean, outside the 1-day window
    save("2026-11-12T10:00:00Z", 100.0)    # two hours ago
    save("2026-11-12T11:30:00Z", -300.0)   # 30 minutes ago; Xente amounts are signed, history uses the size
    result = history.server_history("xente", "ACC", NOW)
    assert result == {"acct_prev_mean_amt": pytest.approx(1000 / 3), "acct_secs_since_prev": 1800.0,
                      "acct_count_1D": 2.0, "acct_amt_sum_1D": 400.0}


def test_banksim_uses_a_seven_day_window_and_its_own_field_names(isolated_db):
    db.insert_prediction(record(dataset="banksim", model_key="xgboost", entity_id="C1", amount=50.0,
                                created_at="2026-11-06T12:00:00Z"))   # six days ago: inside 7 days
    db.insert_prediction(record(dataset="banksim", model_key="xgboost", entity_id="C1", amount=30.0,
                                created_at="2026-11-04T12:00:00Z"))   # eight days ago: outside
    result = history.server_history("banksim", "C1", NOW)
    assert result == {"cust_prev_mean_amt": 40.0, "cust_secs_since_prev": 6 * 86400.0,
                      "cust_count_7D": 1.0, "cust_amt_sum_7D": 50.0}


def test_history_is_kept_apart_by_dataset_and_ignores_payments_without_amount(isolated_db):
    save("2026-11-12T11:00:00Z", None)                                   # no amount: unusable
    db.insert_prediction(record(dataset="sparkov", model_key="xgboost", entity_id="ACC", amount=70.0))
    assert history.server_history("xente", "ACC", NOW) is None
    save("2026-11-12T11:59:00Z", 20.0)
    assert history.server_history("xente", "ACC", NOW)["acct_count_1D"] == 1.0


def test_a_zero_mean_is_reported_as_missing_and_time_never_goes_negative(isolated_db):
    save("2026-11-12T12:00:05Z", 0.0)       # saved "after" now (clock skew in a test): seconds are clamped
    result = history.server_history("xente", "ACC", NOW)
    assert result["acct_prev_mean_amt"] is None and result["acct_secs_since_prev"] == 0.0
    assert result["acct_count_1D"] == 1.0
