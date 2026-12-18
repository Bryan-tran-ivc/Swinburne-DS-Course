"""Tests for `app/services/feature_builder.py`: validation, derivations, history and round trips."""

from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from app.services import data_pack, feature_builder as fb

FORM_DATASETS = ["ulb", "xente", "sparkov", "banksim", "baf"]
ALL_DATASETS = ["ulb", "ieee_cis", "xente", "sparkov", "banksim", "baf"]
ML_DIR = Path(__file__).resolve().parents[1] / "ml"

# A valid set of fields without a base sample, per dataset (only the required ones).
XENTE = {"amount": 500000, "hour": 14, "weekday": 2, "ProviderId": "ProviderId_3", "ProductId": "ProductId_15",
         "ProductCategory": "financial_services", "ChannelId": "ChannelId_3", "PricingStrategy": "2"}
SPARKOV = {"amount": 120.5, "hour": 23, "weekday": 5, "category": "grocery_pos", "gender": "F", "state": "NY",
           "age": 41.0, "city_pop": 25000, "dist_km": 12.5}
BANKSIM = {"amount": 75.25, "weekday": 3, "age": "3", "gender": "M", "merchant": "M348934600",
           "category": "es_transportation"}
ULB = {"amount": 99.99, "hour": 13.5}


def f32(x: float) -> float:
    """A number rounded to 32 bits, the way the model tables store it."""
    return float(np.float32(x))


def first_option(key: str, name: str) -> str:
    """Some allowed option of a category field (used to build a valid BAF input)."""
    return next(f for f in data_pack.schema(key)["fields"] if f["name"] == name)["options"][0]


def baf_fields() -> dict:
    """A valid BAF input: the required (main) fields, with categories picked from the schema."""
    fields = {}
    for f in data_pack.schema("baf")["fields"]:
        if f["required"]:
            fields[f["name"]] = f["options"][0] if f["type"] == "category" else f["default"]
    return fields


@pytest.fixture(scope="module")
def baf_valid() -> dict:
    return baf_fields()


# ----------------------------------------------------------------------------- output shape
@pytest.mark.parametrize("key", FORM_DATASETS)
def test_tables_have_exact_columns_order_and_dtypes(key, baf_valid):
    fields = {"xente": XENTE, "sparkov": SPARKOV, "banksim": BANKSIM, "ulb": ULB, "baf": baf_valid}[key]
    tables = fb.build_tables(key, fields)
    for name, info in data_pack.schema(key)["tables"].items():
        frame = tables[name]
        assert len(frame) == 1
        assert list(frame.columns) == info["columns"]  # same columns in the same order as meta.json
        meta = json.loads((ML_DIR / "preprocessed_df" / info["source_table"] / "meta.json").read_text())
        assert {c: str(frame[c].dtype) for c in frame.columns} == {c: meta["dtypes"][c] for c in frame.columns}


# ----------------------------------------------------------------------------- derivations
def test_xente_derivations():
    t = fb.build_tables("xente", {**XENTE, "amount": -500, "acct_prev_mean_amt": 250.0})
    b, o = t["benchmark"].iloc[0], t["optimized"].iloc[0]
    assert b["log_value"] == pytest.approx(f32(math.log1p(500)))     # log_value = log1p(value)
    assert b["is_credit"] == 1.0                                       # is_credit = amount < 0
    assert b["acct_amt_to_prev_mean"] == pytest.approx(2.0)            # value / previous mean
    assert (o["Amount"], o["Value"]) == (-500.0, 500)                  # optimized table: Amount, Value
    assert o["PricingStrategy"] == 2 and b["PricingStrategy"] == "2"   # int in the optimized table, text in the other
    assert b["hour"] == 14 and b["weekday"] == 2


