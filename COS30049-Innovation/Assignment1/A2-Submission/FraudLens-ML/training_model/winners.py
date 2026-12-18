"""Winning competition methods, rebuilt and tested on the FraudLens splits.

Only two of our datasets come from public competitions:

IEEE-CIS (Kaggle "IEEE-CIS Fraud Detection", 2019)
    1st place: team FraudSquad, Chris Deotte and Konstantin Yakovlev.
    Sources: "1st Place Solution - Part 1" and "Part 2" (Kaggle discussions
    111284 and 111308), Deotte's notebook "XGB Fraud with Magic - [0.9600]",
    and Yakovlev's notebooks "IEEE - Lgbm with GroupKFold CV" and
    "IEEE - Catboost baseline with GroupKFold CV".
    This file reimplements the published method; it does not copy their code.
    What it rebuilds:
      * the client ID: card1 + addr1 + the day the card began (day - D1),
      * features averaged, spread and counted per client, after which the ID
        itself is dropped (the model never sees it),
      * D columns turned into points in time, frequency encodings, combined
        card/address columns, the reduced V-column set and the columns the
        team removed after their "time consistency" test,
      * XGBoost (Deotte's settings), LightGBM and CatBoost (Yakovlev's
        settings), blended with equal weights,
      * post-processing: each prediction replaced by its client's average.
    Differences: LightGBM and CatBoost are trained on Deotte's feature set
    (Yakovlev engineered his own); the client ID for post-processing is
    card1+addr1+D1n (Yakovlev used a finer ID from a separate script);
    training uses our time split with early stopping on our validation set.

    Two versions are run:
      "as published" - encodings, client features and post-processing use all
          rows at once, as in the competition (train and test together). On a
          time split this uses later transactions, which breaks the project
          plan's rule 3 (use only what is known when a transaction is scored).
      "history only" - the same features computed from each transaction and
          those before it, and post-processing that averages only earlier
          predictions and earlier known labels. This version follows the plan.

Xente (Zindi "Xente Fraud Detection Challenge", 2019)
    1st place (Alexander Ageev) published no code or method: Zindi's winners
    post says only that he explored the data by hand and built unusual
    features, and Zindi's rules transfer winning code to Zindi. The two
    methods that are described are rebuilt instead:
      2nd place (Dmitry Fedotov): train only on transactions of 150,000 or
          more, with customer ID, day, hour, minute, weekday and the date as
          features; he tried XGBoost, CatBoost, LightGBM, KNN, Random Forest,
          Decision Tree and QDA without saying which won, so all are run and
          the best on validation is marked. His perfect leaderboard score came
          from probing 18 test rows, which is not a model and is not rebuilt.
      3rd place (Rose Wambui): one-hot categories, Random Forest and XGBoost
          tuned with grid search (she reports Random Forest was better).

Every method here uses the same time split, threshold rule (best F1 on
validation) and single test pass as the main benchmark.

Usage:
  python training_model/winners.py --run ieee xente
  python training_model/winners.py --report

Trained models are saved to checkpoint/winners_ieee_cis/ and checkpoint/winners_xente/.
The feature tables are saved to preprocessed_df/ieee_cis_fraudsquad_<version>/ and
preprocessed_df/xente_competition/ the first time they are built, so later runs (and anyone
with only the processed data) can train without the raw files in dataset/.
"""

from __future__ import annotations

import argparse
import gc
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))  # lets this script import the other project folders

import numpy as np
import pandas as pd

from evaluation import metrics as ev
from preprocess_data import data_loaders as dl
from utils.checkpoints import save_model
from utils.paths import CHECKPOINT_DIR, DATASET_DIR, PREPROCESSED_DIR
from utils.paths import RESULTS_DIR as OUT
from utils.tables import LABEL, load_parts, save_parts

# The feature table is built one column at a time; pandas warns about that, harmlessly.
import warnings
warnings.filterwarnings("ignore", category=pd.errors.PerformanceWarning)

RUNS = OUT / "winners_runs.jsonl"
CATBOOST_LOGS = str(CHECKPOINT_DIR / "catboost_info")  # CatBoost's own training logs
SEED = 42

