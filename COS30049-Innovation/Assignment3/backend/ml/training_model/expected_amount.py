"""Expected-amount regression (project plan, work package 2.4.3).

For each dataset that records a customer's earlier transactions (Xente, Sparkov and BankSim),
a Random Forest regressor predicts the amount of a customer's next normal transaction from
what is known before it is made: the customer's earlier average, how many payments and how
much money they moved in the last day or week, the time, and the kind of purchase. The amount
itself (and anything computed from it) is not an input.

The regressor is compared with two simple baselines, as the plan asks:
  * the customer's own earlier average amount (the overall median when there is no history),
  * the overall median amount of normal training transactions.

It is trained on legitimate training transactions only, tuned on validation MAE, and the test
set is scored once. Amounts are modelled on a log scale because they span several orders of
magnitude; errors are also reported back in the dataset's currency.

The gap between a transaction's actual and expected amount is then tested as a fraud signal:
  1. on its own, as a score;
  2. as one extra input to the XGBoost classifier. The plan keeps an added feature only if it
     raises validation PR-AUC, so the "kept" column records that decision.

Writes:
  evaluation/results/regression_tuning.csv       validation MAE for every setting tried
  evaluation/results/regression_metrics.csv      MAE, RMSE and R2 against the baselines
  evaluation/results/amount_gap_experiment.csv   the gap as a fraud signal
  checkpoint/<dataset>/rf_regressor_expected_amount.joblib
  checkpoint/<dataset>/xgboost_with_amount_gap.joblib

Usage:
  python training_model/expected_amount.py                     # xente, sparkov, banksim
  python training_model/expected_amount.py --datasets xente
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))  # lets this script import the other project folders

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import average_precision_score, mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import KFold
from sklearn.pipeline import Pipeline

from evaluation.metrics import best_f1_threshold, metrics
from preprocess_data.build_preprocessed import get_split
from training_model import models as mdl
from utils.checkpoints import save_model
from utils.paths import RESULTS_DIR as OUT

SEED = 42
GAP = "amount_gap"  # actual log amount minus expected log amount

# Per dataset: the log-amount column to predict, the customer's earlier average (raw units),
# and inputs that contain the current amount and so must not be used to predict it.
CONFIG = {
    "xente": {"target": "log_value", "prev_mean": "acct_prev_mean_amt", "drop": ["acct_amt_to_prev_mean"],
              "currency": "UGX"},
    "sparkov": {"target": "log_amt", "prev_mean": "card_prev_mean_amt", "drop": ["card_amt_to_prev_mean"],
                "currency": "USD"},
    "banksim": {"target": "log_amount", "prev_mean": "cust_prev_mean_amt", "drop": ["cust_amt_to_prev_mean"],
                "currency": "EUR"},
}

# Settings tried on validation data. Fewer rows per leaf and fewer inputs per split make the
# trees more flexible; the grid checks how much flexibility the data supports.
GRID = [{"min_samples_leaf": leaf, "max_features": share} for leaf in (5, 20, 50) for share in (0.5, 1.0)]


def regressor(num_cols, cat_cols, n_rows, **params) -> Pipeline:
    """Random Forest regressor behind the same tree preprocessing as the classifiers."""
    return Pipeline([
        ("prep", mdl.tree_prep(num_cols, cat_cols)),
        ("rf", RandomForestRegressor(n_estimators=100, max_samples=min(200_000, n_rows),
                                     n_jobs=-1, random_state=SEED, **params)),
    ])


def reg_metrics(y_log, p_log) -> dict:
    """Errors on the log scale (what the model fits) and in currency units (what a user sees)."""
    actual, pred = np.expm1(y_log), np.expm1(p_log)
    return {"mae_log": mean_absolute_error(y_log, p_log),
            "rmse_log": float(np.sqrt(mean_squared_error(y_log, p_log))),
            "r2_log": r2_score(y_log, p_log),
            "mae_amount": mean_absolute_error(actual, pred),
            "median_ae_amount": float(np.median(np.abs(actual - pred)))}


def run(key: str):
    cfg = CONFIG[key]
    split = get_split(key)
    target = cfg["target"]
    num = [c for c in split.num_cols if c != target and c not in cfg["drop"]]
    cat = list(split.cat_cols)
    feats = num + cat
    X = {"train": split.X_train, "val": split.X_val, "test": split.X_test}
    lab = {"train": split.y_train, "val": split.y_val, "test": split.y_test}
    y = {p: X[p][target].to_numpy(dtype="float64") for p in X}
    legit = {p: lab[p] == 0 for p in X}
    tr_rows = np.flatnonzero(legit["train"])
    median = float(np.median(y["train"][legit["train"]]))

    def customer_average(p):
        """Baseline: log of the customer's earlier average; the median when there is no history."""
        prev = np.log1p(X[p][cfg["prev_mean"]].to_numpy(dtype="float64"))
        return np.where(np.isnan(prev), median, prev)

    # ---- 1. tune on validation (legitimate rows only; the test set is not touched)
    tuning, best = [], None
    for params in GRID:
        t0 = time.time()
        m = regressor(num, cat, len(tr_rows), **params).fit(X["train"].iloc[tr_rows][feats], y["train"][tr_rows])
        mae = mean_absolute_error(y["val"][legit["val"]], m.predict(X["val"][feats][legit["val"]]))
        tuning.append({"dataset": split.name, **params, "val_mae_log": mae, "fit_seconds": round(time.time() - t0, 1)})
        print(f"  {split.name}: leaf {params['min_samples_leaf']:>2}, features {params['max_features']}: "
              f"val MAE(log) {mae:.4f} ({time.time() - t0:.0f}s)", flush=True)
        if best is None or mae < best[0]:
            best = (mae, params, m)
    _, params, reg = best

    # ---- 2. error metrics against the baselines, on normal transactions
    rows = []
    for p in ("val", "test"):
        keep = legit[p]
        preds = {"Random Forest regressor": reg.predict(X[p][feats]),
                 "Customer's earlier average": customer_average(p),
                 "Overall median": np.full(len(y[p]), median)}
        for name, pred in preds.items():
            rows.append({"dataset": split.name, "split": p, "model": name, "rows": int(keep.sum()),
                         "with_history": float(X[p][cfg["prev_mean"]][keep].notna().mean()),
                         **reg_metrics(y[p][keep], pred[keep]), "currency": cfg["currency"]})

    # ---- 3. the amount gap as a fraud signal
    # Training rows get out-of-fold predictions (each legitimate row is predicted by a model that
    # did not see it), so the gap looks the same on training rows as on new data.
    oof = np.empty(len(y["train"]))
    oof[~legit["train"]] = reg.predict(X["train"][feats][~legit["train"]])  # never used for fitting
    for fit_idx, pred_idx in KFold(5, shuffle=True, random_state=SEED).split(tr_rows):
        f, q = tr_rows[fit_idx], tr_rows[pred_idx]
        m = regressor(num, cat, len(f), **params).fit(X["train"].iloc[f][feats], y["train"][f])
        oof[q] = m.predict(X["train"].iloc[q][feats])
    gap = {"train": y["train"] - oof,
           "val": y["val"] - reg.predict(X["val"][feats]),
           "test": y["test"] - reg.predict(X["test"][feats])}

    gap_rows = []

    def record(variant, family, s_val, s_test, kept=None):
        thr = best_f1_threshold(lab["val"], s_val)
        val, test = metrics(lab["val"], s_val, thr), metrics(lab["test"], s_test, thr)
        gap_rows.append({"dataset": split.name, "variant": variant, "family": family, "threshold": thr,
                         "val_pr_auc": val["pr_auc"], "val_f1": val["f1"],
                         **{k: test[k] for k in ("accuracy", "precision", "recall", "f1", "pr_auc", "roc_auc",
                                                 "tp", "fp", "fn", "tn")}, "kept": kept})
        print(f"  {split.name}: {variant:<38} val PR-AUC {val['pr_auc']:.4f} | test PR-AUC {test['pr_auc']:.4f} "
              f"F1 {test['f1']:.4f}", flush=True)

    # 3a. the gap on its own (a payment much larger than expected scores high)
    base_gap = {p: y[p] - customer_average(p) for p in ("val", "test")}
    record("Gap from the customer's earlier average", "score only", base_gap["val"], base_gap["test"])
    record("Gap from the regressor's expected amount", "score only", gap["val"], gap["test"])

    # 3b. XGBoost with and without the gap as an extra input (same settings as the benchmark)
    scores = {}
    for variant, extra in (("XGBoost (benchmark inputs)", False), ("XGBoost + amount gap", True)):
        Xs = {p: X[p].assign(**{GAP: gap[p]}) if extra else X[p] for p in X}
        cols = split.num_cols + ([GAP] if extra else [])
        clf = mdl.build("xgboost", cols, split.cat_cols, lab["train"]).fit(Xs["train"], lab["train"])
        scores[variant] = (clf, cols, clf.score(Xs["val"]), clf.score(Xs["test"]))
    kept = (average_precision_score(lab["val"], scores["XGBoost + amount gap"][2])
            > average_precision_score(lab["val"], scores["XGBoost (benchmark inputs)"][2]))
    for variant, (clf, cols, s_val, s_test) in scores.items():
        record(variant, "classifier", s_val, s_test, kept if variant.endswith("gap") else None)

    # ---- 4. save the regressor and the classifier that uses its output
    save_model({"model": reg, "target": target, "num_cols": num, "cat_cols": cat, "params": params,
                "fallback_log_amount": median, "currency": cfg["currency"],
                "note": "predict() returns the expected log1p(amount); np.expm1 turns it back into money."},
               key, "rf_regressor_expected_amount")
    clf, cols, _, _ = scores["XGBoost + amount gap"]
    save_model({"model": clf, "num_cols": cols, "cat_cols": split.cat_cols, "kept": bool(kept),
                "threshold": gap_rows[-1]["threshold"],
                "note": f"needs the column {GAP} = log amount - rf_regressor_expected_amount prediction"},
               key, "xgboost_with_amount_gap")
    return tuning, rows, gap_rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--datasets", nargs="*", default=list(CONFIG), choices=list(CONFIG))
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    tuning, rows, gap_rows = [], [], []
    for key in args.datasets:
        print(f"== {key}", flush=True)
        t, r, g = run(key)
        tuning += t; rows += r; gap_rows += g
    pd.DataFrame(tuning).to_csv(OUT / "regression_tuning.csv", index=False, float_format="%.4f")
    pd.DataFrame(rows).to_csv(OUT / "regression_metrics.csv", index=False, float_format="%.4f")
    pd.DataFrame(gap_rows).to_csv(OUT / "amount_gap_experiment.csv", index=False, float_format="%.4f")
    print(pd.DataFrame(rows).round(3).to_string(index=False))
    print(f"wrote {OUT / 'regression_metrics.csv'} and {OUT / 'amount_gap_experiment.csv'}")


if __name__ == "__main__":
    main()
