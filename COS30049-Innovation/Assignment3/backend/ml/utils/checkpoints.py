"""Save and load trained models in checkpoint/."""

from __future__ import annotations

import re
import sys
from pathlib import Path

import joblib
import xgboost

from utils.paths import CHECKPOINT_DIR

if sys.platform == "win32":
    # XGBoost stores a saved model's random-number state as decimal text on macOS but reads it as hex on
    # Windows, so models trained on a Mac fail with "input stream corrupted". Only further training uses
    # that state, so converting it leaves every score unchanged.
    _RNG_STATE = re.compile(rb"(L\x00{7}\x09rng_stateSL)(.{8})", re.DOTALL)
    _load_booster = xgboost.Booster.__setstate__

    def _load_booster_with_hex_rng_state(booster, state):
        raw = state["handle"]
        found = _RNG_STATE.search(raw) if raw else None
        if found:
            end = found.end() + int.from_bytes(found[2], "big")
            words = bytes(raw[found.end():end]).split()
            if all(word.isdigit() for word in words):
                text = b" ".join(b"%x" % int(word) for word in words)
                state["handle"] = raw[:found.start()] + found[1] + len(text).to_bytes(8, "big") + text + raw[end:]
        _load_booster(booster, state)

    xgboost.Booster.__setstate__ = _load_booster_with_hex_rng_state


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