# ======================================================================= IEEE-CIS
# V columns kept by the team's correlation analysis of the V block
# (Deotte, "EDA for Columns V and ID"); the rest were judged redundant.
V_KEEP = sorted({
    1, 3, 4, 6, 8, 11, 13, 14, 17, 20, 23, 26, 27, 30, 36, 37, 40, 41, 44, 47, 48, 54, 56, 59, 62,
    65, 67, 68, 70, 76, 78, 80, 82, 86, 88, 89, 91, 107, 108, 111, 115, 117, 120, 121, 123, 124,
    127, 129, 130, 136, 138, 139, 142, 147, 156, 160, 162, 165, 166, 169, 171, 173, 175, 176, 178,
    180, 182, 185, 187, 188, 198, 203, 205, 207, 209, 210, 215, 218, 220, 221, 223, 224, 226, 228,
    229, 234, 235, 238, 240, 250, 252, 253, 257, 258, 260, 261, 264, 266, 267, 271, 274, 277, 281,
    283, 284, 285, 286, 289, 291, 294, 296, 297, 301, 303, 305, 307, 309, 310, 314, 320,
})
BASE_COLS = (["TransactionID", "isFraud", "TransactionDT", "TransactionAmt", "ProductCD"]
             + [f"card{i}" for i in range(1, 7)]
             + ["addr1", "addr2", "dist1", "dist2", "P_emaildomain", "R_emaildomain"]
             + [f"C{i}" for i in range(1, 15)] + [f"D{i}" for i in range(1, 16)] + [f"M{i}" for i in range(1, 10)])
# D columns the team turned into points in time (D - day); D1, D2, D3, D5, D9 stay as they are.
D_TO_POINT = [4, 6, 7, 8, 10, 11, 12, 13, 14, 15]
# Removed by the team: mostly-missing D columns and columns that failed "time consistency".
DROP = (["TransactionID", "TransactionDT", "D6", "D7", "D8", "D9", "D12", "D13", "D14",
         "C3", "M5", "id_08", "id_33", "card4", "id_07", "id_14", "id_21", "id_30", "id_32", "id_34"]
        + [f"id_{i}" for i in range(22, 28)])
# Columns CatBoost treats as categories in Yakovlev's baseline.
CAT_COLS = ["ProductCD", "M4", "card1", "card2", "card3", "card4", "card5", "card6",
            "addr1", "addr2", "dist1", "dist2", "P_emaildomain", "R_emaildomain"]


def _codes(s: pd.Series, mode: str) -> pd.Series:
    """Integer codes for labels; missing stays missing. In history mode the
    codes follow first appearance in time, so they never depend on later rows."""
    codes, _ = pd.factorize(s, sort=(mode == "published"))
    out = codes.astype("float32")
    out[codes < 0] = np.nan
    return pd.Series(out, index=s.index)


def _join(a: pd.Series, b) -> pd.Series:
    """Join two columns as text. Missing parts become the word "nan" so every
    row gets a key (pandas 3 keeps missing values missing after astype(str))."""
    b = pd.Series(b, index=a.index)
    return a.astype(str).fillna("nan") + "_" + b.astype(str).fillna("nan")


def _freq(s: pd.Series, mode: str) -> pd.Series:
    """Share of rows with the same value: over all rows (published), or over
    rows up to and including this one (history)."""
    if mode == "published":
        return s.map(s.value_counts(normalize=True)).astype("float32")
    seen = s.groupby(s, sort=False, dropna=False).cumcount() + 1
    out = seen / np.arange(1, len(s) + 1)
    return out.where(s.notna()).astype("float32")


def _group_stat(key: pd.Series, x: pd.Series, stat: str, mode: str) -> pd.Series:
    """Mean or standard deviation of x within each key group."""
    x = x.astype("float64")
    if mode == "published":
        return x.groupby(key, sort=False, dropna=False).transform(stat).astype("float32")
    n = x.notna().astype("float64").groupby(key, sort=False, dropna=False).cumsum()
    s1 = x.fillna(0).groupby(key, sort=False, dropna=False).cumsum()
    if stat == "mean":
        out = s1 / n.replace(0, np.nan)
    else:
        s2 = (x.fillna(0) ** 2).groupby(key, sort=False, dropna=False).cumsum()
        var = (s2 - s1 ** 2 / n.replace(0, np.nan)) / (n - 1).replace(0, np.nan)
        out = np.sqrt(var.clip(lower=0))
    return out.astype("float32")


