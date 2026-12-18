"""Read-only, cached access to the data pack in ``backend/data/``.

The data pack is built once by ``scripts/build_data_pack.py`` from Assignment 2's files. At run time the web
layer never reads Assignment 2's big CSV tables; it reads only this small pack: the catalogue of datasets and
models, the input schemas, the sample and replay payments and the validation score arrays.

Everything is cached after the first read. The functions return copies of dictionaries and lists (so a caller
cannot change the cache by accident) and read-only NumPy arrays.
"""

from __future__ import annotations

import copy
import json
import math
import pickle
import warnings
from functools import lru_cache
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from pandas.errors import Pandas4Warning

# backend/app/services/data_pack.py -> backend/data
DATA_DIR: Path = Path(__file__).resolve().parents[2] / "data"

# Columns the sample and replay CSV files carry besides the model columns.
SAMPLE_ID = "_sample_id"
ROW = "_row"
LABEL = "_label"
LABEL_NAMES = {0: "legit", 1: "fraud"}


# ----------------------------------------------------------------------------- JSON files
def _read_json(path: Path) -> Any:
    """Read one JSON file of the pack, with a clear error when the pack has not been built."""
    if not path.exists():
        raise FileNotFoundError(f"{path} is missing: build the data pack with `python scripts/build_data_pack.py`")
    return json.loads(path.read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def _catalog() -> dict:
    """The catalogue, read once (the public function hands out copies)."""
    return _read_json(DATA_DIR / "catalog.json")


def catalog() -> dict:
    """Return the whole catalogue: every dataset with its models, thresholds and Assignment 2 metrics."""
    return copy.deepcopy(_catalog())


def dataset(key: str) -> dict:
    """Return the catalogue entry of one dataset; raises ``KeyError`` for an unknown dataset key."""
    datasets = _catalog()["datasets"]
    if key not in datasets:
        raise KeyError(f"unknown dataset '{key}'; known datasets: {sorted(datasets)}")
    return copy.deepcopy(datasets[key])


@lru_cache(maxsize=None)
def _schema(key: str) -> dict:
    """One dataset's schema file, read once."""
    dataset(key)  # raises KeyError for an unknown key before any file is looked for
    return _read_json(DATA_DIR / "schema" / f"{key}.json")


@lru_cache(maxsize=None)
def _schema_bytes(key: str) -> bytes:
    """One dataset's schema, pickled once.

    The feature builder asks for the schema several times for every row it builds, so a batch of 1,000 payments
    asks tens of thousands of times. Unpickling these bytes gives the same fresh copy as ``copy.deepcopy`` but
    about four times faster, which was most of a batch's run time.
    """
    return pickle.dumps(_schema(key), protocol=pickle.HIGHEST_PROTOCOL)


def schema(key: str) -> dict:
    """Return the input schema of a dataset: ``fields``, the typical row of each table and the table dtypes.

    Every call returns a new copy, so a caller cannot change the cached schema by accident.
    """
    return pickle.loads(_schema_bytes(key))


@lru_cache(maxsize=1)
def _cluster_profiles() -> dict:
    """Cluster profiles, read once."""
    return _read_json(DATA_DIR / "cluster_profiles.json")


def cluster_profiles() -> dict:
    """Return the KMeans group profiles copied from Assignment 2 (``{dataset_key: [group, ...]}``)."""
    return copy.deepcopy(_cluster_profiles())


def manifest() -> dict:
    """Return ``pack_manifest.json``: build time, source commit, row counts and a SHA-256 of each file."""
    return _read_json(DATA_DIR / "pack_manifest.json")


# ----------------------------------------------------------------------------- CSV tables
# Assignment 2's ``utils/tables.py`` (copied unchanged, so it cannot be edited) reads CSVs with
# ``float_precision="round_trip"``, which pandas 3.1 warns is deprecated. The argument is what makes decimals read
# back bit-exact, and the models were validated with it, so the web layer keeps it and hides only this one message.
warnings.filterwarnings("ignore", message="The 'float_precision' argument is deprecated", category=Pandas4Warning)


def _clean(value: Any) -> Any:
    """Turn a NumPy or pandas scalar into a plain Python value; missing values become ``None`` (valid JSON)."""
    if isinstance(value, np.generic):
        value = value.item()
    if isinstance(value, float) and math.isnan(value):
        return None
    if value is pd.NA or value is pd.NaT:
        return None
    return value


def _read_pack_csv(path: Path, table_name: str, key: str) -> pd.DataFrame:
    """Read a sample or replay CSV with the exact column types Assignment 2 recorded for that table.

    The model columns' types come from the schema file (copied from each table's ``meta.json``); the helper
    columns ``_sample_id`` and ``_row`` are always integers (``_label`` is listed in the table dtypes).
    """
    # Imported here, not at module level: the Assignment 2 code lives in backend/ml, which model_registry
    # puts on sys.path (that is the one place that does it).
    from app.services.model_registry import ensure_ml_on_path
    ensure_ml_on_path()
    from utils.tables import read_csv_typed

    if not path.exists():
        raise FileNotFoundError(f"{path} is missing: build the data pack with `python scripts/build_data_pack.py`")
    dtypes = dict(_schema(key)["tables"][table_name]["dtypes"])
    dtypes.update({SAMPLE_ID: "int64", ROW: "int64"})
    return read_csv_typed(path, dtypes)


def _frames_to_payments(frames: dict[str, pd.DataFrame], with_row: bool) -> list[dict]:
    """Turn the row-aligned table frames of one split into a list of payment dictionaries.

    Each payment is ``{"sample_id" | "row", "label", "tables": {"benchmark": {...}, "optimized": {...}}}``.
    The helper columns are removed from the table dictionaries.
    """
    helper = {SAMPLE_ID, ROW, LABEL}
    first = frames["benchmark"]
    payments = []
    for i in range(len(first)):
        tables = {}
        for name, frame in frames.items():
            record = frame.iloc[i]
            tables[name] = {c: _clean(record[c]) for c in frame.columns if c not in helper}
        label = LABEL_NAMES[int(first[LABEL].iloc[i])]
        if with_row:
            payments.append({"row": int(first[ROW].iloc[i]), "label": label, "tables": tables})
        else:
            payments.append({"sample_id": int(first[SAMPLE_ID].iloc[i]), "label": label, "tables": tables})
    return payments


def _load_payments(folder: str, key: str, with_row: bool) -> list[dict]:
    """Read ``<folder>/<key>.csv`` (and ``<key>__optimized.csv`` when the dataset has an optimized table)."""
    entry = _catalog()["datasets"][key]
    frames = {"benchmark": _read_pack_csv(DATA_DIR / folder / f"{key}.csv", "benchmark", key)}
    if entry["tables"].get("optimized"):
        frames["optimized"] = _read_pack_csv(DATA_DIR / folder / f"{key}__optimized.csv", "optimized", key)
        # The two tables must describe the same payments; a mismatch would score one payment with the
        # features of another.
        if not np.array_equal(frames["benchmark"][LABEL].to_numpy(), frames["optimized"][LABEL].to_numpy()):
            raise ValueError(f"{folder}/{key}: the benchmark and optimized tables are not row-aligned")
    return _frames_to_payments(frames, with_row)


@lru_cache(maxsize=None)
def _samples(key: str) -> tuple[dict, ...]:
    """The 60 sample payments of a dataset, read once."""
    dataset(key)
    return tuple(_load_payments("samples", key, with_row=False))


@lru_cache(maxsize=None)
def _replay(key: str) -> tuple[dict, ...]:
    """The replay payments of a dataset, read once."""
    dataset(key)
    return tuple(_load_payments("replay", key, with_row=True))


def samples(key: str) -> list[dict]:
    """Return the dataset's 60 validation sample payments (20 fraud, 40 legitimate), ordered by sample id."""
    return copy.deepcopy(list(_samples(key)))


def sample(key: str, sample_id: int) -> dict:
    """Return one sample payment by its stable id (1-60); raises ``KeyError`` for an unknown id."""
    for payment in _samples(key):
        if payment["sample_id"] == sample_id:
            return copy.deepcopy(payment)
    raise KeyError(f"dataset '{key}' has no sample with id {sample_id}")


def replay(key: str) -> list[dict]:
    """Return the dataset's test-period replay payments in time order (each carries its source ``row``)."""
    return copy.deepcopy(list(_replay(key)))


def replay_view(key: str) -> tuple[dict, ...]:
    """Return the dataset's replay payments as the cached, shared tuple (no copy): read-only by agreement.

    ``replay`` deep-copies up to 3,000 payments on every call (about 0.9 s for Xente), which the live monitor
    would pay each time a stream starts or resumes. The monitor only reads the payments (scoring builds new rows
    from them and never writes to them), so it can use the shared tuple. A caller that wants to change a payment
    must use ``replay`` instead. The first call per dataset reads the file; later calls take microseconds.
    """
    return _replay(key)


# ----------------------------------------------------------------------------- validation scores
@lru_cache(maxsize=None)
def _validation_scores(key: str) -> dict[str, np.ndarray]:
    """Load ``validation_scores/<key>.npz`` once and freeze the arrays."""
    dataset(key)
    path = DATA_DIR / "validation_scores" / f"{key}.npz"
    if not path.exists():
        raise FileNotFoundError(f"{path} is missing: build the data pack with `python scripts/build_data_pack.py`")
    with np.load(path) as archive:
        arrays = {name: archive[name] for name in archive.files}
    for array in arrays.values():
        array.setflags(write=False)  # shared between callers, so nobody may change them
    return arrays


def validation_scores(key: str) -> dict[str, np.ndarray]:
    """Return ``label`` plus one float32 score array per model key, covering the whole validation split."""
    return dict(_validation_scores(key))


def clear_cache() -> None:
    """Forget everything read so far (used after the data pack is rebuilt, and by tests)."""
    for cached in (_catalog, _schema, _cluster_profiles, _samples, _replay, _validation_scores):
        cached.cache_clear()
