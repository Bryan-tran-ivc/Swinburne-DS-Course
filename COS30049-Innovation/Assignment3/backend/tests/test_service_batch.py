"""Tests for ``services/batch.py``: reading the file, validating rows, error limits and clean-up on failure.

None of these tests loads a model: validation never scores, and the failure test replaces the scoring function.
"""

from __future__ import annotations

import pytest

from api_support import isolated_db, record  # noqa: F401  (isolated_db is a fixture)
from app import db
from app.errors import ApiError
from app.services import batch, feature_builder, model_registry

HEADER = "amount,hour,weekday,ProviderId,ProductId,ProductCategory,ChannelId,PricingStrategy"
GOOD = "500000,14,2,ProviderId_3,ProductId_15,financial_services,ChannelId_3,2"


def csv_of(*lines: str, header: str = HEADER) -> bytes:
    """Join lines into UTF-8 CSV bytes."""
    return ("\n".join([header, *lines]) + "\n").encode("utf-8")


def error_of(call) -> ApiError:
    """Run ``call`` and return the ``ApiError`` it raises."""
    with pytest.raises(ApiError) as caught:
        call()
    return caught.value


# ----------------------------------------------------------------------------- reading
def test_read_csv_returns_header_and_rows_and_ignores_blank_lines_and_bom():
    header, rows = batch.read_csv(b"\xef\xbb\xbf" + b"amount,hour\r\n\r\n12,3\r\n,\r\n \r\n4,5\r\n", "ulb")
    assert header == ["amount", "hour"]
    assert rows == [["12", "3"], ["4", "5"]]                    # blank, "," and whitespace-only lines are skipped


def test_read_csv_rejects_empty_and_header_only_files():
    for content in (b"", b"   \n\n", b"\xef\xbb\xbf"):
        error = error_of(lambda c=content: batch.read_csv(c, "xente"))
        assert (error.status, error.code) == (400, "bad_request")
    header_only = error_of(lambda: batch.read_csv((HEADER + "\n").encode(), "xente"))
    assert header_only.status == 400 and "no data rows" in header_only.message


def test_read_csv_rejects_bad_encoding_and_bad_headers():
    assert error_of(lambda: batch.read_csv(b"amount,hour\n\xff\xfe,1\n", "xente")).status == 400
    assert error_of(lambda: batch.read_csv(b"amount,,hour\n1,2,3\n", "xente")).status == 400            # unnamed
    assert error_of(lambda: batch.read_csv(b"amount,amount\n1,2\n", "xente")).status == 400             # repeated


def test_read_csv_unknown_columns_are_a_422_listing_each_one():
    error = error_of(lambda: batch.read_csv(b"amount,colour,size\n1,red,2\n", "xente"))
    assert error.status == 422 and error.code == "validation_error"
    assert [f["field"] for f in error.fields] == ["colour", "size"]
    assert "Allowed columns" in error.message
    # entity_id and base_sample_id are always allowed
    batch.read_csv(b"entity_id,base_sample_id\nA,1\n", "xente")


def test_read_csv_size_and_row_limits_are_413():
    big = error_of(lambda: batch.read_csv(b"x" * (batch.MAX_BYTES + 1), "xente"))
    assert (big.status, big.code) == (413, "file_too_large")
    at_limit = csv_of(*["1"] * batch.MAX_ROWS, header="amount")
    assert len(batch.read_csv(at_limit, "xente")[1]) == batch.MAX_ROWS
    over = error_of(lambda: batch.read_csv(csv_of(*["1"] * (batch.MAX_ROWS + 1), header="amount"), "xente"))
    assert (over.status, over.code) == (413, "file_too_large") and "2,001" in over.message


# ----------------------------------------------------------------------------- validating
def validate(content: bytes, dataset: str = "xente") -> list[batch.ParsedRow]:
    """Read and validate a file the way ``run_batch`` does, without scoring."""
    header, rows = batch.read_csv(content, dataset)
    return batch.validate_rows(dataset, header, rows)


def test_valid_rows_are_parsed_to_typed_fields():
    [row] = validate(csv_of(GOOD))
    assert row.number == 1 and row.entity_id is None and row.base_sample_id is None
    assert row.fields["amount"] == 500000.0 and row.fields["hour"] == 14 and row.fields["PricingStrategy"] == "2"


def test_entity_and_base_sample_columns():
    rows = validate(csv_of("ACC-1,3", header="entity_id,base_sample_id"))
    assert rows[0].entity_id == "ACC-1" and rows[0].base_sample_id == 3 and rows[0].fields == {}


def test_errors_carry_row_numbers_starting_at_one_and_are_all_reported():
    content = csv_of(GOOD,
                     GOOD.replace("14", "30", 1),                                      # row 2: hour 30
                     GOOD,
                     "abc,14,2,ProviderId_3,ProductId_15,financial_services,ChannelId_3,2",   # row 4: amount text
                     "500000,14,2,Nope,ProductId_15,financial_services,ChannelId_3,2")        # row 5: bad category
    error = error_of(lambda: validate(content))
    assert (error.status, error.code) == (422, "validation_error")
    problems = {(r["row"], r["field"]) for r in error.rows}
    assert problems == {(2, "hour"), (4, "amount"), (5, "ProviderId")}
    assert [r["row"] for r in error.rows] == sorted(r["row"] for r in error.rows)
    assert all(r["message"] for r in error.rows)
    assert "problem" in error.message and "Nothing was scored" in error.message


