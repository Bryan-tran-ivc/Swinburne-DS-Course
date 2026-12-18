"""Tests for ``POST /api/predictions/batch``."""

from __future__ import annotations

import pytest

from api_support import BANKSIM, XENTE, client, error_of, isolated_db, score_payment  # noqa: F401
from app import db
from app.services import data_pack

URL = "/api/predictions/batch"
XENTE_HEADER = "entity_id,amount,hour,weekday,ProviderId,ProductId,ProductCategory,ChannelId,PricingStrategy"


def xente_line(entity: str = "", **overrides) -> str:
    """One CSV line for a valid Xente payment (the shared test payment), with fields overridden."""
    fields = {**XENTE, **overrides}
    cells = [fields[name] for name in XENTE_HEADER.split(",")[1:]]
    return ",".join([entity, *map(str, cells)])


def upload(client, lines: list[str], header: str = XENTE_HEADER, dataset: str = "xente", model: str | None = None,
           raw: bytes | None = None):
    """POST a CSV built from ``header`` and ``lines`` (or ``raw`` bytes) as a multipart upload."""
    content = raw if raw is not None else ("\n".join([header, *lines]) + "\n").encode("utf-8")
    data = {"dataset": dataset} | ({"model": model} if model else {})
    return client.post(URL, data=data, files={"file": ("payments.csv", content, "text/csv")})


def total_saved() -> int:
    """How many predictions the database holds."""
    return db.list_predictions()[1]


# ----------------------------------------------------------------------------- success
def test_batch_scores_and_saves_every_row(client, isolated_db):
    lines = [xente_line(amount=500000), xente_line(amount=20, ProductCategory="airtime"),
             xente_line("ACC-B1", amount=75000, hour=3)]
    response = upload(client, lines)
    assert response.status_code == 201, response.text
    body = response.json()
    assert set(body) == {"batch_id", "summary", "items"}
    assert body["batch_id"].startswith("b-")
    items = body["items"]
    assert [i["inputs"]["amount"] for i in items] == [500000, 20, 75000]               # file order
    assert {i["source"] for i in items} == {"batch"} and {i["batch_id"] for i in items} == {body["batch_id"]}
    assert [i["entity_id"] for i in items] == [None, None, "ACC-B1"]
    assert all(i["model"]["key"] == "tuned_random_forest" for i in items)
    summary = body["summary"]
    assert summary["rows"] == 3 and summary["flagged"] == sum(i["flagged"] for i in items)
    assert summary["by_risk_level"] == {level: sum(i["risk_level"] == level for i in items)
                                        for level in ("low", "medium", "high")}
    # They are saved: the queue returns the same objects under the batch id.
    listing = client.get("/api/predictions", params={"batch_id": body["batch_id"], "sort": "created_at",
                                                     "order": "asc"}).json()
    assert listing["total"] == 3 and sorted(i["id"] for i in listing["items"]) == sorted(i["id"] for i in items)
    assert client.get(f"/api/predictions/{items[0]['id']}").json() == items[0]


def test_batch_scores_equal_single_payment_scores(client, isolated_db):
    """The same payments, scored in a batch and one at a time, give the same results."""
    variants = [{}, {"amount": 20, "ProductCategory": "airtime"}, {"amount": -4000, "hour": 2},
                {"amount": 910000, "weekday": 6, "PricingStrategy": "4"}]
    singles = [score_payment(client, "xente", {**XENTE, **v}) for v in variants]
    batch = upload(client, [xente_line(**v) for v in variants]).json()["items"]
    for single, batched in zip(singles, batch):
        assert batched["score"] == pytest.approx(single["score"], abs=1e-9)
        assert batched["risk_level"] == single["risk_level"] and batched["flagged"] == single["flagged"]
        assert batched["score_ratio"] == pytest.approx(single["score_ratio"])
        assert batched["threshold"] == single["threshold"] and batched["inputs"] == single["inputs"]
        assert [f["field"] for f in batched["factors"]] == [f["field"] for f in single["factors"]]
        # Random Forest outputs can differ in the 15th digit between runs, so compare numbers with a tolerance.
        assert batched["extras"]["cluster"] == single["extras"]["cluster"]
        for name in ("expected", "actual", "ratio"):
            assert batched["extras"]["expected_amount"][name] == pytest.approx(
                single["extras"]["expected_amount"][name])
        assert batched["explanation"]["source"] == single["explanation"]["source"]
        assert batched["history_source"] == single["history_source"] == "none"


def test_batch_with_another_model_a_base_sample_and_other_datasets(client, isolated_db):
    sample = data_pack.sample("xente", 3)
    response = upload(client, ["3,", "3,2500"], header="base_sample_id,amount", model="xgboost")
    items = response.json()["items"]
    assert response.status_code == 201 and [i["model"]["key"] for i in items] == ["xgboost", "xgboost"]
    assert items[0]["actual_label"] == sample["label"] and items[0]["history_source"] == "sample"
    assert items[1]["actual_label"] is None and items[1]["inputs"]["amount"] == 2500
    bank_header = "amount,weekday,age,gender,merchant,category"
    bank_line = ",".join(str(BANKSIM[k]) for k in bank_header.split(","))
    bank = upload(client, [bank_line], header=bank_header, dataset="banksim")
    assert bank.status_code == 201 and bank.json()["items"][0]["dataset"] == "banksim"


