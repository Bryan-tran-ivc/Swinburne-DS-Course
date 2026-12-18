"""Tests for the vectorised batch path (``scoring.score_batch``) and the helpers it relies on.

The main promise: scoring a list of payments together gives exactly what scoring them one by one with
``score_payment`` gives, on a fresh database, field by field (floats within 1e-9). The clock is frozen so that
"seconds since the previous payment" is the same in both runs.

Only ``xente``, ``banksim`` and ``ulb`` are used (small models; the whole test suite must not load every model).
"""

from __future__ import annotations

import math
import time
from datetime import datetime, timezone

import pytest

from api_support import BANKSIM, ULB, XENTE, isolated_db, new_schema, record  # noqa: F401  (isolated_db is a fixture)
from app import db
from app.main import TAGS_METADATA, app
from app.services import batch, data_pack, factors, feature_builder, history, model_registry, scoring
from app.services.scoring import PaymentRequest

NOW = datetime(2026, 11, 10, 12, 0, 0, tzinfo=timezone.utc)
BATCH_ID = "b-equivalence"
IGNORED = {"id", "latency_ms"}      # the id differs by database; latency is measured, not computed from the input

XENTE_HISTORY = {"acct_prev_mean_amt": 4000.0, "acct_secs_since_prev": 90.0, "acct_count_1D": 2,
                 "acct_amt_sum_1D": 8000.0}


@pytest.fixture()
def frozen_clock(monkeypatch):
    """Make every score see the same 'now' so two runs can be compared exactly."""
    monkeypatch.setattr(scoring, "_now", lambda: NOW)


def mixed_requests(dataset: str) -> list[PaymentRequest]:
    """A file's worth of different payments: typed, sample-based (changed or not), repeated entities, history."""
    if dataset == "xente":
        typed = XENTE
        return [
            PaymentRequest(typed, entity_id="A"),                                        # first of A
            PaymentRequest({**typed, "amount": 120000}, entity_id="B"),
            PaymentRequest({}, base_sample_id=3, entity_id="A"),                         # sample, nothing changed
            PaymentRequest({"amount": 900000}, base_sample_id=4),                        # sample, amount changed
            PaymentRequest({"hour": 3}, base_sample_id=5, entity_id="B"),                # sample, other field
            PaymentRequest({**typed, "amount": -25000, **XENTE_HISTORY}, entity_id="A"),   # history provided
            PaymentRequest({**typed, "hour": 2, "weekday": 6}),                          # no entity at all
            PaymentRequest({**typed, "amount": 33000}, entity_id="A"),                   # A again, after four rows
            PaymentRequest({}, base_sample_id=7),
            PaymentRequest({**typed, "amount": 5000, "value": 6000}, entity_id="C"),
            PaymentRequest({**typed, "amount": 70}, entity_id="B"),
        ]
    if dataset == "banksim":
        return [
            PaymentRequest(BANKSIM, entity_id="C1"),
            PaymentRequest({**BANKSIM, "amount": 980.5}, entity_id="C2"),
            PaymentRequest({}, base_sample_id=2, entity_id="C1"),
            PaymentRequest({"amount": 5000}, base_sample_id=6),
            PaymentRequest({**BANKSIM, "amount": 12.0}, entity_id="C1"),
            PaymentRequest({**BANKSIM, "cust_prev_mean_amt": 40.0, "cust_secs_since_prev": 3600.0,
                            "cust_count_7D": 3, "cust_amt_sum_7D": 120.0}, entity_id="C2"),
            PaymentRequest({**BANKSIM, "weekday": 6}),
            PaymentRequest({**BANKSIM, "amount": 300.25}, entity_id="C2"),
        ]
    return [                                                                              # ulb: no history features
        PaymentRequest(ULB, entity_id="U1"),
        PaymentRequest({**ULB, "amount": 1500.0}),
        PaymentRequest({}, base_sample_id=4),
        PaymentRequest({"amount": 5.0}, base_sample_id=8, entity_id="U1"),
        PaymentRequest({**ULB, "hour": 2.5}, entity_id="U1"),
    ]


