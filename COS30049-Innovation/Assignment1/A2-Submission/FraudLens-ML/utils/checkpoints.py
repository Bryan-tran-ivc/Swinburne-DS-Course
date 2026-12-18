"""Save and load trained models in checkpoint/."""

from __future__ import annotations

import re
from pathlib import Path

import joblib

from utils.paths import CHECKPOINT_DIR


def slug(text: str) -> str:
    """'Random Forest (grid search)' -> 'random_forest_grid_search'."""
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")


def save_model(obj, folder: str, name: str) -> Path:
    """Write obj to checkpoint/<folder>/<name>.joblib and return the path."""
    path = CHECKPOINT_DIR / folder / f"{slug(name)}.joblib"
    path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(obj, path, compress=3)
    return path


def load_model(folder: str, name: str):
    """Read a model saved by save_model."""
    return joblib.load(CHECKPOINT_DIR / folder / f"{slug(name)}.joblib")
