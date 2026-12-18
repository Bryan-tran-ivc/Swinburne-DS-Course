"""Dataset endpoints: the catalogue, the input schema of the form and the sample payments."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Path, Query

from app.schemas.common import error_responses
from app.schemas.datasets import DatasetList, SampleDetail, SampleList, SchemaResponse
from app.services import dataset_views

router = APIRouter(prefix="/api/datasets", tags=["datasets"])

DatasetKey = Path(description="Dataset key: `ulb`, `ieee_cis`, `xente`, `sparkov`, `banksim` or `baf`.",
                  examples=["xente"])


@router.get(
    "",
    response_model=DatasetList,
    summary="List datasets and their models",
    description="Returns the six datasets (real ones first) with every model of each: name, family, score kind, "
                "alert threshold, `high_threshold` and the Assignment 2 validation and test metrics. "
                "A model's risk level is *low* below its threshold, *high* from `high_threshold` and *medium* "
                "in between.",
    responses=error_responses(),
)
def list_datasets() -> dict:
    """Return the catalogue."""
    return {"datasets": dataset_views.list_datasets()}


@router.get(
    "/{dataset}/schema",
    response_model=SchemaResponse,
    summary="Input fields of a dataset",
    description="The fields an analyst can fill in for this dataset, with type, group (`main`, `history`, "
                "`advanced`), allowed options, training range and default. `ieee_cis` has no fields: it can only "
                "be scored from a sample.",
    responses=error_responses(404),
)
def dataset_schema(dataset: str = DatasetKey) -> dict:
    """Return the input schema (404 for an unknown dataset)."""
    return dataset_views.get_schema(dataset)


@router.get(
    "/{dataset}/samples",
    response_model=SampleList,
    summary="List sample payments",
    description="Up to 60 stored validation payments (20 fraud, 40 legitimate) that can be loaded into the "
                "form or used as the base of a prediction. `actual_label` is shown for demonstration only.",
    responses=error_responses(404, 422),
)
def list_samples(
    dataset: str = DatasetKey,
    label: Literal["fraud", "legit"] | None = Query(default=None, description="Only samples with this label."),
    limit: int = Query(default=60, ge=1, le=60, description="Maximum number of samples to return."),
) -> dict:
    """Return the sample payments of a dataset."""
    return {"items": dataset_views.list_samples(dataset, label, limit)}


@router.get(
    "/{dataset}/samples/{sample_id}",
    response_model=SampleDetail,
    summary="One sample payment as form inputs",
    description="The input values of one sample, ready to fill the form. Send `base_sample_id` with a "
                "prediction request to score the sample itself.",
    responses=error_responses(404, 422),
)
def get_sample(dataset: str = DatasetKey,
               sample_id: int = Path(ge=1, description="Sample id, 1 to 60.", examples=[1])) -> dict:
    """Return one sample (404 for an unknown dataset or sample)."""
    return dataset_views.get_sample(dataset, sample_id)