def _group_nunique(key: pd.Series, x: pd.Series, mode: str) -> pd.Series:
    """Distinct values of x within each key group (missing counts as one value,
    as in the team's version)."""
    x = x.astype("float64").fillna(-1e9)
    if mode == "published":
        return x.groupby(key, sort=False, dropna=False).transform("nunique").astype("float32")
    first = ~pd.DataFrame({"k": key.to_numpy(), "x": x.to_numpy()}).duplicated()
    first.index = key.index
    return first.astype("float64").groupby(key, sort=False, dropna=False).cumsum().astype("float32")


def load_ieee_raw() -> pd.DataFrame:
    d = DATASET_DIR / "ieee_cis"
    tx = pd.read_csv(d / "train_transaction.csv", usecols=BASE_COLS + [f"V{i}" for i in V_KEEP])
    idn = pd.read_csv(d / "train_identity.csv")
    df = tx.merge(idn, on="TransactionID", how="left").sort_values("TransactionDT", kind="stable")
    df = df.reset_index(drop=True)
    for c in df.columns:
        if df[c].dtype == "float64" and c != "TransactionAmt":
            df[c] = df[c].astype("float32")
    return df


def ieee_features(df: pd.DataFrame, mode: str, train_mask: np.ndarray):
    """The team's feature set. Returns (features, client id)."""
    w = df.drop(columns=["isFraud"]).copy()
    day = w["TransactionDT"] / 86400.0
    for i in D_TO_POINT:
        w[f"D{i}"] = (w[f"D{i}"] - day).astype("float32")
    for c in w.columns:
        if not pd.api.types.is_numeric_dtype(w[c]):
            w[c] = _codes(w[c], mode)

    amt = df["TransactionAmt"].astype("float64")
    w["cents"] = (amt - np.floor(amt)).astype("float32")
    w["TransactionAmt"] = amt.astype("float32")
    for c in ["addr1", "card1", "card2", "card3", "P_emaildomain"]:
        w[c + "_FE"] = _freq(w[c], mode)
    w["card1_addr1"] = _codes(_join(w["card1"], w["addr1"]), mode)
    w["card1_addr1_P_emaildomain"] = _codes(_join(w["card1_addr1"], w["P_emaildomain"]), mode)
    for c in ["card1_addr1", "card1_addr1_P_emaildomain"]:
        w[c + "_FE"] = _freq(w[c], mode)
    for main in ["TransactionAmt", "D9", "D11"]:
        for key in ["card1", "card1_addr1", "card1_addr1_P_emaildomain"]:
            for stat in ["mean", "std"]:
                w[f"{main}_{key}_{stat}"] = _group_stat(w[key], w[main], stat, mode)

    # The client ID: card1 + addr1 + the day the card began.
    uid = _join(w["card1_addr1"], np.floor(day - w["D1"]))
    month = pd.Timestamp("2017-11-30") + pd.to_timedelta(w["TransactionDT"], unit="s")
    w["DT_M"] = ((month.dt.year - 2017) * 12 + month.dt.month).astype("float32")
    w["uid_FE"] = _freq(uid, mode)
    for main in ["TransactionAmt", "D4", "D9", "D10", "D15"]:
        for stat in ["mean", "std"]:
            w[f"{main}_uid_{stat}"] = _group_stat(uid, w[main], stat, mode)
    for main in [f"C{i}" for i in range(1, 15) if i != 3] + [f"M{i}" for i in range(1, 10)]:
        w[f"{main}_uid_mean"] = _group_stat(uid, w[main], "mean", mode)
    w["C14_uid_std"] = _group_stat(uid, w["C14"], "std", mode)
    for main in ["P_emaildomain", "dist1", "DT_M", "id_02", "cents", "C13", "V314",
                 "V127", "V136", "V309", "V307", "V320"]:
        w[f"uid_{main}_ct"] = _group_nunique(uid, w[main], mode)
    # "outsider15", computed as in the team's notebook after shifting each
    # column by its minimum (all rows when published, training rows otherwise).
    rows = slice(None) if mode == "published" else train_mask
    d1 = w["D1"] - w["D1"][rows].min()
    d15 = w["D15"] - w["D15"][rows].min()
    w["outsider15"] = ((d1 - d15).abs() > 3).astype("float32")

    feats = [c for c in w.columns if c not in DROP + ["DT_M"]]
    return w[feats], uid


