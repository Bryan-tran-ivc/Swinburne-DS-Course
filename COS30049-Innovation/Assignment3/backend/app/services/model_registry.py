"""Load and score every Assignment 2 model (lazily, cached) for the web layer.

The models are the ones trained in Assignment 2 and are served unchanged: the saved ``.joblib`` files in
``backend/ml/checkpoint/`` are loaded with the Assignment 2 classes (``training_model.models.FraudModel``), and each
score is computed exactly as ``training_model/predict.py`` computes it, so the scores are identical.

Which models exist for a dataset, with their thresholds, comes from the data pack's catalogue
(``data_pack.dataset(key)["models"]``). This module knows how to *run* each kind:

* ``benchmark``: a ``FraudModel`` (Logistic Regression, Random Forest, XGBoost, LightGBM, KMeans, Isolation Forest);
* ``optimized_ieee_cis``: the XGBoost / LightGBM / CatBoost models on client features and their equal-weight blend;
* ``optimized_xente``: the tuned Random Forest on one-hot categories and the amount;
* ``amount_gap``: XGBoost with the gap between the actual and the expected amount as an extra input;
* ``regressor``: the Random Forest that predicts the expected amount (money, not a fraud score).

Models are loaded the first time they are used and then kept in memory, so the server starts fast.
"""

from __future__ import annotations

import sys
import threading
from pathlib import Path

import numpy as np
import pandas as pd

from app.services import data_pack

# backend/app/services/model_registry.py -> backend/ml (the copy of Assignment 2's code and checkpoints)
ML_DIR: Path = Path(__file__).resolve().parents[2] / "ml"
CHECKPOINT_DIR: Path = ML_DIR / "checkpoint"

_ready = False                    # has the Assignment 2 code been made importable yet?
_ready_lock = threading.Lock()


class ModelUnavailable(RuntimeError):
    """A model file is missing or could not be loaded (the web layer answers HTTP 503)."""


def ensure_ml_on_path() -> None:
    """Put ``backend/ml`` on ``sys.path`` so the Assignment 2 packages import (the single place that does it).

    The saved models are pickles that refer to classes by module name (``training_model.models.FraudModel``), so
    that package must be importable under exactly that name. ``tests/conftest.py`` does the same for the tests.
    """
    path = str(ML_DIR)
    if path not in sys.path:
        sys.path.insert(0, path)


def _prepare() -> None:
    """Make Assignment 2's code importable and apply its XGBoost fix, once.

    Importing ``utils.checkpoints`` patches ``xgboost.Booster`` so that XGBoost models trained on a Mac load on
    Windows. It must happen before any model is unpickled.
    """
    global _ready
    with _ready_lock:
        if _ready:
            return
        ensure_ml_on_path()
        import utils.checkpoints  # noqa: F401  (imported for its side effect)
        _ready = True


def load_checkpoint(relative_path: str):
    """Unpickle one checkpoint file; a missing or unreadable file raises ``ModelUnavailable``."""
    _prepare()
    import joblib
    path = CHECKPOINT_DIR / relative_path
    if not path.exists():
        raise ModelUnavailable(f"model file {relative_path} is missing from {CHECKPOINT_DIR}")
    try:
        return joblib.load(path)
    except Exception as error:  # a corrupt file or a missing package; the caller only needs to know it failed
        raise ModelUnavailable(f"model file {relative_path} could not be loaded: {error}") from error


def _columns(frame: pd.DataFrame, columns: list[str], what: str) -> pd.DataFrame:
    """Select the model's columns from a table, with a clear error when some are absent (no silent fallback)."""
    missing = [c for c in columns if c not in frame.columns]
    if missing:
        raise KeyError(f"{what}: the table lacks {len(missing)} required column(s), for example {missing[:5]}")
    return frame[columns]


def _table(tables: dict[str, pd.DataFrame], name: str, what: str) -> pd.DataFrame:
    """Get the named table (``benchmark`` or ``optimized``) from the tables dictionary, or fail clearly."""
    if name not in tables:
        raise KeyError(f"{what} needs the '{name}' table, but only {sorted(tables)} were given")
    return tables[name]


# ----------------------------------------------------------------------------- scorers
class _Scorer:
    """One loaded model: knows its table, its alert threshold and how to score a table."""

    table: str = "benchmark"
    threshold: float | None = None

    def __init__(self, label: str):
        self.label = label  # "dataset/model", used in error messages

    def score(self, tables: dict[str, pd.DataFrame]) -> np.ndarray:
        """Return one score per row of the table this model reads."""
        raise NotImplementedError


