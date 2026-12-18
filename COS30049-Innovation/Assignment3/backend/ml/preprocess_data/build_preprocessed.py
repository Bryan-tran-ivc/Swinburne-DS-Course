"""Clean and split every dataset once, and save the tables to preprocessed_df/ as CSV.

Each dataset gets its own folder:
  preprocessed_df/<dataset>/train.csv   features plus the label column "_label" (1 = fraud)
  preprocessed_df/<dataset>/val.csv
  preprocessed_df/<dataset>/test.csv
  preprocessed_df/<dataset>/meta.json   column types, feature lists, split rule and dropped columns

Rows stay in time order, and every row of val.csv comes after every row of train.csv
(the same for test.csv). Training reads these tables instead of the raw files. Run this
again after changing data_loaders.py, or the training run keeps using the old tables.

Usage:
  python preprocess_data/build_preprocessed.py                       # every dataset
  python preprocess_data/build_preprocessed.py --datasets ulb xente  # a subset
"""

from __future__ import annotations

import argparse
import gc
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))  # lets this script import the other project folders

import pandas as pd

from preprocess_data import data_loaders as dl
from utils.paths import PREPROCESSED_DIR
from utils.tables import LABEL, load_parts, save_parts

PARTS = ("train", "val", "test")


def save_split(key: str, split: dl.Split) -> Path:
    """Write one dataset's train/val/test tables (features + label) to preprocessed_df/<key>/."""
    parts = {}
    for part in PARTS:
        X = getattr(split, f"X_{part}").reset_index(drop=True)
        label = pd.Series(getattr(split, f"y_{part}"), name=LABEL)
        parts[part] = pd.concat([X, label], axis=1)  # one join, instead of inserting into a wide table
    meta = {"name": split.name, "kind": split.kind, "source": split.source,
            "num_cols": split.num_cols, "cat_cols": split.cat_cols,
            "split_rule": split.split_rule, "dropped": split.dropped}
    return save_parts(PREPROCESSED_DIR / key, parts, meta)


def load_split(key: str) -> dl.Split:
    """Rebuild the Split object from the saved CSV tables."""
    parts, meta = load_parts(PREPROCESSED_DIR / key)
    arrays = {}
    for part in PARTS:
        df = parts[part]
        arrays[f"y_{part}"] = df.pop(LABEL).to_numpy()
        arrays[f"X_{part}"] = df
    return dl.Split(meta["name"], meta["kind"], meta["source"],
                    arrays["X_train"], arrays["y_train"], arrays["X_val"], arrays["y_val"],
                    arrays["X_test"], arrays["y_test"], meta["num_cols"], meta["cat_cols"],
                    meta["split_rule"], meta["dropped"])


def get_split(key: str) -> dl.Split:
    """Read the saved tables, building and saving them first if they are missing."""
    if (PREPROCESSED_DIR / key / "meta.json").exists():
        return load_split(key)
    print(f"{key}: no tables in preprocessed_df/ yet, building them from dataset/", flush=True)
    split = dl.LOADERS[key]()
    save_split(key, split)
    return split


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--datasets", nargs="*", default=dl.REAL + dl.SYNTHETIC)
    args = ap.parse_args()
    for key in args.datasets:
        t0 = time.time()
        split = dl.LOADERS[key]()          # clean, add history features, split by time
        out = save_split(key, split)
        s = split.summary()
        print(f"{split.name}: train {s['train_rows']:,} | val {s['val_rows']:,} | test {s['test_rows']:,} | "
              f"{s['features']} features -> {out.relative_to(ROOT)} ({time.time() - t0:.0f}s)", flush=True)
        del split
        gc.collect()


if __name__ == "__main__":
    main()