UID = "_uid"  # client ID column kept in the saved table for client averaging (not a feature)


def ieee_table(mode: str):
    """The team's feature table for one version ("published" or "history").

    Read from preprocessed_df/ieee_cis_fraudsquad_<mode>/ when it exists, otherwise built
    from the raw files and saved there. Returns features, client IDs, labels and the
    train/validation/test row masks (rows are in time order).
    """
    folder = PREPROCESSED_DIR / f"ieee_cis_fraudsquad_{mode}"
    if (folder / "meta.json").exists():
        parts, _ = load_parts(folder)
    else:
        print(f"IEEE-CIS {mode}: building the feature table from dataset/ieee_cis", flush=True)
        t0 = time.time()
        df = load_ieee_raw()
        t = df["TransactionDT"]
        c1, c2 = dl._time_cutoffs(t)  # the same split as the main benchmark
        part = np.where(t < c1, "train", np.where(t < c2, "val", "test"))
        X, uid = ieee_features(df, mode, part == "train")
        X = pd.concat([X.reset_index(drop=True),
                       pd.DataFrame({UID: uid.to_numpy(), LABEL: df["isFraud"].to_numpy()})], axis=1)
        parts = {p: X[part == p].reset_index(drop=True) for p in ("train", "val", "test")}
        save_parts(folder, parts, {
            "name": f"IEEE-CIS, 1st-place features ({'as published' if mode == 'published' else 'history only'})",
            "source": "IEEE-CIS train_transaction.csv and train_identity.csv, features rebuilt from FraudSquad's write-ups",
            "split_rule": f"time-ordered on TransactionDT: train < {c1}, {c1} <= val < {c2}, test >= {c2}",
            "feature_cols": [c for c in X.columns if c not in (UID, LABEL)],
            "id_cols": {UID: "client ID (card1 + addr1 + day the card began), used only for client averaging"},
        })
        print(f"  saved to {folder} in {time.time() - t0:.0f}s", flush=True)
        del df, X, uid
        gc.collect()
    full = pd.concat([parts["train"], parts["val"], parts["test"]], ignore_index=True)
    part = np.repeat(["train", "val", "test"], [len(parts[p]) for p in ("train", "val", "test")])
    y = full.pop(LABEL).to_numpy()
    uid = full.pop(UID)
    return full, uid, y, part == "train", part == "val", part == "test"


def catboost_input(X: pd.DataFrame, cats: list[str]) -> pd.DataFrame:
    """CatBoost needs whole numbers in its category columns, so missing codes become -999."""
    X = X.copy()
    for c in cats:
        X[c] = X[c].fillna(-999).astype("int64")
    return X


def client_average(uid: pd.Series, y: np.ndarray, score: np.ndarray, is_train: np.ndarray, mode: str):
    """Replace each score by its client's average of known training labels and
    model scores: over all rows (published) or rows up to this one (history)."""
    v = pd.Series(np.where(is_train, y, score), index=uid.index, dtype="float64")
    if mode == "published":
        return v.groupby(uid, sort=False, dropna=False).transform("mean").to_numpy()
    n = v.groupby(uid, sort=False, dropna=False).cumcount() + 1
    return (v.groupby(uid, sort=False, dropna=False).cumsum() / n).to_numpy()


