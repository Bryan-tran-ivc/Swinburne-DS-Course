"""Score transactions with a trained model and flag the ones an analyst should review.

By default each dataset's FINAL model is used: the model with the best validation PR-AUC,
chosen by evaluation/select_final_models.py and listed in checkpoint/final_models.json.
Any of the six benchmark models can be used instead with --model.

The input is a CSV file with the same columns as the table the model was trained on:
  benchmark models (--model ...)   preprocessed_df/<dataset>/test.csv
  ULB final model                  preprocessed_df/ulb/test.csv
  IEEE-CIS final model             preprocessed_df/ieee_cis_fraudsquad_history/test.csv
  Xente final model                preprocessed_df/xente_competition/test.csv
evaluation/sample_inputs/<dataset>.csv holds 50 ready-made rows for each final model.
A "_label" column (1 = fraud) is optional; when it is present the script also prints
accuracy, precision, recall and F1.

The output CSV has one row per input row: fraud_score (higher = more suspicious) and
flagged (1 when the score reaches the model's alert threshold, chosen on validation data).

Usage:
  python training_model/predict.py --dataset xente --input evaluation/sample_inputs/xente.csv
  python training_model/predict.py --dataset ulb --model random_forest \\
         --input preprocessed_df/ulb/test.csv --output predictions_ulb.csv
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))  # lets this script import the other project folders

import joblib
import numpy as np
import pandas as pd

from evaluation.metrics import metrics
from training_model import models as mdl
from training_model.winners import catboost_input
from utils.paths import CHECKPOINT_DIR, PREPROCESSED_DIR
from utils.tables import LABEL, read_csv_typed

FINAL = CHECKPOINT_DIR / "final_models.json"


def load_scorer(dataset: str, model: str | None = None):
    """Return (score function, alert threshold, description) for a dataset's final or chosen model."""
    if model is None:
        if not FINAL.exists():
            raise SystemExit("checkpoint/final_models.json is missing: run evaluation/select_final_models.py first")
        entry = json.loads(FINAL.read_text())[dataset]
    else:
        if model not in mdl.ALL_MODELS:
            raise SystemExit(f"--model must be one of {mdl.ALL_MODELS}")
        entry = {"source": "benchmark", "checkpoint": f"{dataset}/{model}.joblib", "member": model,
                 "model": mdl.MODEL_INFO[model][0], "table": dataset}
    saved = joblib.load(CHECKPOINT_DIR / entry["checkpoint"])
    source, member = entry["source"], entry["member"]

    if source == "benchmark":          # one of the six benchmark models (FraudModel)
        cols = saved["num_cols"] + saved["cat_cols"]
        return (lambda df: saved["model"].score(df[cols])), saved["threshold"], entry

    if source == "winners_ieee_cis":   # FraudSquad's XGBoost, LightGBM and CatBoost, or their blend
        models, feats, cats = saved["models"], saved["features"], saved["catboost_cat_cols"]
        if member not in list(models) + ["Blend (equal weights)"]:
            raise SystemExit(f"{member} cannot be scored row by row")

        def score(df):
            X = df[feats]
            parts = {"XGBoost": models["XGBoost"].predict_proba(X)[:, 1],
                     "LightGBM": models["LightGBM"].predict_proba(X)[:, 1],
                     "CatBoost": models["CatBoost"].predict_proba(catboost_input(X, cats))[:, 1]}
            return parts[member] if member in parts else np.mean(list(parts.values()), axis=0)
        return score, saved["thresholds"][member], entry

    if source == "winners_xente":
        est = saved["models"][member]
        if "encoder" in saved:         # 3rd place: one-hot categories followed by Amount and Value
            enc, cats, nums = saved["encoder"], saved["category_cols"], saved["number_cols"]
            return (lambda df: est.predict_proba(np.hstack([enc.transform(df[cats].astype(str)),
                                                            df[nums].to_numpy(dtype="float64")]))[:, 1],
                    saved["thresholds"][member], entry)

        def score(df):                 # 2nd place: only payments of 150,000 or more can score above 0
            s = np.zeros(len(df))
            big = df["Value"].to_numpy() >= saved["value_floor"]
            if big.any():
                s[big] = est.predict_proba(df.loc[big, saved["features"]])[:, 1]
            return s
        return score, saved["thresholds"][member], entry
    raise SystemExit(f"unknown model source {source}")


def read_input(path: Path, table: str) -> pd.DataFrame:
    """Read an input CSV with the column types of the table the model was trained on."""
    meta_path = PREPROCESSED_DIR / table / "meta.json"
    dtypes = json.loads(meta_path.read_text())["dtypes"] if meta_path.exists() else {}
    return read_csv_typed(path, dtypes)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dataset", required=True,
                    choices=["ulb", "ieee_cis", "xente", "paysim", "sparkov", "banksim", "baf"])
    ap.add_argument("--model", default=None, help="a benchmark model key; leave out to use the final model")
    ap.add_argument("--input", required=True, type=Path, help="CSV file of transactions to score")
    ap.add_argument("--output", type=Path, default=None, help="where to write the scores (default: print a preview)")
    args = ap.parse_args()

    score, threshold, entry = load_scorer(args.dataset, args.model)
    df = read_input(args.input, entry["table"])
    s = score(df)
    out = pd.DataFrame({"row": np.arange(len(df)), "fraud_score": s, "flagged": (s >= threshold).astype(int)})
    if LABEL in df.columns:
        out["actual_label"] = df[LABEL].to_numpy()

    print(f"model: {entry['model']} ({args.dataset}), alert threshold {threshold:.4f}")
    print(f"scored {len(df):,} rows; flagged {int(out['flagged'].sum()):,} for review")
    if LABEL in df.columns and df[LABEL].nunique() > 1:
        m = metrics(df[LABEL].to_numpy(), s, threshold)
        print(f"against the labels: accuracy {m['accuracy']:.4f}, precision {m['precision']:.4f}, "
              f"recall {m['recall']:.4f}, F1 {m['f1']:.4f} (TP {m['tp']}, FP {m['fp']}, FN {m['fn']})")
    if args.output:
        out.to_csv(args.output, index=False, float_format="%.6f")
        print(f"wrote {args.output}")
    else:
        print(out.sort_values("fraud_score", ascending=False).head(10).to_string(index=False))


if __name__ == "__main__":
    main()