def test_xente_value_defaults_to_the_absolute_amount_but_can_be_set():
    default = fb.build_tables("xente", {**XENTE, "amount": -500})
    assert default["optimized"].iloc[0]["Value"] == 500
    own = fb.build_tables("xente", {**XENTE, "amount": -500, "value": 480})
    assert own["optimized"].iloc[0]["Value"] == 480
    assert own["benchmark"].iloc[0]["log_value"] == pytest.approx(f32(math.log1p(480)))
    assert own["benchmark"].iloc[0]["is_credit"] == 1.0  # the sign still comes from the amount


def test_sparkov_derivations():
    t = fb.build_tables("sparkov", {**SPARKOV, "card_prev_mean_amt": 60.25})
    b = t["benchmark"].iloc[0]
    assert b["log_amt"] == pytest.approx(f32(math.log1p(120.5)))
    assert b["log_city_pop"] == pytest.approx(f32(math.log1p(25000)))
    assert b["card_amt_to_prev_mean"] == pytest.approx(120.5 / 60.25)
    assert b["age"] == 41.0 and b["dist_km"] == 12.5


def test_banksim_derivations():
    t = fb.build_tables("banksim", {**BANKSIM, "cust_prev_mean_amt": 25.0})
    b = t["benchmark"].iloc[0]
    assert b["log_amount"] == pytest.approx(f32(math.log1p(75.25)))
    assert b["cust_amt_to_prev_mean"] == pytest.approx(3.01)
    assert b["age"] == "3" and b["merchant"] == "M348934600"


def test_ulb_derivations_and_advanced_fields():
    t = fb.build_tables("ulb", {**ULB, "V14": -3.5})
    b = t["benchmark"].iloc[0]
    assert b["log_amount"] == pytest.approx(f32(math.log1p(99.99)))
    assert b["hour"] == 13.5 and b["V14"] == -3.5
    typical = data_pack.schema("ulb")["typical"]["benchmark"]
    assert b["V1"] == typical["V1"]  # fields not sent keep the typical value


def test_baf_fields_are_copied_and_booleans_become_integers(baf_valid):
    t = fb.build_tables("baf", {**baf_valid, "email_is_free": True})
    b = t["benchmark"].iloc[0]
    assert b["email_is_free"] == 1 and str(t["benchmark"]["email_is_free"].dtype) == "int64"
    assert b["income"] == pytest.approx(baf_valid["income"])


def test_a_sent_field_replaces_only_its_own_columns():
    base = data_pack.sample("sparkov", 3)
    t = fb.build_tables("sparkov", {"hour": 2}, base=base)
    changed = {c for c in t["benchmark"].columns
               if not (pd.isna(t["benchmark"][c].iloc[0]) and base["tables"]["benchmark"][c] is None)
               and t["benchmark"][c].iloc[0] != base["tables"]["benchmark"][c]}
    assert changed <= {"hour"}


# ----------------------------------------------------------------------------- history
def test_history_defaults_to_no_earlier_payments():
    b = fb.build_tables("xente", XENTE)["benchmark"].iloc[0]
    assert math.isnan(b["acct_prev_mean_amt"]) and math.isnan(b["acct_secs_since_prev"])
    assert math.isnan(b["acct_amt_to_prev_mean"])
    assert b["acct_count_1D"] == 0 and b["acct_amt_sum_1D"] == 0
    assert fb.history_source("xente", XENTE) == "none"