def _fit_ieee_models(Xtr, ytr, Xva, yva):
    """XGBoost (Deotte), LightGBM and CatBoost (Yakovlev), early-stopped on validation."""
    import lightgbm as lgb
    from catboost import CatBoostClassifier
    from xgboost import XGBClassifier

    fitted, info = {}, {}
    t = time.time()
    xgb = XGBClassifier(n_estimators=5000, max_depth=12, learning_rate=0.02, subsample=0.8,
                        colsample_bytree=0.4, eval_metric="auc", tree_method="hist",
                        early_stopping_rounds=200, n_jobs=-1, random_state=SEED)
    xgb.fit(Xtr, ytr, eval_set=[(Xva, yva)], verbose=False)
    fitted["XGBoost"] = lambda X: xgb.predict_proba(X)[:, 1]
    info["XGBoost"] = {"best_iteration": int(xgb.best_iteration), "fit_seconds": round(time.time() - t, 1)}
    print(f"    XGBoost done in {time.time() - t:.0f}s (best round {xgb.best_iteration})", flush=True)

    t = time.time()
    lgbm = lgb.LGBMClassifier(objective="binary", learning_rate=0.007, num_leaves=2 ** 8, max_depth=-1,
                              colsample_bytree=0.5, subsample=0.7, subsample_freq=1, n_estimators=10000,
                              max_bin=255, n_jobs=-1, random_state=SEED, verbose=-1)
    lgbm.fit(Xtr, ytr, eval_set=[(Xva, yva)], eval_metric="auc",
             callbacks=[lgb.early_stopping(100, verbose=False)])
    fitted["LightGBM"] = lambda X: lgbm.predict_proba(X)[:, 1]
    info["LightGBM"] = {"best_iteration": int(lgbm.best_iteration_), "fit_seconds": round(time.time() - t, 1)}
    print(f"    LightGBM done in {time.time() - t:.0f}s (best round {lgbm.best_iteration_})", flush=True)

    t = time.time()
    cats = [c for c in CAT_COLS if c in Xtr.columns]

    def as_cat(X):
        return catboost_input(X, cats)

    cat = CatBoostClassifier(iterations=5000, learning_rate=0.07, depth=8, eval_metric="AUC",
                             loss_function="Logloss", od_type="Iter", od_wait=500, random_seed=SEED,
                             thread_count=-1, verbose=False, train_dir=CATBOOST_LOGS)
    cat.fit(as_cat(Xtr), ytr, eval_set=(as_cat(Xva), yva), cat_features=cats, use_best_model=True)
    fitted["CatBoost"] = lambda X: cat.predict_proba(as_cat(X))[:, 1]
    info["CatBoost"] = {"best_iteration": int(cat.get_best_iteration()), "fit_seconds": round(time.time() - t, 1)}
    print(f"    CatBoost done in {time.time() - t:.0f}s (best round {cat.get_best_iteration()})", flush=True)
    return fitted, info, {"XGBoost": xgb, "LightGBM": lgbm, "CatBoost": cat}


def _record(fh, dataset, approach, version, model, y_val, s_val, y_test, s_test, extra):
    thr = ev.best_f1_threshold(y_val, s_val)
    rec = {"dataset": dataset, "approach": approach, "version": version, "model": model,
           "threshold": thr, "val": ev.metrics(y_val, s_val, thr), "test": ev.metrics(y_test, s_test, thr),
           "extra": extra, "finished_utc": datetime.now(timezone.utc).isoformat()}
    fh.write(json.dumps(rec) + "\n")
    fh.flush()
    t = rec["test"]
    print(f"  {version:<13} {model:<34} TEST acc {t['accuracy']:.4f} prec {t['precision']:.4f} "
          f"rec {t['recall']:.4f} F1 {t['f1']:.4f} PR-AUC {t['pr_auc']:.4f} | val PR-AUC {rec['val']['pr_auc']:.4f}",
          flush=True)
    return thr


def run_ieee(fh, versions=("published", "history")):
    approach = "1st place, IEEE-CIS (FraudSquad: Deotte and Yakovlev)"
    for mode in versions:
        version = "as published" if mode == "published" else "history only"
        t0 = time.time()
        X, uid, y, tr, va, te = ieee_table(mode)
        print(f"IEEE-CIS {version}: {X.shape[1]} features ready in {time.time() - t0:.0f}s", flush=True)
        fitted, info, objects = _fit_ieee_models(X[tr], y[tr], X[va], y[va])
        scores = {name: f(X) for name, f in fitted.items()}
        thresholds = {}
        for name, s in scores.items():
            thresholds[name] = _record(fh, "IEEE-CIS", approach, version, name, y[va], s[va], y[te], s[te], info[name])
        blend = np.mean([scores["XGBoost"], scores["LightGBM"], scores["CatBoost"]], axis=0)
        thresholds["Blend (equal weights)"] = _record(
            fh, "IEEE-CIS", approach, version, "Blend (equal weights)", y[va], blend[va], y[te], blend[te],
            {"features": X.shape[1]})
        pp = client_average(uid, y, blend, tr, mode)
        thresholds["Blend + client averaging (final)"] = _record(
            fh, "IEEE-CIS", approach, version, "Blend + client averaging (final)", y[va], pp[va], y[te], pp[te],
            {"features": X.shape[1], "clients": int(uid.nunique())})
        save_model({"models": objects, "thresholds": thresholds, "features": list(X.columns),
                    "catboost_cat_cols": [c for c in CAT_COLS if c in X.columns],
                    "note": "CatBoost needs its category columns filled with -999 and cast to int64 before predicting."},
                   "winners_ieee_cis", version)
        del X, uid, fitted, scores, objects
        gc.collect()


