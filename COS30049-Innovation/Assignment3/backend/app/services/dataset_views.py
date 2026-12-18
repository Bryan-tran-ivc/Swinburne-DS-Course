"""What the dataset endpoints return: the catalogue, input schemas and sample payments.

A thin layer over ``data_pack`` and ``feature_builder`` so routers contain no data code. It only reshapes data
(for example it puts real datasets first and writes the one-line sample summary); it never scores anything.
"""

from __future__ import annotations

from typing import Any

from app.services import data_pack, feature_builder

# Category fields that describe a payment best, in order of preference, for the one-line sample summary.
_SUMMARY_CATEGORIES = ("ProductCategory", "category", "merchant")


def list_datasets() -> list[dict]:
    """Every dataset with its models. Real datasets come first, each group keeps the catalogue order."""
    datasets = list(data_pack.catalog()["datasets"].values())
    return sorted(datasets, key=lambda d: d["kind"] != "real")  # stable sort: False (real) sorts first


def get_schema(dataset: str) -> dict:
    """The input schema of a dataset for the form (the typical rows stay on the server)."""
    entry = data_pack.dataset(dataset)
    return {"dataset": dataset, "input_mode": entry["input_mode"],
            "entity_label": entry["entity"]["label"] if entry["entity"] else None,
            "fields": data_pack.schema(dataset)["fields"]}


def _format_amount(amount: float) -> str:
    """500000.0 -> '500,000'; 75.25 -> '75.25'."""
    return f"{amount:,.2f}".rstrip("0").rstrip(".")


def _summary(dataset: str, currency: str | None, sample: dict, inputs: dict) -> str:
    """A short description of a sample, such as '500,000 UGX, financial_services'."""
    parts: list[str] = []
    amount = inputs.get("amount")
    if amount is None:  # IEEE-CIS has no input fields, but its tables carry the transaction amount
        for table in sample["tables"].values():
            if table.get("TransactionAmt") is not None:
                amount = table["TransactionAmt"]
                break
    if amount is not None:
        parts.append(f"{_format_amount(float(amount))} {currency}" if currency else _format_amount(float(amount)))

    categories = [f for f in data_pack.schema(dataset)["fields"] if f["type"] == "category"
                  and inputs.get(f["name"]) is not None]
    preferred = [f for f in categories if f["name"] in _SUMMARY_CATEGORIES] or categories
    if preferred:
        parts.append(str(inputs[preferred[0]["name"]]))
    return ", ".join(parts) or f"Sample {sample['sample_id']}"


def list_samples(dataset: str, label: str | None = None, limit: int | None = None) -> list[dict]:
    """Sample payments of a dataset, optionally only ``fraud`` or ``legit``, at most ``limit`` of them."""
    currency = data_pack.dataset(dataset)["currency"]
    items: list[dict[str, Any]] = []
    for sample in data_pack.samples(dataset):
        if label is not None and sample["label"] != label:
            continue
        inputs = feature_builder.inputs_from_tables(dataset, sample["tables"])
        items.append({"sample_id": sample["sample_id"], "actual_label": sample["label"],
                      "summary": _summary(dataset, currency, sample, inputs)})
        if limit is not None and len(items) >= limit:
            break
    return items


def get_sample(dataset: str, sample_id: int) -> dict:
    """One sample as form inputs; raises ``KeyError`` (HTTP 404) for an unknown dataset or sample."""
    sample = data_pack.sample(dataset, sample_id)
    return {"sample_id": sample["sample_id"], "actual_label": sample["label"],
            "inputs": feature_builder.inputs_from_tables(dataset, sample["tables"])}