def test_history_resolution_order():
    base = data_pack.sample("xente", 1)  # a payment that has earlier payments in training
    stored = base["tables"]["benchmark"]
    server = {"acct_prev_mean_amt": 900.0, "acct_secs_since_prev": 60.0, "acct_count_1D": 3, "acct_amt_sum_1D": 2700.0}
    provided = {"acct_prev_mean_amt": 111.0, "acct_secs_since_prev": 5.0, "acct_count_1D": 9, "acct_amt_sum_1D": 999.0}

    def bench(fields, history=None, with_base=True):
        return fb.build_tables("xente", fields, base=base if with_base else None, history=history)["benchmark"].iloc[0]

    # 1. fields sent in the request win over everything
    assert bench(provided, history=server)["acct_prev_mean_amt"] == pytest.approx(111.0)
    assert fb.history_source("xente", provided, base, server) == "provided"
    # 2. the server's history comes next
    assert bench({}, history=server)["acct_count_1D"] == 3
    assert fb.history_source("xente", {}, base, server) == "server"
    # 3. then the base sample, but only while the amount is unchanged
    assert bench({})["acct_prev_mean_amt"] == pytest.approx(stored["acct_prev_mean_amt"])
    assert fb.history_source("xente", {}, base) == "sample"
    # 4. a changed amount makes the sample's history stale, so there is none; so does having no base
    changed = bench({"amount": 123456})
    assert math.isnan(changed["acct_prev_mean_amt"]) and changed["acct_count_1D"] == 0
    assert fb.history_source("xente", {"amount": 123456}, base) == "none"
    assert fb.history_source("xente", {}, None) == "none"


def test_ratio_is_recomputed_from_provided_previous_mean_and_kept_for_the_sample():
    base = data_pack.sample("sparkov", 5)
    stored = base["tables"]["benchmark"]
    kept = fb.build_tables("sparkov", {}, base=base)["benchmark"].iloc[0]
    assert kept["card_amt_to_prev_mean"] == pytest.approx(stored["card_amt_to_prev_mean"])
    new = fb.build_tables("sparkov", {"amount": 200.0, "card_prev_mean_amt": 50.0}, base=base)["benchmark"].iloc[0]
    assert new["card_amt_to_prev_mean"] == pytest.approx(4.0)


def test_datasets_without_history_report_none():
    assert fb.history_source("ulb", ULB) == "none"
    assert fb.history_fields("baf") == []
    assert fb.history_fields("banksim") == ["cust_prev_mean_amt", "cust_secs_since_prev", "cust_count_7D",
                                            "cust_amt_sum_7D"]


# ----------------------------------------------------------------------------- hard limits
def errors_for(key: str, fields: dict, require_all: bool = True) -> dict:
    """Validation errors as {field: message}."""
    return {e["field"]: e["message"] for e in fb.validate_fields(key, fields, require_all)}


def test_valid_input_has_no_errors():
    for key, fields in (("xente", XENTE), ("sparkov", SPARKOV), ("banksim", BANKSIM), ("ulb", ULB)):
        assert fb.validate_fields(key, fields, require_all=True) == []


def test_missing_required_field():
    fields = {k: v for k, v in XENTE.items() if k != "hour"}
    assert "hour" in errors_for("xente", fields)
    assert "hour" not in errors_for("xente", fields, require_all=False)  # a base sample supplies it
    assert "hour" in errors_for("xente", {**XENTE, "hour": None})          # None counts as not sent


def test_wrong_type():
    assert "amount" in errors_for("xente", {**XENTE, "amount": "lots"})
    assert "amount" in errors_for("xente", {**XENTE, "amount": True})      # a boolean is not a number
    assert "hour" in errors_for("xente", {**XENTE, "hour": 14.5})          # hours are whole numbers there
    assert "ProviderId" in errors_for("xente", {**XENTE, "ProviderId": ["x"]})
    assert "email_is_free" in errors_for("baf", {**baf_fields(), "email_is_free": "yes"})


@pytest.mark.parametrize("bad", [float("nan"), float("inf"), float("-inf")])
def test_non_finite_numbers(bad):
    assert "amount" in errors_for("sparkov", {**SPARKOV, "amount": bad})
    assert "dist_km" in errors_for("sparkov", {**SPARKOV, "dist_km": bad})


def test_amount_must_be_positive_where_amounts_are_positive():
    for key, fields in (("sparkov", SPARKOV), ("banksim", BANKSIM), ("ulb", ULB)):
        assert "amount" in errors_for(key, {**fields, "amount": -5})
    assert "amount" in errors_for("sparkov", {**SPARKOV, "amount": 0})
    # ULB and BankSim have training payments of exactly 0 (and the sample list offers them), so 0 is accepted there.
    assert errors_for("ulb", {**ULB, "amount": 0}) == {} and errors_for("banksim", {**BANKSIM, "amount": 0}) == {}
    assert errors_for("xente", {**XENTE, "amount": -5}) == {}               # signed amounts are allowed
    assert "amount" in errors_for("xente", {**XENTE, "amount": 0})