# ========================================================================= Xente
def _xente_frame():
    df = pd.read_csv(DATASET_DIR / "xente" / "training.csv")
    df["ts"] = pd.to_datetime(df["TransactionStartTime"], utc=True)
    df = df.sort_values("ts", kind="stable").reset_index(drop=True)
    t = (df["ts"] - df["ts"].min()).dt.total_seconds()
    c1, c2 = dl._time_cutoffs(t)  # the same split as the main benchmark
    part = np.where(t < c1, "train", np.where(t < c2, "val", "test"))
    return df, part


XENTE_CATS = ["ProviderId", "ProductId", "ProductCategory", "ChannelId", "PricingStrategy"]
XENTE_TIME = ["customer", "day", "hour", "minute", "weekday", "date_ordinal"]


def xente_table():
    """Columns both Xente methods need, read from preprocessed_df/xente_competition/ or
    built from dataset/xente/training.csv. Returns the table, labels and row masks."""
    folder = PREPROCESSED_DIR / "xente_competition"
    if (folder / "meta.json").exists():
        parts, _ = load_parts(folder)
    else:
        df, part = _xente_frame()
        ts = df["ts"]
        # 2nd place's inputs: the customer (as a code in order of first appearance) and the time.
        t = pd.DataFrame({
            "customer": _codes(df["CustomerId"], "history"),
            "day": ts.dt.day, "hour": ts.dt.hour, "minute": ts.dt.minute, "weekday": ts.dt.weekday,
            "date_ordinal": ts.map(lambda d: d.toordinal()),
        }).astype("float32")
        # 3rd place's inputs: the categories (one-hot encoded later, on training rows only) and amounts.
        for c in XENTE_CATS + ["Amount", "Value"]:
            t[c] = df[c].to_numpy()
        t[LABEL] = df["FraudResult"].to_numpy()
        parts = {p: t[part == p].reset_index(drop=True) for p in ("train", "val", "test")}
        save_parts(folder, parts, {
            "name": "Xente, inputs of the 2nd- and 3rd-place methods",
            "source": "Zindi Xente Fraud Detection Challenge training.csv (Kaggle copy atwine/xente-challenge)",
            "split_rule": "time-ordered on TransactionStartTime, 60/20/20 (same cut points as the main benchmark)",
            "feature_cols": XENTE_TIME + XENTE_CATS + ["Amount", "Value"],
        })
    full = pd.concat([parts["train"], parts["val"], parts["test"]], ignore_index=True)
    part = np.repeat(["train", "val", "test"], [len(parts[p]) for p in ("train", "val", "test")])
    y = full.pop(LABEL).to_numpy()
    return full, y, part == "train", part == "val", part == "test"