class _BenchmarkScorer(_Scorer):
    """A ``FraudModel`` from ``run_benchmark.py``: preprocessing and estimator in one object."""

    def __init__(self, label: str, saved: dict):
        super().__init__(label)
        self.model = saved["model"]
        self.columns = saved["num_cols"] + saved["cat_cols"]
        self.threshold = float(saved["threshold"])

    def score(self, tables: dict[str, pd.DataFrame]) -> np.ndarray:
        frame = _columns(_table(tables, self.table, self.label), self.columns, self.label)
        return self.model.score(frame)

    def cluster_group(self, tables: dict[str, pd.DataFrame]) -> np.ndarray:
        """1-based index of the nearest KMeans group (the same group numbers as Assignment 2's cluster profiles)."""
        frame = _columns(_table(tables, self.table, self.label), self.columns, self.label)
        features = np.asarray(self.model.prep.transform(frame), dtype=np.float32)
        distances = self.model.est.km_.transform(features)  # distance to every group centre
        return distances.argmin(axis=1) + 1


class _BlendScorer(_Scorer):
    """IEEE-CIS client-feature models: one member (XGBoost, LightGBM or CatBoost) or their equal-weight blend."""

    table = "optimized"
    MEMBERS = ("XGBoost", "LightGBM", "CatBoost")  # the order in which predict.py averages them
    BLEND = "Blend (equal weights)"

    def __init__(self, label: str, saved: dict, member: str):
        super().__init__(label)
        if member not in self.MEMBERS + (self.BLEND,):
            raise ValueError(f"{label}: unknown blend member '{member}'")
        from training_model.optimized_models import catboost_input  # Assignment 2 helper, same code path
        self._catboost_input = catboost_input
        self.models = saved["models"]
        self.features = saved["features"]
        self.cat_cols = saved["catboost_cat_cols"]
        self.member = member
        self.threshold = float(saved["thresholds"][member])

    def score(self, tables: dict[str, pd.DataFrame]) -> np.ndarray:
        X = _columns(_table(tables, self.table, self.label), self.features, self.label)
        parts = {"XGBoost": lambda: self.models["XGBoost"].predict_proba(X)[:, 1],
                 "LightGBM": lambda: self.models["LightGBM"].predict_proba(X)[:, 1],
                 # CatBoost needs whole numbers in its category columns (missing = -999)
                 "CatBoost": lambda: self.models["CatBoost"].predict_proba(self._catboost_input(X, self.cat_cols))[:, 1]}
        if self.member in parts:
            return parts[self.member]()  # only the member that was asked for is run
        return np.mean([parts[name]() for name in self.MEMBERS], axis=0)


class _TunedForestScorer(_Scorer):
    """Xente tuned Random Forest: one-hot categories followed by Amount and Value."""

    table = "optimized"

    def __init__(self, label: str, saved: dict, member: str):
        super().__init__(label)
        self.estimator = saved["models"][member]
        self.encoder = saved["encoder"]
        self.category_cols = saved["category_cols"]
        self.number_cols = saved["number_cols"]
        self.threshold = float(saved["thresholds"][member])

    def score(self, tables: dict[str, pd.DataFrame]) -> np.ndarray:
        frame = _table(tables, self.table, self.label)
        cats = _columns(frame, self.category_cols, self.label).astype(str)
        nums = _columns(frame, self.number_cols, self.label).to_numpy(dtype="float64")
        return self.estimator.predict_proba(np.hstack([self.encoder.transform(cats), nums]))[:, 1]


class _RegressorScorer(_Scorer):
    """The Random Forest that predicts the expected log(1 + amount) of a customer's next normal payment."""

    def __init__(self, label: str, saved: dict):
        super().__init__(label)
        self.pipeline = saved["model"]
        self.columns = saved["num_cols"] + saved["cat_cols"]
        self.target = saved["target"]

    def expected_log_amount(self, tables: dict[str, pd.DataFrame]) -> np.ndarray:
        """Expected ``log1p(amount)``, as the pipeline predicts it."""
        return self.pipeline.predict(_columns(_table(tables, self.table, self.label), self.columns, self.label))

    def score(self, tables: dict[str, pd.DataFrame]) -> np.ndarray:
        """Expected amount in money units (``expm1`` undoes the log scale)."""
        return np.expm1(self.expected_log_amount(tables))


class _AmountGapScorer(_Scorer):
    """XGBoost with ``amount_gap`` (actual minus expected log amount) as one more input."""

    def __init__(self, label: str, saved: dict, regressor: _RegressorScorer):
        super().__init__(label)
        self.model = saved["model"]
        self.columns = saved["num_cols"] + saved["cat_cols"]  # includes "amount_gap"
        self.threshold = float(saved["threshold"])
        self.regressor = regressor

    def score(self, tables: dict[str, pd.DataFrame]) -> np.ndarray:
        frame = _table(tables, self.table, self.label)
        # Same construction as training_model/expected_amount.py: the actual log amount is the regressor's target
        # column, read as 64-bit, minus the regressor's prediction.
        actual = _columns(frame, [self.regressor.target], self.label)[self.regressor.target].to_numpy(dtype="float64")
        features = frame.assign(amount_gap=actual - self.regressor.expected_log_amount(tables))
        return self.model.score(_columns(features, self.columns, self.label))