def seed_history(dataset: str) -> None:
    """Earlier saved payments of entities used by ``mixed_requests`` (so the database part of history is tested)."""
    entities = {"xente": ("A", 250.0), "banksim": ("C1", 31.5), "ulb": ("U1", 10.0)}
    entity, amount = entities[dataset]
    db.insert_prediction(record(dataset=dataset, entity_id=entity, amount=amount,
                                created_at="2026-11-10T11:00:00Z"))
    db.insert_prediction(record(dataset=dataset, entity_id=entity, amount=amount * 3,
                                created_at="2026-11-08T11:00:00Z"))


def assert_same(expected, actual, path: str = "") -> None:
    """Recursively equal; floats within 1e-9 (NaN equals NaN); everything else exactly equal."""
    if isinstance(expected, dict) and isinstance(actual, dict):
        assert list(expected) == list(actual), f"{path}: keys or key order differ"
        for key in expected:
            if path or key not in IGNORED:      # the ignored keys only exist at the top of a Prediction
                assert_same(expected[key], actual[key], f"{path}/{key}")
    elif isinstance(expected, list) and isinstance(actual, list):
        assert len(expected) == len(actual), f"{path}: lengths differ"
        for i, (e, a) in enumerate(zip(expected, actual)):
            assert_same(e, a, f"{path}[{i}]")
    elif (isinstance(expected, float) or isinstance(actual, float)) and not isinstance(expected, bool):
        assert expected is not None and actual is not None, f"{path}: {expected!r} != {actual!r}"
        both_nan = math.isnan(expected) and math.isnan(actual)
        assert both_nan or abs(expected - actual) <= 1e-9, f"{path}: {expected!r} != {actual!r}"
    else:
        assert expected == actual and type(expected) is type(actual), f"{path}: {expected!r} != {actual!r}"


def run_both(tmp_path, monkeypatch, dataset: str, model: str | None) -> tuple[list[dict], list[dict]]:
    """Score the mixed file one by one (database 1) and as a batch (database 2); return both result lists."""
    requests = mixed_requests(dataset)
    monkeypatch.setattr(db, "_schema", new_schema("one_by_one"))
    seed_history(dataset)
    one_by_one = [scoring.score_payment(dataset, r.fields, model=model, base_sample_id=r.base_sample_id,
                                        entity_id=r.entity_id, source="batch", batch_id=BATCH_ID) for r in requests]
    monkeypatch.setattr(db, "_schema", new_schema("batch"))
    seed_history(dataset)
    together = scoring.score_batch(dataset, requests, model=model, source="batch", batch_id=BATCH_ID)
    return one_by_one, together


# ----------------------------------------------------------------------------- equivalence
@pytest.mark.parametrize("dataset, model", [("xente", None), ("banksim", None), ("ulb", None),
                                            ("banksim", "kmeans"), ("xente", "xgboost")])
def test_batch_equals_scoring_the_rows_one_by_one(tmp_path, monkeypatch, frozen_clock, dataset, model):
    one_by_one, together = run_both(tmp_path, monkeypatch, dataset, model)
    assert len(together) == len(one_by_one) == len(mixed_requests(dataset))
    for number, (expected, actual) in enumerate(zip(one_by_one, together), start=1):
        try:
            assert_same(expected, actual)
        except AssertionError as error:
            raise AssertionError(f"row {number}: {error}") from None


def test_the_mixed_xente_file_really_exercises_every_history_source(tmp_path, monkeypatch, frozen_clock):
    """Guard for the test above: it must contain rows of each history source, factors and an actual label."""
    _, together = run_both(tmp_path, monkeypatch, "xente", None)
    assert {p["history_source"] for p in together} >= {"provided", "server", "sample", "none"}
    assert any(p["factors"] for p in together) and any(p["actual_label"] for p in together)
    assert any(p["actual_label"] is None for p in together)