def run_xente(fh):
    from catboost import CatBoostClassifier
    from lightgbm import LGBMClassifier
    from sklearn.discriminant_analysis import QuadraticDiscriminantAnalysis
    from sklearn.ensemble import RandomForestClassifier
    from sklearn.model_selection import GridSearchCV
    from sklearn.neighbors import KNeighborsClassifier
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import OneHotEncoder, StandardScaler
    from sklearn.tree import DecisionTreeClassifier
    from xgboost import XGBClassifier

    df, y, tr, va, te = xente_table()

    # ---- 2nd place (Fedotov): high-value transactions only.
    approach = "2nd place, Xente (Fedotov)"
    X2 = df[XENTE_TIME]
    big = (df["Value"] >= 150000).to_numpy()
    fit_rows = tr & big
    print(f"Xente 2nd place: training on {fit_rows.sum()} high-value rows ({y[fit_rows].sum()} fraud)", flush=True)
    models = {
        "XGBoost": XGBClassifier(random_state=SEED, n_jobs=-1),
        "CatBoost": CatBoostClassifier(random_seed=SEED, verbose=False, train_dir=CATBOOST_LOGS),
        "LightGBM": LGBMClassifier(random_state=SEED, verbose=-1),
        "KNN": make_pipeline(StandardScaler(), KNeighborsClassifier()),
        "Random Forest": RandomForestClassifier(random_state=SEED, n_jobs=-1),
        "Decision Tree": DecisionTreeClassifier(random_state=SEED),
        "QDA": QuadraticDiscriminantAnalysis(),
    }
    results = {}
    for name, m in models.items():
        try:
            m.fit(X2[fit_rows], y[fit_rows])
            s = np.zeros(len(df))
            s[big] = m.predict_proba(X2[big])[:, 1]  # below 150,000 is always "not fraud"
            results[name] = s
        except Exception as e:  # record and move on
            print(f"  {name} failed: {type(e).__name__}: {e}", flush=True)
    best = max(results, key=lambda k: ev.metrics(y[va], results[k][va], 0.5)["pr_auc"])
    thresholds = {}
    for name, s in results.items():
        label = f"{name} (best on validation)" if name == best else name
        thresholds[name] = _record(fh, "Xente", approach, "as described", label, y[va], s[va], y[te], s[te],
                                   {"train_rows": int(fit_rows.sum()), "selected": name == best})
    save_model({"models": {k: models[k] for k in results}, "thresholds": thresholds, "best_on_validation": best,
                "features": list(X2.columns), "value_floor": 150000,
                "note": "Rows with Value below 150,000 are always scored 0."}, "winners_xente", "2nd_place_fedotov")

    # ---- 3rd place (Wambui): one-hot categories, grid-searched RF and XGBoost.
    approach = "3rd place, Xente (Wambui)"
    cats = XENTE_CATS
    ohe = OneHotEncoder(handle_unknown="ignore", sparse_output=False).fit(df.loc[tr, cats].astype(str))
    X3 = np.hstack([ohe.transform(df[cats].astype(str)), df[["Amount", "Value"]].to_numpy(dtype="float64")])
    grids = {
        "Random Forest (grid search)": (RandomForestClassifier(random_state=SEED, n_jobs=-1),
                                        {"n_estimators": [100, 300], "max_depth": [None, 10, 20],
                                         "min_samples_leaf": [1, 2]}),
        "XGBoost (grid search)": (XGBClassifier(random_state=SEED, n_jobs=-1),
                                  {"n_estimators": [100, 300], "max_depth": [3, 6], "learning_rate": [0.05, 0.1]}),
    }
    fitted3, thresholds = {}, {}
    for name, (est, grid) in grids.items():
        gs = GridSearchCV(est, grid, scoring="f1", cv=5, n_jobs=1).fit(X3[tr], y[tr])
        s = gs.predict_proba(X3)[:, 1]
        thresholds[name] = _record(fh, "Xente", approach, "as described", name, y[va], s[va], y[te], s[te],
                                   {"best_params": {k: (v if v is not None else "None") for k, v in gs.best_params_.items()}})
        fitted3[name] = gs.best_estimator_
    save_model({"models": fitted3, "thresholds": thresholds, "encoder": ohe, "category_cols": cats,
                "number_cols": ["Amount", "Value"],
                "note": "Features are the encoder's one-hot columns followed by Amount and Value."},
               "winners_xente", "3rd_place_wambui")


# ======================================================================== report
# Notes written for the run of 5 Nov 2026 (seed 42).
NOTES = """## Notes on these results

- **IEEE-CIS: the winners' features beat our models.** The blend of XGBoost, LightGBM and CatBoost on the team's client features has the best F1 on IEEE-CIS. That holds even in the history-only version, which follows the plan's rule of using only what is known when a transaction is scored.
- **Using later transactions helps.** The as-published version scores higher than the history-only one. That gap is what the competition setup gained from computing client features over all transactions at once, later ones included. A live system could not do that, so the history-only numbers are the fair ones to report against the plan.
- **Client averaging lowered the scores here.** Our client ID (card1 + addr1 + the day the card began) sometimes groups several cards together, so averaging blurs them. The winners did this step with a finer ID from a separate script, and their post reports a gain of about 0.001 to 0.0016 in leaderboard AUC from it.
- **Xente: the 3rd-place method is the best Xente result overall.** One-hot categories, transaction amount and value, and a grid-searched Random Forest beat every model in the main benchmark on this dataset.
- **Xente: the 2nd-place filter misses smaller frauds.** It never flags transactions under 150,000. Training and test frauds are mostly large, but the validation period has many smaller ones, so validation picked a model that is not the best on test.
- **Xente 1st place is not included.** The winner published no method or code.
"""


