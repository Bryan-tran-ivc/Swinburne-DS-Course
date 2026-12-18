"""Model definitions for the FraudLens comparison.

Plan models (change request 4): Logistic Regression (baseline), Random Forest,
XGBoost (supervised) and KMeans (unsupervised, distance to the group centre).
Additional models (named in change request 2 of the plan, re-added here):
LightGBM (supervised) and Isolation Forest (unsupervised).

Every model is a scikit-learn Pipeline whose preprocessing is fitted on the
training data only. Each model exposes a fraud score through `score(X)`:
higher means more likely fraud.
"""

from __future__ import annotations

import numpy as np
from sklearn.base import BaseEstimator
from sklearn.cluster import KMeans
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import IsolationForest, RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import silhouette_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, OrdinalEncoder, StandardScaler

SEED = 42

PLAN_MODELS = ["logistic_regression", "random_forest", "xgboost", "kmeans"]
EXTRA_MODELS = ["lightgbm", "isolation_forest"]
ALL_MODELS = PLAN_MODELS + EXTRA_MODELS

MODEL_INFO = {
    "logistic_regression": ("Logistic Regression", "supervised", "plan (baseline)"),
    "random_forest": ("Random Forest", "supervised", "plan"),
    "xgboost": ("XGBoost", "supervised", "plan"),
    "kmeans": ("KMeans (distance score)", "unsupervised", "plan"),
    "lightgbm": ("LightGBM", "supervised", "additional (plan CR2)"),
    "isolation_forest": ("Isolation Forest", "unsupervised", "additional (plan CR2)"),
}


# ---------------------------------------------------------------- preprocessing
def linear_prep(num_cols, cat_cols):
    """Median impute + scale numbers; one-hot categories (rare ones grouped)."""
    parts = [("num", Pipeline([("impute", SimpleImputer(strategy="median")),
                               ("scale", StandardScaler())]), num_cols)]
    if cat_cols:
        parts.append(("cat", Pipeline([
            ("impute", SimpleImputer(strategy="constant", fill_value="missing")),
            ("onehot", OneHotEncoder(handle_unknown="infrequent_if_exist", max_categories=30,
                                     sparse_output=False, dtype=np.float32))]), cat_cols))
    return ColumnTransformer(parts, remainder="drop", verbose_feature_names_out=False)


def tree_prep(num_cols, cat_cols, impute=False):
    """Numbers as they are (missing values kept for models that handle them);
    categories as integer codes, unseen or missing -> -1."""
    num = SimpleImputer(strategy="median") if impute else "passthrough"
    parts = [("num", num, num_cols)]
    if cat_cols:
        parts.append(("cat", OrdinalEncoder(handle_unknown="use_encoded_value", unknown_value=-1,
                                            encoded_missing_value=-1, dtype=np.float32), cat_cols))
    return ColumnTransformer(parts, remainder="drop", verbose_feature_names_out=False)


# ---------------------------------------------------------------- unsupervised scorers
class KMeansDistanceScorer(BaseEstimator):
    """KMeans on unlabelled training data. The fraud score is the distance to the
    nearest group centre divided by that group's median training distance, so
    a transaction far from its behaviour group gets a high score.
    The number of groups is chosen by silhouette score on a training sample."""

    def __init__(self, k_grid=(3, 4, 5, 6, 8, 10), sample=20000, fit_rows=300000, seed=SEED):
        self.k_grid = k_grid
        self.sample = sample
        self.fit_rows = fit_rows
        self.seed = seed

    def fit(self, X, y=None):
        rng = np.random.default_rng(self.seed)
        X = np.asarray(X, dtype=np.float32)
        idx = rng.choice(len(X), size=min(self.sample, len(X)), replace=False)
        Xs = X[idx]
        best_k, best_s, self.silhouette_ = None, -1.0, {}
        for k in self.k_grid:
            km = KMeans(n_clusters=k, n_init=4, random_state=self.seed).fit(Xs)
            s = silhouette_score(Xs, km.labels_, sample_size=min(5000, len(Xs)), random_state=self.seed)
            self.silhouette_[k] = float(s)
            if s > best_s:
                best_k, best_s = k, s
        self.k_ = best_k
        fit_idx = rng.choice(len(X), size=min(self.fit_rows, len(X)), replace=False)
        self.km_ = KMeans(n_clusters=best_k, n_init=4, random_state=self.seed).fit(X[fit_idx])
        d = self._dist(X[fit_idx])
        lab = self.km_.labels_
        self.scale_ = np.array([np.median(d[lab == c]) if np.any(lab == c) else 1.0
                                for c in range(best_k)], dtype=np.float64)
        self.scale_[self.scale_ <= 0] = 1.0
        return self

    def _dist(self, X):
        D = self.km_.transform(X)
        return D.min(axis=1)

    def score(self, X):
        X = np.asarray(X, dtype=np.float32)
        D = self.km_.transform(X)
        c = D.argmin(axis=1)
        return D[np.arange(len(X)), c] / self.scale_[c]


