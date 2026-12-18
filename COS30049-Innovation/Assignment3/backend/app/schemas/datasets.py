"""Response models of the dataset endpoints (catalogue, input schema, samples)."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class ModelEntry(BaseModel):
    """One model of a dataset, as recorded in the catalogue (thresholds and Assignment 2 metrics included)."""

    key: str
    name: str
    family: Literal["classification", "clustering", "anomaly", "regression"]
    score_kind: Literal["probability", "distance", "anomaly", "money"]
    table: str = Field(description="Which model table the model reads: `benchmark` or `optimized`.")
    source: str
    checkpoint: str
    member: str | None = None
    description: str
    is_final: bool = Field(description="True for the model used when a request names no model.")
    threshold: float | None = Field(default=None, description="Alert threshold chosen on validation data.")
    high_threshold: float | None = Field(default=None, description="Score from which the risk level is high.")
    max_validation_score: float | None = None
    metrics: dict[str, dict[str, Any]] = Field(description="Assignment 2 results: `validation` and `test`. "
                                                           "Values Assignment 2 did not log are null.")


class EntityInfo(BaseModel):
    """What 'history' means for a dataset (the account, card or customer)."""

    label: str
    field_prefix: str


class DatasetEntry(BaseModel):
    """One dataset with all of its models."""

    key: str
    name: str
    kind: Literal["real", "synthetic"]
    input_mode: Literal["form", "sample"] = Field(description="`sample` means payments can only be scored "
                                                              "from a stored sample.")
    entity: EntityInfo | None = None
    currency: str | None = None
    tables: dict[str, str | None] = Field(description="Names of the model tables; `optimized` is null when absent.")
    final_model: str
    models: list[ModelEntry]
    facts: dict[str, Any]
    replay: dict[str, Any]
    samples: dict[str, Any]


class DatasetList(BaseModel):
    """All datasets, real ones first."""

    datasets: list[DatasetEntry]


class FieldDefinition(BaseModel):
    """One input field of a dataset's form."""

    model_config = ConfigDict(json_schema_extra={"example": {
        "name": "amount", "label": "Amount", "type": "number", "group": "main", "required": True,
        "unit": "UGX", "help": "Size of the payment. A negative amount is money into the account.",
        "min": -1000000.0, "max": 5000000.0, "options": None, "train_options": None, "default": 1000.0}})

    name: str
    label: str
    type: Literal["number", "integer", "category", "boolean"]
    group: Literal["main", "history", "advanced"]
    required: bool
    unit: str | None = None
    help: str | None = None
    min: float | None = Field(default=None, description="Smallest training value (outside it: a warning).")
    max: float | None = Field(default=None, description="Largest training value (outside it: a warning).")
    options: list[str] | None = Field(default=None, description="Allowed values of a category field.")
    train_options: list[str] | None = Field(default=None, description="Categories seen in training.")
    default: Any = Field(default=None, description="Typical training value; null means the server decides.")


class SchemaResponse(BaseModel):
    """The input schema of a dataset."""

    dataset: str
    input_mode: Literal["form", "sample"]
    entity_label: str | None = Field(description="Name of the entity that history is kept for, or null.")
    fields: list[FieldDefinition]


class SampleItem(BaseModel):
    """One sample payment in a list."""

    sample_id: int
    actual_label: Literal["fraud", "legit"]
    summary: str = Field(description="Short text such as `500,000 UGX, financial_services`.")


class SampleList(BaseModel):
    """Sample payments of a dataset."""

    model_config = ConfigDict(json_schema_extra={"example": {"items": [
        {"sample_id": 1, "actual_label": "fraud", "summary": "500,000 UGX, financial_services"}]}})

    items: list[SampleItem]


class SampleDetail(BaseModel):
    """One sample payment as form inputs."""

    model_config = ConfigDict(json_schema_extra={"example": {
        "sample_id": 1, "actual_label": "fraud", "inputs": {"amount": 500000, "hour": 14}}})

    sample_id: int
    actual_label: Literal["fraud", "legit"]
    inputs: dict[str, Any] = Field(description="Values for the dataset's input fields (null = missing).")