# ----------------------------------------------------------------------------- cache
_scorers: dict[tuple[str, str], _Scorer] = {}
_load_lock = threading.RLock()  # re-entrant: loading an amount-gap model loads its regressor too


def _entry(key: str, model_key: str) -> dict:
    """The catalogue entry of one model; raises ``KeyError`` for an unknown dataset or model."""
    for entry in data_pack.dataset(key)["models"]:
        if entry["key"] == model_key:
            return entry
    raise KeyError(f"dataset '{key}' has no model '{model_key}'")


def _scorer(key: str, model_key: str) -> _Scorer:
    """Return the cached scorer for a model, loading it from its checkpoint on first use."""
    cache_key = (key, model_key)
    with _load_lock:
        if cache_key in _scorers:
            return _scorers[cache_key]
        entry = _entry(key, model_key)
        label = f"{key}/{model_key}"
        saved = load_checkpoint(entry["checkpoint"])
        source = entry["source"]
        if source == "benchmark":
            scorer: _Scorer = _BenchmarkScorer(label, saved)
        elif source == "optimized_ieee_cis":
            scorer = _BlendScorer(label, saved, entry["member"])
        elif source == "optimized_xente":
            scorer = _TunedForestScorer(label, saved, entry["member"])
        elif source == "regressor":
            scorer = _RegressorScorer(label, saved)
        elif source == "amount_gap":
            regressor = _scorer(key, entry["regressor"])
            assert isinstance(regressor, _RegressorScorer)
            scorer = _AmountGapScorer(label, saved, regressor)
        else:
            raise ModelUnavailable(f"{label}: unknown model source '{source}'")
        _scorers[cache_key] = scorer
        return scorer


# ----------------------------------------------------------------------------- public functions
def models(key: str) -> list[dict]:
    """Return the catalogue entries of a dataset's models (classifiers, clustering, anomaly and the regressor)."""
    return data_pack.dataset(key)["models"]


def _score_models(key: str) -> list[dict]:
    """The dataset's models that produce a fraud score (everything except the expected-amount regressor)."""
    return [m for m in models(key) if m["family"] != "regression"]


def score(key: str, model_key: str, tables: dict[str, pd.DataFrame]) -> np.ndarray:
    """Score every row of the table(s) with one model; returns one float per row (higher = more suspicious)."""
    entry = _entry(key, model_key)
    if entry["family"] == "regression":
        raise KeyError(f"'{model_key}' predicts an amount, not a fraud score: use expected_amount()")
    # Some models return 32-bit floats; widening to 64 bits changes no value but gives callers one type.
    return np.asarray(_scorer(key, model_key).score(tables), dtype="float64")


def score_all(key: str, tables: dict[str, pd.DataFrame]) -> dict[str, np.ndarray]:
    """Score the rows with every model of the dataset; returns ``{model_key: scores}``."""
    return {m["key"]: score(key, m["key"], tables) for m in _score_models(key)}


def _regressor_key(key: str) -> str | None:
    """Model key of the dataset's expected-amount regressor, or None when it has none."""
    for m in models(key):
        if m["family"] == "regression":
            return m["key"]
    return None


def expected_amount(key: str, tables: dict[str, pd.DataFrame]) -> np.ndarray | None:
    """Expected amount in the dataset's money units, one per row; None when the dataset has no regressor."""
    model_key = _regressor_key(key)
    if model_key is None:
        return None
    scorer = _scorer(key, model_key)
    assert isinstance(scorer, _RegressorScorer)
    return scorer.score(tables)


def cluster_group(key: str, tables: dict[str, pd.DataFrame]) -> np.ndarray | None:
    """1-based KMeans group of each row (numbered as in Assignment 2's cluster profiles); None without KMeans."""
    if not any(m["key"] == "kmeans" for m in models(key)):
        return None
    scorer = _scorer(key, "kmeans")
    assert isinstance(scorer, _BenchmarkScorer)
    return scorer.cluster_group(tables)


def risk_level(key: str, model_key: str, score: float) -> str:
    """Risk level of one score: ``low`` below the threshold, ``high`` from ``high_threshold``, else ``medium``."""
    entry = _entry(key, model_key)
    if entry.get("threshold") is None:
        raise KeyError(f"'{model_key}' has no alert threshold")
    if score < entry["threshold"]:
        return "low"
    return "high" if score >= entry["high_threshold"] else "medium"


def loaded() -> list[str]:
    """Names (``dataset/model``) of the models currently held in memory."""
    with _load_lock:
        return sorted(f"{k}/{m}" for k, m in _scorers)


def threshold(key: str, model_key: str) -> float:
    """The alert threshold stored in the model's checkpoint (loads the model); used to build the catalogue."""
    value = _scorer(key, model_key).threshold
    if value is None:
        raise KeyError(f"'{model_key}' has no alert threshold")
    return value


def unload_all() -> None:
    """Drop every cached model (used by tests and the build script to free memory)."""
    with _load_lock:
        _scorers.clear()