class IsolationForestScorer(BaseEstimator):
    def __init__(self, n_estimators=200, seed=SEED):
        self.n_estimators = n_estimators
        self.seed = seed

    def fit(self, X, y=None):
        self.if_ = IsolationForest(n_estimators=self.n_estimators, random_state=self.seed, n_jobs=-1).fit(X)
        return self

    def score(self, X):
        return -self.if_.score_samples(X)


# ---------------------------------------------------------------- factory
class FraudModel:
    """Wraps a preprocessing step and an estimator behind fit/score."""

    def __init__(self, key, prep, est, supervised):
        self.key, self.prep, self.est, self.supervised = key, prep, est, supervised

    def fit(self, X, y):
        Xt = self.prep.fit_transform(X)
        if self.supervised:
            self.est.fit(Xt, y)
        else:
            self.est.fit(Xt)  # labels are not used
        return self

    def score(self, X):
        Xt = self.prep.transform(X)
        if self.supervised:
            return self.est.predict_proba(Xt)[:, 1]
        return self.est.score(Xt)

    def extra(self):
        if self.key == "kmeans":
            return {"k": int(self.est.k_), "silhouette": self.est.silhouette_}
        return {}


def build(key, num_cols, cat_cols, y_train):
    pos = max(int(np.sum(y_train)), 1)
    neg = len(y_train) - pos
    # Class weight for the rare fraud class in the boosted models (training data only).
    # sqrt(neg/pos) was chosen on validation PR-AUC (no test data): the full ratio made
    # LightGBM unstable on ULB and Xente (hundreds of legit rows per fraud) and gave
    # XGBoost no gain. Logistic Regression and Random Forest use 'balanced' weights.
    spw = float(np.sqrt(neg / pos))

    if key == "logistic_regression":
        return FraudModel(key, linear_prep(num_cols, cat_cols),
                          LogisticRegression(class_weight="balanced", max_iter=3000, C=1.0), True)
    if key == "random_forest":
        return FraudModel(key, tree_prep(num_cols, cat_cols),
                          RandomForestClassifier(n_estimators=200, min_samples_leaf=2,
                                                 class_weight="balanced_subsample",
                                                 n_jobs=-1, random_state=SEED), True)
    if key == "xgboost":
        from xgboost import XGBClassifier
        return FraudModel(key, tree_prep(num_cols, cat_cols),
                          XGBClassifier(n_estimators=400, learning_rate=0.05, max_depth=6,
                                        subsample=0.8, colsample_bytree=0.8, tree_method="hist",
                                        scale_pos_weight=spw, eval_metric="aucpr",
                                        n_jobs=-1, random_state=SEED), True)
    if key == "lightgbm":
        from lightgbm import LGBMClassifier
        return FraudModel(key, tree_prep(num_cols, cat_cols),
                          # min_child_weight and reg_lambda match XGBoost's defaults; LightGBM's
                          # own defaults (1e-3 and 0) let leaf values explode with few frauds.
                          LGBMClassifier(n_estimators=400, learning_rate=0.05, num_leaves=63,
                                         subsample=0.8, subsample_freq=1, colsample_bytree=0.8,
                                         min_child_weight=1.0, reg_lambda=1.0,
                                         scale_pos_weight=spw, n_jobs=-1, random_state=SEED,
                                         verbose=-1), True)
    if key == "kmeans":
        return FraudModel(key, linear_prep(num_cols, cat_cols), KMeansDistanceScorer(), False)
    if key == "isolation_forest":
        return FraudModel(key, tree_prep(num_cols, cat_cols, impute=True), IsolationForestScorer(), False)
    raise KeyError(key)