def test_a_repeated_entity_sees_the_earlier_rows_of_the_same_batch(isolated_db, frozen_clock):
    rows = [PaymentRequest({**XENTE, "amount": 1000}, entity_id="R"),
            PaymentRequest({**XENTE, "amount": 3000}, entity_id="R"),
            PaymentRequest({**XENTE, "amount": 500}, entity_id="R")]
    first, second, third = scoring.score_batch("xente", rows, batch_id="b-repeat")
    assert first["history_source"] == "none" and second["history_source"] == "server"
    assert second["inputs"]["acct_prev_mean_amt"] == 1000 and second["inputs"]["acct_count_1D"] == 1
    assert third["inputs"]["acct_prev_mean_amt"] == 2000 and third["inputs"]["acct_amt_sum_1D"] == 4000


def test_batch_rows_are_saved_in_file_order_with_one_batch_id(isolated_db, frozen_clock):
    results = scoring.score_batch("ulb", mixed_requests("ulb"), batch_id="b-order")
    records, total = db.list_predictions(batch_id="b-order", sort="created_at", order="asc", page_size=100)
    assert total == len(results) and [r["id"] for r in results] == sorted(r["id"] for r in results)
    assert {r["source"] for r in records} == {"batch"}
    assert [r["created_at"] for r in records] == ["2026-11-10T12:00:00Z"] * total      # one shared time


# ----------------------------------------------------------------------------- errors and all-or-nothing
def test_an_invalid_payment_is_reported_with_its_row_and_nothing_is_saved(isolated_db):
    rows = [PaymentRequest(XENTE), PaymentRequest({**XENTE, "hour": 30})]
    with pytest.raises(feature_builder.InputError) as caught:
        scoring.score_batch("xente", rows, batch_id="b-bad")
    assert [(e["row"], e["field"]) for e in caught.value.errors] == [(2, "hour")]
    assert db.list_predictions()[1] == 0


def test_an_unknown_sample_is_a_key_error_and_nothing_is_saved(isolated_db):
    with pytest.raises(KeyError):
        scoring.score_batch("xente", [PaymentRequest(XENTE), PaymentRequest({}, base_sample_id=999)], batch_id="b-x")
    assert db.list_predictions()[1] == 0


def test_a_model_failure_saves_nothing(isolated_db, monkeypatch):
    def broken(*args, **kwargs):
        raise model_registry.ModelUnavailable("broken checkpoint")

    monkeypatch.setattr(model_registry, "score", broken)
    content = ("amount,hour,weekday,ProviderId,ProductId,ProductCategory,ChannelId,PricingStrategy\n"
               + "500000,14,2,ProviderId_3,ProductId_15,financial_services,ChannelId_3,2\n" * 3).encode()
    with pytest.raises(model_registry.ModelUnavailable):
        batch.run_batch("xente", None, content)
    assert db.list_predictions()[1] == 0


def test_a_database_failure_while_saving_rolls_everything_back(isolated_db):
    good, bad = record(batch_id="b-tx"), record(batch_id="b-tx")
    del bad["flagged"]                                   # the second row cannot be saved
    with pytest.raises(KeyError):
        db.insert_predictions([good, bad])
    assert db.list_predictions()[1] == 0


# ----------------------------------------------------------------------------- the building blocks
def test_bulk_insert_returns_ids_in_order_and_batch_records_reads_them_back(isolated_db):
    ids = db.insert_predictions([record(batch_id="b-1", score=0.1 * i) for i in range(1, 4)])
    assert ids == sorted(ids) and len(set(ids)) == 3
    assert [r["id"] for r in db.batch_records("b-1")] == ids
    assert db.batch_records("b-none") == []
    assert db.insert_predictions([]) == []


def test_entity_stats_many_matches_entity_stats(isolated_db):
    db.insert_prediction(record(entity_id="E1", amount=10.0, created_at="2026-11-10T08:00:00Z"))
    db.insert_prediction(record(entity_id="E1", amount=-30.0, created_at="2026-11-01T08:00:00Z"))
    db.insert_prediction(record(entity_id="E2", amount=None))
    db.insert_prediction(record(entity_id="E1", dataset="banksim", amount=99.0))
    window_start = "2026-11-09T12:00:00Z"
    many = db.entity_stats_many("xente", ["E1", "E2", "E3", "E1"], window_start)
    assert set(many) == {"E1", "E2", "E3"}
    for entity in many:
        assert many[entity] == db.entity_stats("xente", entity, window_start)


