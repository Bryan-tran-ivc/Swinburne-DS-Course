"""Save and load data tables as plain CSV files that read back exactly as they were written.

A CSV file does not remember column types (float32, text, integers), so each folder also
gets a meta.json that records them. load_parts uses it to restore every column, which
means a model trained on reloaded data gives the same results as one trained in memory.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

LABEL = "_label"  # name of the fraud label column (1 = fraud, 0 = legitimate) in every table
TEXT_TYPES = ("object", "str", "string")


def save_parts(folder: Path, parts: dict[str, pd.DataFrame], meta: dict) -> Path:
    """Write each table to <folder>/<name>.csv and the column types plus meta to meta.json."""
    folder.mkdir(parents=True, exist_ok=True)
    first = next(iter(parts.values()))
    dtypes = {}
    for c in first.columns:
        if isinstance(first[c].dtype, pd.CategoricalDtype):
            raise TypeError(f"column {c}: category columns are not supported; store them as text")
        dtypes[c] = str(first[c].dtype)
    for name, df in parts.items():
        assert list(df.columns) == list(first.columns), f"{name}: columns differ from the first table"
        df.to_csv(folder / f"{name}.csv", index=False)  # missing values are written as empty cells
    meta = {**meta, "files": [f"{n}.csv" for n in parts], "rows": {n: len(df) for n, df in parts.items()},
            "dtypes": dtypes, "saved_utc": datetime.now(timezone.utc).isoformat()}
    (folder / "meta.json").write_text(json.dumps(meta, indent=2))
    return folder


def read_csv_typed(path: Path, dtypes: dict[str, str]) -> pd.DataFrame:
    """Read one CSV and give each listed column its recorded type. Columns not listed are left as read."""
    text_cols = [c for c, d in dtypes.items() if d in TEXT_TYPES]
    df = pd.read_csv(path,
                     dtype={c: str for c in text_cols},       # keep codes like "007" as text
                     keep_default_na=False, na_values=[""],  # only empty cells are missing
                     float_precision="round_trip")          # read decimals back exactly
    for c, d in dtypes.items():
        if c not in df.columns:
            continue
        if d == "object":
            df[c] = df[c].astype(object)
        elif str(df[c].dtype) != d:
            df[c] = df[c].astype(d)
    return df


def load_parts(folder: Path) -> tuple[dict[str, pd.DataFrame], dict]:
    """Read every table listed in <folder>/meta.json and restore the original column types."""
    meta = json.loads((folder / "meta.json").read_text())
    parts = {Path(f).stem: read_csv_typed(folder / f, meta["dtypes"]) for f in meta["files"]}
    return parts, meta