def test_a_repeated_entity_uses_the_earlier_rows_as_history(client, isolated_db):
    items = upload(client, [xente_line("HIST-1", amount=100), xente_line("HIST-1", amount=300)]).json()["items"]
    assert items[0]["history_source"] == "none" and items[1]["history_source"] == "server"


def test_utf8_bom_crlf_and_blank_lines_are_accepted(client, isolated_db):
    raw = b"\xef\xbb\xbf" + (XENTE_HEADER + "\r\n\r\n" + xente_line("BOM-1") + "\r\n\r\n").encode("utf-8")
    response = upload(client, [], raw=raw)
    assert response.status_code == 201 and response.json()["summary"]["rows"] == 1


# ----------------------------------------------------------------------------- all or nothing
def test_one_bad_row_scores_and_saves_nothing(client, isolated_db):
    before = total_saved()
    lines = [xente_line("AON-1"), xente_line("AON-2", hour=30), xente_line("AON-3"),
             xente_line("AON-4", ProviderId="Nope")]
    response = upload(client, lines)
    assert response.status_code == 422
    error = error_of(response)
    assert error["code"] == "validation_error" and "Nothing was scored" in error["message"]
    assert {(r["row"], r["field"]) for r in error["rows"]} == {(2, "hour"), (4, "ProviderId")}
    assert all(r["message"] for r in error["rows"])
    assert total_saved() == before == 0
    assert client.get("/api/predictions", params={"q": "AON-"}).json()["total"] == 0
    assert client.get("/api/analytics/overview", params={"dataset": "xente"}).json()["kpis"]["scored"] == 0


def test_cell_that_is_not_a_number_and_unknown_sample_are_row_errors(client, isolated_db):
    response = upload(client, ["abc,", "1000,999"], header="amount,base_sample_id")
    rows = error_of(response)["rows"]
    assert response.status_code == 422
    assert {(r["row"], r["field"]) for r in rows} >= {(1, "amount"), (2, "base_sample_id")}
    assert total_saved() == 0


def test_more_than_200_problems_are_capped_with_the_total_in_the_message(client, isolated_db):
    response = upload(client, [xente_line(hour=99)] * 230)
    error = error_of(response)
    assert response.status_code == 422 and len(error["rows"]) == 200
    assert "230 problems in 230 rows" in error["message"]
    assert total_saved() == 0


def test_ieee_cis_rows_without_a_base_sample_are_rejected(client, isolated_db):
    response = upload(client, ["A", "B"], header="entity_id", dataset="ieee_cis")
    assert response.status_code == 422
    assert {(r["row"], r["field"]) for r in error_of(response)["rows"]} == {(1, "base_sample_id"),
                                                                            (2, "base_sample_id")}


# ----------------------------------------------------------------------------- other errors
def test_unknown_column_is_422_with_the_column_named(client, isolated_db):
    response = upload(client, ["1,red"], header="amount,colour")
    error = error_of(response)
    assert response.status_code == 422 and error["fields"] == [{"field": "colour", "message": "Unknown column."}]
    assert total_saved() == 0


@pytest.mark.parametrize("raw", [b"", b"\n\n", (XENTE_HEADER + "\n").encode(), b"\xff\xfe\x00bad",
                                 b"amount,,hour\n1,2,3\n"])
def test_unreadable_or_empty_files_are_400(client, isolated_db, raw):
    response = upload(client, [], raw=raw)
    assert response.status_code == 400, response.text
    assert error_of(response)["code"] == "bad_request"


def test_file_over_2_mb_is_413(client, isolated_db):
    response = upload(client, [], raw=b"amount\n" + b"1\n" * (1024 * 1024 + 1))
    assert response.status_code == 413 and error_of(response)["code"] == "file_too_large"


def test_more_than_2000_rows_is_413(client, isolated_db):
    response = upload(client, ["1"] * 2001, header="amount")
    error = error_of(response)
    assert response.status_code == 413 and error["code"] == "file_too_large" and "2,001" in error["message"]
    assert total_saved() == 0


def test_unknown_dataset_and_model_are_404_and_regressor_is_422(client, isolated_db):
    assert upload(client, [xente_line()], dataset="nope").status_code == 404
    unknown = upload(client, [xente_line()], model="nope")
    assert unknown.status_code == 404 and error_of(unknown)["code"] == "not_found"
    regressor = upload(client, [xente_line()], model="expected_amount")
    assert regressor.status_code == 422 and error_of(regressor)["fields"][0]["field"] == "model"
    assert total_saved() == 0


def test_missing_parts_of_the_form_are_422(client, isolated_db):
    no_file = client.post(URL, data={"dataset": "xente"})
    assert no_file.status_code == 422 and error_of(no_file)["fields"][0]["field"] == "file"
    no_dataset = client.post(URL, files={"file": ("p.csv", b"amount\n1\n", "text/csv")})
    assert no_dataset.status_code == 422 and error_of(no_dataset)["fields"][0]["field"] == "dataset"
    assert client.get(URL).status_code == 405