def test_hour_and_weekday_limits():
    assert "hour" in errors_for("xente", {**XENTE, "hour": 25})
    assert "hour" in errors_for("sparkov", {**SPARKOV, "hour": -1})
    assert "hour" in errors_for("ulb", {**ULB, "hour": 24.5})
    assert errors_for("ulb", {**ULB, "hour": 24}) == {}                       # 0 to 24 inclusive
    assert "weekday" in errors_for("xente", {**XENTE, "weekday": 7})
    assert "weekday" in errors_for("banksim", {**BANKSIM, "weekday": -1})


def test_category_must_be_one_of_the_options():
    assert "ProviderId" in errors_for("xente", {**XENTE, "ProviderId": "ProviderId_999"})
    assert "gender" in errors_for("sparkov", {**SPARKOV, "gender": "X"})
    assert errors_for("xente", {**XENTE, "PricingStrategy": 2}) == {}          # whole numbers read as text


def test_unknown_field_name():
    assert errors_for("xente", {**XENTE, "colour": "red"}) == {"colour": "Unknown field."}


def test_negative_history_and_value_are_errors():
    assert "acct_count_1D" in errors_for("xente", {**XENTE, "acct_count_1D": -1})
    assert "value" in errors_for("xente", {**XENTE, "value": -3})
    assert "city_pop" in errors_for("sparkov", {**SPARKOV, "city_pop": -3})
    assert "amount" in errors_for("ulb", {**ULB, "amount": 1e15})              # too large for a 32-bit column


def test_ieee_cis_needs_a_base_sample_and_has_no_fields():
    errors = errors_for("ieee_cis", {})
    assert "base_sample_id" in errors
    with pytest.raises(fb.InputError) as raised:
        fb.build_tables("ieee_cis", {})
    assert raised.value.errors[0]["field"] == "base_sample_id"
    assert "amount" in errors_for("ieee_cis", {"amount": 5}, require_all=False)  # unknown: no input fields
    base = data_pack.sample("ieee_cis", 1)
    tables = fb.build_tables("ieee_cis", {}, base=base)
    assert set(tables) == {"benchmark", "optimized"}


def test_build_tables_raises_input_error_with_all_errors():
    with pytest.raises(fb.InputError) as raised:
        fb.build_tables("xente", {**XENTE, "hour": 30, "amount": 0})
    assert {e["field"] for e in raised.value.errors} == {"hour", "amount"}
    assert isinstance(raised.value, ValueError)


def test_unknown_dataset_raises_key_error():
    with pytest.raises(KeyError):
        fb.validate_fields("nope", {}, True)


# ----------------------------------------------------------------------------- warnings
def test_training_range_warnings():
    assert fb.field_warnings("xente", XENTE) == []
    larger = fb.field_warnings("xente", {**XENTE, "amount": 99_000_000})
    assert [w["field"] for w in larger] == ["amount"] and "Larger" in larger[0]["message"]
    smaller = fb.field_warnings("xente", {**XENTE, "amount": -5_000_000})
    assert "Smaller" in smaller[0]["message"]
    assert fb.field_warnings("sparkov", {**SPARKOV, "age": 150})[0]["field"] == "age"
    assert fb.field_warnings("xente", {**XENTE, "amount": "lots"}) == []  # invalid values are errors, not warnings


# ----------------------------------------------------------------------------- batch and text helpers
def test_build_tables_many_matches_single_builds():
    rows = [{"fields": XENTE}, {"fields": {**XENTE, "amount": -250, "hour": 3}}]
    many = fb.build_tables_many("xente", rows)
    for i, row in enumerate(rows):
        single = fb.build_tables("xente", row["fields"])
        for table in single:
            pd.testing.assert_frame_equal(many[table].iloc[[i]].reset_index(drop=True), single[table])