def test_missing_required_fields_are_reported_per_row_unless_a_sample_is_the_base():
    error = error_of(lambda: validate(csv_of("1,,,,,,,", header=HEADER)))
    assert {r["field"] for r in error.rows} >= {"hour", "weekday", "ProviderId"}
    assert all(r["row"] == 1 for r in error.rows)
    # With a base sample the same empty cells are fine (only the amount changes).
    [row] = validate(csv_of("1000,2", header="amount,base_sample_id"))
    assert row.base_sample_id == 2 and row.fields == {"amount": 1000.0}


def test_bad_base_sample_ids_and_long_entity_ids():
    for bad in ("abc", "1.5", "0", "-1", "9999", "nan", "inf"):
        error = error_of(lambda b=bad: validate(csv_of(f"{b}", header="base_sample_id")))
        assert [r["field"] for r in error.rows] == ["base_sample_id"], bad          # and no "required" noise
    error = error_of(lambda: validate(csv_of("x" * 101 + ",1", header="entity_id,base_sample_id")))
    assert [r["field"] for r in error.rows] == ["entity_id"]
    [row] = validate(csv_of("2.0", header="base_sample_id"))                          # a whole float is fine
    assert row.base_sample_id == 2


def test_ieee_cis_rows_need_a_base_sample():
    error = error_of(lambda: validate(csv_of("A", header="entity_id"), "ieee_cis"))
    assert error.rows[0]["field"] == "base_sample_id" and error.rows[0]["row"] == 1
    assert validate(csv_of("1", header="base_sample_id"), "ieee_cis")[0].base_sample_id == 1


def test_row_with_more_cells_than_the_header_is_an_error():
    error = error_of(lambda: validate(csv_of(GOOD + ",extra")))
    assert error.rows[0]["field"] == "(row)"


def test_error_list_is_capped_at_200_but_the_message_gives_the_total():
    bad = GOOD.replace(",14,", ",99,")
    error = error_of(lambda: validate(csv_of(*[bad] * 250)))
    assert len(error.rows) == batch.MAX_LISTED_ERRORS == 200
    assert "250 problems in 250 rows" in error.message and "first 200" in error.message
    assert error.rows[0]["row"] == 1 and error.rows[-1]["row"] == 200
    single = error_of(lambda: validate(csv_of(bad)))
    assert "1 problem in 1 row." in single.message


# ----------------------------------------------------------------------------- batch ids and failure clean-up
def test_new_batch_id_is_unique_within_one_second(isolated_db, monkeypatch):
    class FrozenClock(batch.datetime):
        """Both ids are made in the same second, however slow the insert in between is."""

        @classmethod
        def now(cls, tz=None):
            return batch.datetime(2026, 11, 12, 8, 15, 30, tzinfo=tz)

    monkeypatch.setattr(batch, "datetime", FrozenClock)
    first = batch.new_batch_id()
    assert first.startswith("b-") and len(first) == len("b-20261112-081530")
    db.insert_prediction(record(batch_id=first))
    second = batch.new_batch_id()
    assert second == first + "-2"


def test_a_failure_while_scoring_leaves_no_rows_and_removes_any_that_were_saved(isolated_db, monkeypatch):
    """The scorer saves rows (as a half-finished batch would) and then fails: run_batch must clean them up.

    Changed from the per-row version of this test: the batch is now scored by one ``score_batch`` call, which
    normally saves nothing before it has finished; the fake saves two rows first to prove the safety net works.
    """
    calls = []

    def fake_score_batch(dataset, payments, **kwargs):
        """Save two rows like the real function would, then fail as a broken model file would."""
        calls.append(kwargs["batch_id"])
        for _ in range(2):
            db.insert_prediction(record(source="batch", batch_id=kwargs["batch_id"]))
        raise model_registry.ModelUnavailable("broken checkpoint")

    monkeypatch.setattr(batch.scoring, "score_batch", fake_score_batch)
    with pytest.raises(model_registry.ModelUnavailable):
        batch.run_batch("xente", None, csv_of(GOOD, GOOD, GOOD, GOOD))
    assert len(calls) == 1                                    # the whole file goes to the scorer in one call
    assert db.list_predictions()[1] == 0                      # the two saved rows were removed again


def test_invalid_file_never_calls_the_scorer(isolated_db, monkeypatch):
    monkeypatch.setattr(batch.scoring, "score_batch", lambda *a, **k: pytest.fail("scored an invalid batch"))
    with pytest.raises(ApiError):
        batch.run_batch("xente", None, csv_of(GOOD, GOOD.replace("14", "30", 1)))
    assert db.list_predictions()[1] == 0


def test_unknown_dataset_and_model_are_checked_before_the_file():
    with pytest.raises(KeyError):
        batch.run_batch("nope", None, b"")
    assert error_of(lambda: batch.run_batch("xente", "nope", b"")).status == 404
    with pytest.raises(feature_builder.InputError):
        batch.run_batch("xente", "expected_amount", b"")