def test_running_history_matches_the_history_of_rows_that_were_really_saved(isolated_db):
    db.insert_prediction(record(entity_id="E1", amount=200.0, created_at="2026-11-10T09:00:00Z"))
    running = history.RunningHistory("xente", ["E1", "E2"], NOW)
    assert running.history_for("E2") is None
    running.record("E1", -50.0)                                  # signed amounts count by size, like the SQL
    running.record("E1", None)                                   # no amount: ignored
    db.insert_prediction(record(entity_id="E1", amount=-50.0, created_at=NOW.strftime(db.TIME_FORMAT)))
    assert running.history_for("E1") == history.server_history("xente", "E1", NOW)
    assert history.server_history("xente", "E1", NOW)["acct_secs_since_prev"] == 0.0


def test_factors_in_small_chunks_equal_factors_one_payment_at_a_time(monkeypatch):
    entry = next(m for m in data_pack.dataset("banksim")["models"] if m["key"] == "xgboost")
    requests = []
    for r in mixed_requests("banksim")[:6]:
        base = data_pack.sample("banksim", r.base_sample_id) if r.base_sample_id else None
        fields = {k: v for k, v in r.fields.items() if v is not None}
        tables = feature_builder.build_tables("banksim", fields, base=base)
        score = float(model_registry.score("banksim", "xgboost", tables)[0])
        requests.append(factors.FactorRequest(score, fields, base, None, "none",
                                              feature_builder.inputs_from_tables("banksim", tables), tables))
    alone = [factors.top_factors_many("banksim", entry, [request])[0] for request in requests]
    monkeypatch.setattr(factors, "CHUNK_COPIES", 5)              # several payments per call, several calls
    together = factors.top_factors_many("banksim", entry, requests)
    assert_same(alone, together)
    assert any(alone)


def test_chunks_respect_the_limit_and_keep_oversized_items(monkeypatch):
    assert factors._chunks([]) == []
    monkeypatch.setattr(factors, "CHUNK_COPIES", 10)
    assert factors._chunks([4, 4, 4, 4, 20, 1]) == [[0, 1], [2, 3], [4], [5]]


# ----------------------------------------------------------------------------- replay accessor and API tags
def test_replay_view_is_the_cached_tuple_and_replay_still_copies():
    view = data_pack.replay_view("ulb")
    assert view is data_pack.replay_view("ulb") and isinstance(view, tuple)
    copy_a, copy_b = data_pack.replay("ulb"), data_pack.replay("ulb")
    assert copy_a == list(view) and copy_a[0] is not copy_b[0] and copy_a[0] is not view[0]


def test_warm_replay_view_is_near_instant():
    data_pack.replay_view("xente")                               # first call reads the file
    started = time.perf_counter()
    for _ in range(100):
        data_pack.replay_view("xente")
    assert time.perf_counter() - started < 0.1


def test_every_tag_used_by_a_router_is_described():
    operations = [op for path in app.openapi()["paths"].values() for op in path.values()]
    used = {tag for op in operations for tag in op.get("tags", [])}
    described = {tag["name"]: tag["description"] for tag in TAGS_METADATA}
    assert used and used <= set(described)
    assert all(text.strip() for text in described.values())


# ----------------------------------------------------------------------------- speed guard
def test_a_300_row_xente_batch_is_fast(isolated_db):
    """One-by-one scoring needs about 0.18 s per row (55 s for 300 rows); the batch path takes a few seconds.

    The bound is very generous (20 s) so a slow machine does not make the test flaky; it still fails if the
    batch path ever goes back to one model call per row.
    """
    rows = [PaymentRequest({**XENTE, "amount": 1000 + 37 * i, "hour": i % 24}, entity_id=f"P{i % 40}")
            for i in range(300)]
    scoring.score_batch("xente", rows[:3], batch_id="b-warm-up")        # load the models first (not timed)
    started = time.perf_counter()
    results = scoring.score_batch("xente", rows, batch_id="b-speed")
    elapsed = time.perf_counter() - started
    assert len(results) == 300
    assert elapsed < 20, f"300 rows took {elapsed:.1f} s"