def test_build_tables_many_reports_every_bad_row():
    rows = [{"fields": XENTE}, {"fields": {**XENTE, "hour": 99}}, {"fields": {**XENTE, "amount": 0}}]
    with pytest.raises(fb.InputError) as raised:
        fb.build_tables_many("xente", rows)
    assert [(e["row"], e["field"]) for e in raised.value.errors] == [(2, "hour"), (3, "amount")]


def test_parse_text_fields_reads_csv_cells_by_schema_type():
    raw = {"amount": "12.5", "hour": "14", "weekday": "", "ProviderId": "ProviderId_3", "colour": "red"}
    fields, errors = fb.parse_text_fields("xente", raw)
    assert fields == {"amount": 12.5, "hour": 14, "ProviderId": "ProviderId_3", "colour": "red"}
    assert errors == []
    _, errors = fb.parse_text_fields("xente", {"amount": "abc"})
    assert errors[0]["field"] == "amount"
    fields, _ = fb.parse_text_fields("baf", {"email_is_free": "true", "foreign_request": "0"})
    assert fields == {"email_is_free": True, "foreign_request": False}


# ----------------------------------------------------------------------------- round trips
def stored_frame(key: str, table: str, payment: dict) -> pd.DataFrame:
    """The stored model row of a sample, typed exactly like the table."""
    info = data_pack.schema(key)["tables"][table]
    return pd.DataFrame([payment["tables"][table]], columns=info["columns"]).astype(
        {c: info["dtypes"][c] for c in info["columns"]})


@pytest.mark.parametrize("key", ALL_DATASETS)
def test_no_changed_fields_reproduces_the_stored_rows_exactly(key):
    for payment in data_pack.samples(key):
        built = fb.build_tables(key, {}, base=payment)
        for table in built:
            pd.testing.assert_frame_equal(built[table], stored_frame(key, table, payment), check_exact=True)


@pytest.mark.parametrize("key", FORM_DATASETS)
def test_inputs_from_tables_then_build_tables_round_trips_a_sample(key):
    for payment in data_pack.samples(key):
        inputs = fb.inputs_from_tables(key, payment["tables"])
        assert list(inputs) == [f["name"] for f in data_pack.schema(key)["fields"]]
        sent = {k: v for k, v in inputs.items() if v is not None}
        if key in ("ulb", "sparkov", "banksim") and sent["amount"] <= 0:
            continue  # a zero amount is refused as input (a few ULB/BankSim training rows have one)
        assert fb.validate_fields(key, sent, require_all=True) == []
        # With no base, every model column of these datasets is controlled by an input field, so the inputs
        # alone must rebuild the row; with the base, the result must be the same.
        for base in (None, payment):
            built = fb.build_tables(key, sent, base=base)
            for table, frame in built.items():
                expected = stored_frame(key, table, payment)
                for column in frame.columns:
                    a, b = frame[column].iloc[0], expected[column].iloc[0]
                    if isinstance(b, str):
                        assert a == b, (key, column)
                    elif pd.isna(b):
                        assert pd.isna(a), (key, column)
                    else:
                        assert a == pytest.approx(b, rel=1e-5, abs=1e-6), (key, column, a, b)


def test_inputs_from_tables_values_are_json_friendly():
    payment = data_pack.sample("xente", 2)
    inputs = fb.inputs_from_tables("xente", payment["tables"])
    json.dumps(inputs, allow_nan=False)
    assert isinstance(inputs["hour"], int) and isinstance(inputs["acct_count_1D"], int)
    assert isinstance(inputs["PricingStrategy"], str)


def test_inputs_from_tables_accepts_dataframes():
    tables = fb.build_tables("sparkov", SPARKOV)
    inputs = fb.inputs_from_tables("sparkov", tables)
    assert inputs["amount"] == 120.5 and inputs["city_pop"] == 25000 and inputs["state"] == "NY"