def report():
    recs = {}
    for line in open(RUNS):
        r = json.loads(line)
        recs[(r["dataset"], r["approach"], r["version"], r["model"])] = r  # latest run wins
    rows = []
    for r in recs.values():
        t = r["test"]
        place = r["approach"].split(",")[0]
        run_id = "-".join("".join(ch if ch.isalnum() else " " for ch in
                                  f"{r['dataset']} {place} {r['version']} {r['model']}".lower()).split())
        rows.append({"run_id": run_id, "dataset": r["dataset"], "approach": r["approach"], "version": r["version"],
                     "model": r["model"], "accuracy": t["accuracy"], "precision": t["precision"],
                     "recall": t["recall"], "f1": t["f1"], "pr_auc": t["pr_auc"], "roc_auc": t["roc_auc"],
                     "tp": t["tp"], "fp": t["fp"], "fn": t["fn"], "alerts": t["alerts"],
                     "val_pr_auc": r["val"]["pr_auc"], "threshold": r["threshold"]})
    w = pd.DataFrame(rows)
    w.to_csv(OUT / "metrics_winners.csv", index=False, float_format="%.4f")
    ours = pd.read_csv(OUT / "metrics_test.csv")

    L = ["# Competition winners' methods on the FraudLens splits\n",
         "Two of the seven datasets come from public competitions: IEEE-CIS (Kaggle, 2019) and Xente "
         "(Zindi, 2019). Each winner's method was rebuilt from what the winners published and run on "
         "the same time-based split as the main benchmark. Thresholds are the best F1 on validation, "
         "and each test set is scored once. See `training_model/winners.py` for sources and every difference "
         "from the original.\n",
         "The winners were scored on a hidden competition test set with a different measure (ROC-AUC on "
         "Kaggle), so these numbers are not their leaderboard scores.\n"]
    for ds in ["IEEE-CIS", "Xente"]:
        d = w[w["dataset"] == ds]
        if d.empty:
            continue
        L.append(f"## {ds}\n")
        L.append("| Method | Version | Model | Accuracy | Precision | Recall | F1 | PR-AUC |")
        L.append("|---|---|---|---:|---:|---:|---:|---:|")
        for _, r in d.iterrows():
            L.append(f"| {r['approach']} | {r['version']} | {r['model']} | {r['accuracy']:.4f} | "
                     f"{r['precision']:.4f} | {r['recall']:.4f} | {r['f1']:.4f} | {r['pr_auc']:.4f} |")
        o = ours[ours["dataset"] == ds]
        if not o.empty:
            b = o.loc[o["f1"].idxmax()]
            L.append(f"| Our best model (main benchmark) | history only | {b['model']} | {b['accuracy']:.4f} | "
                     f"{b['precision']:.4f} | {b['recall']:.4f} | {b['f1']:.4f} | {b['pr_auc']:.4f} |")
        L.append("")
    L.append(NOTES)
    (OUT / "WINNERS.md").write_text("\n".join(L))
    print(f"wrote {OUT / 'WINNERS.md'} and {OUT / 'metrics_winners.csv'}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", nargs="*", default=[], choices=["ieee", "ieee-published", "ieee-history", "xente"])
    ap.add_argument("--report", action="store_true")
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    with open(RUNS, "a") as fh:
        if "xente" in args.run:
            run_xente(fh)
        if "ieee" in args.run:
            run_ieee(fh)
        if "ieee-published" in args.run:
            run_ieee(fh, ("published",))
        if "ieee-history" in args.run:
            run_ieee(fh, ("history",))
    if args.report:
        report()


if __name__ == "__main__":
    main()
