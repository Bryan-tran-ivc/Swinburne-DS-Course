"""Build results tables from evaluation/results/runs.jsonl.

Writes, in evaluation/results/:
  metrics_test.csv         one row per dataset x model (test set)
  metrics_validation.csv   the same on the validation set
  dataset_summary.csv      rows and frauds per split
  RESULTS.md               tables of accuracy, precision, recall and F1

Usage:
  python evaluation/make_report.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))  # lets this script import the other project folders

import pandas as pd

from training_model import models as mdl
from utils.paths import RESULTS_DIR as OUT

DS_ORDER = ["ULB", "IEEE-CIS", "Xente", "PaySim", "Sparkov", "BankSim", "Bank Account Fraud"]
MODEL_ORDER = [mdl.MODEL_INFO[k][0] for k in mdl.ALL_MODELS]
METRICS = [("accuracy", "Accuracy"), ("precision", "Precision"), ("recall", "Recall"), ("f1", "F1")]

# Explanations recorded for this run (seed 42). The plan asks that every result that
# looks too good, or moves a lot between validation and test, has a written explanation.
NOTES = """### Notes on these results

- **Accuracy hides the problem.** On every dataset, flagging nothing already scores 0.966 to 0.999 accuracy (table below), so accuracy hardly separates the models. Compare them on precision, recall and F1.
- **The supervised tree models lead everywhere.** Random Forest, XGBoost or LightGBM gives the best F1 on all seven datasets, and the best one beats the Logistic Regression baseline on every dataset. The gap is small on ULB, Xente and Bank Account Fraud (0.03 to 0.05) and large on PaySim and Sparkov.
- **The unsupervised models are much weaker.** KMeans and Isolation Forest never see the fraud label, so they flag what is *unusual*, which only partly overlaps with fraud. That fits the plan, where the KMeans distance is one input to the card model, not a classifier of its own.
- **Xente: the validation window is unusual.** Its 36 frauds are smaller and come mostly from one provider (ProviderId_3), while the training and test frauds are large payments from several providers. The test PR-AUC is high (0.88 to 0.94 for Logistic Regression, Random Forest and LightGBM), but the thresholds picked on validation land in different places on test, so F1 ranges from 0.57 to 0.74. With 66 test frauds, each fraud is worth about 1.5 points of recall.
- **IEEE-CIS: the later months differ from the earlier ones.** Every model loses PR-AUC from validation to test (Logistic Regression drops from 0.48 to 0.20). This is the hardest of the real datasets.
- **PaySim: Random Forest is almost perfect (F1 0.998), which is explained, not a bug.** In this simulator, 99.2% of frauds move exactly the sender's whole balance, and no legitimate transfer does. The sender's balance before the transfer is known when it is scored, so the feature is allowed, but PaySim is unrealistically easy. Random Forest uses exact split points and catches the "amount = balance" pattern fully. XGBoost and LightGBM group values into bins, so they separate it less sharply (F1 about 0.93). Without that ratio feature, Random Forest's validation PR-AUC falls from 1.00 to 0.82.
- **Bank Account Fraud is the hardest dataset.** The best F1 is about 0.25, and Logistic Regression is close to the tree models there.
"""


def load():
    runs = [json.loads(l) for l in open(OUT / "runs.jsonl")]
    summ = [json.loads(l) for l in open(OUT / "dataset_summary.jsonl")]
    # keep the latest run of each dataset x model
    latest = {}
    for r in runs:
        latest[(r["dataset"], r["model"])] = r
    sl = {}
    for s in summ:
        sl[s["dataset"]] = s
    return list(latest.values()), sl


def flat(runs, part):
    rows = []
    for r in runs:
        m = r[part]
        rows.append({"dataset": r["dataset"], "kind": r["kind"], "model": r["model"],
                     "family": r["family"], "origin": r["origin"], "threshold": r["threshold"],
                     **{k: m[k] for k in ["accuracy", "precision", "recall", "f1", "pr_auc", "roc_auc",
                                          "tp", "fp", "fn", "tn", "alerts"]},
                     "fit_seconds": r["fit_seconds"]})
    df = pd.DataFrame(rows)
    df["dataset"] = pd.Categorical(df["dataset"], DS_ORDER, ordered=True)
    df["model"] = pd.Categorical(df["model"], MODEL_ORDER, ordered=True)
    return df.sort_values(["dataset", "model"]).reset_index(drop=True)


def md_table(df, cols, fmt):
    head = "| " + " | ".join(cols) + " |\n|" + "|".join(["---"] + ["---:"] * (len(cols) - 1)) + "|\n"
    body = ""
    for _, r in df.iterrows():
        body += "| " + " | ".join(fmt(c, r[c]) for c in cols) + " |\n"
    return head + body


def main():
    runs, summ = load()
    test, val = flat(runs, "test"), flat(runs, "val")
    test.to_csv(OUT / "metrics_test.csv", index=False, float_format="%.4f")
    val.to_csv(OUT / "metrics_validation.csv", index=False, float_format="%.4f")
    sdf = pd.DataFrame([{k: v for k, v in s.items() if k != "dropped"} for s in summ.values()])
    sdf["dataset"] = pd.Categorical(sdf["dataset"], DS_ORDER, ordered=True)
    sdf = sdf.sort_values("dataset")
    sdf.to_csv(OUT / "dataset_summary.csv", index=False)

    L = []
    L.append("# FraudLens model comparison: test-set results\n")
    L.append("Every model is trained and tested separately on every dataset. Each dataset has its own "
             "features and its own time-based split (train, then validation, then test, with no overlap). "
             "The alert threshold for each model is the one with the best F1 on the validation set; the "
             "test set is then scored once at that threshold. Results for different datasets are never "
             "averaged together (plan, requirement 5).\n")
    L.append("**Real datasets (main baseline):** ULB, IEEE-CIS, Xente. "
             "**Synthetic datasets (benchmark and comparison only):** PaySim, Sparkov, BankSim, Bank Account Fraud.\n")
    L.append("**Models:** Logistic Regression (baseline), Random Forest, XGBoost and KMeans are the plan's four "
             "models (change request 4). LightGBM and Isolation Forest are the additional models; both were named "
             "in change request 2 of the plan. KMeans and Isolation Forest are unsupervised: they never see the "
             "fraud label during training, and their score is how unusual a transaction is.\n")

    # summary: best model per dataset by test F1, next to the Logistic Regression baseline
    L.append("## Summary: best model per dataset (test F1)\n")
    L.append("| Dataset | Type | Best model | Accuracy | Precision | Recall | F1 | Baseline (Logistic Regression) F1 |")
    L.append("|---|---|---|---:|---:|---:|---:|---:|")
    for ds in DS_ORDER:
        d = test[test["dataset"] == ds]
        if d.empty:
            continue
        b = d.loc[d["f1"].idxmax()]
        lr = d[d["model"] == "Logistic Regression"]["f1"]
        L.append(f"| {ds} | {b['kind']} | {b['model']} | {b['accuracy']:.4f} | {b['precision']:.4f} | "
                 f"{b['recall']:.4f} | {b['f1']:.4f} | {lr.iloc[0]:.4f} |" if not lr.empty else "")
    L.append("")
    L.append(NOTES)

    # dataset table
    L.append("## Datasets and splits\n")
    L.append("Accuracy of 'flag nothing' is what a model scores if it calls every test transaction legitimate. "
             "Any accuracy below that line is worse than doing nothing, which is why accuracy alone is not a "
             "useful measure here.\n")
    L.append("| Dataset | Type | Features | Train rows (fraud) | Validation rows (fraud) | Test rows (fraud) | Test fraud rate | Accuracy of 'flag nothing' |")
    L.append("|---|---|---:|---:|---:|---:|---:|---:|")
    for _, s in sdf.iterrows():
        L.append(f"| {s['dataset']} | {s['kind']} | {s['features']} | {s['train_rows']:,} ({s['train_fraud']:,}) | "
                 f"{s['val_rows']:,} ({s['val_fraud']:,}) | {s['test_rows']:,} ({s['test_fraud']:,}) | "
                 f"{s['test_fraud_rate']:.3%} | {1 - s['test_fraud_rate']:.4f} |")
    L.append("")

    # per-dataset tables
    def fmt(c, v):
        if c in ("Accuracy", "Precision", "Recall", "F1", "PR-AUC"):
            return f"{v:.4f}"
        if c in ("TP", "FP", "FN", "Alerts"):
            return f"{int(v):,}"
        return str(v)

    for kind, title in [("real", "Real datasets (main baseline)"), ("synthetic", "Synthetic datasets (benchmark only)")]:
        L.append(f"## {title}\n")
        for ds in DS_ORDER:
            d = test[(test["dataset"] == ds) & (test["kind"] == kind)]
            if d.empty:
                continue
            d = d.rename(columns={"model": "Model", "accuracy": "Accuracy", "precision": "Precision",
                                  "recall": "Recall", "f1": "F1", "pr_auc": "PR-AUC", "tp": "TP",
                                  "fp": "FP", "fn": "FN", "alerts": "Alerts"})
            best = d.loc[d["F1"].idxmax(), "Model"]
            s = summ[ds]
            L.append(f"### {ds}\n")
            L.append(f"Test set: {s['test_rows']:,} transactions, {s['test_fraud']:,} fraud. Best F1: **{best}**.\n")
            L.append(md_table(d, ["Model", "Accuracy", "Precision", "Recall", "F1", "PR-AUC", "TP", "FP", "FN", "Alerts"], fmt))

    # matrices
    L.append("## Side-by-side comparison (test set)\n")
    L.append("Rows are models, columns are datasets. The best score in each column is in bold.\n")
    for key, label in METRICS:
        piv = test.pivot_table(index="model", columns="dataset", values=key, observed=False)
        piv = piv.reindex(index=MODEL_ORDER, columns=[c for c in DS_ORDER if c in piv.columns])
        L.append(f"### {label}\n")
        cols = list(piv.columns)
        L.append("| Model | " + " | ".join(f"{c}{' (real)' if summ[c]['kind']=='real' else ' (synth.)'}" for c in cols) + " |")
        L.append("|---|" + "|".join(["---:"] * len(cols)) + "|")
        for mname, row in piv.iterrows():
            cells = []
            for c in cols:
                v = row[c]
                if pd.isna(v):
                    cells.append("n/a")
                else:
                    cells.append(f"**{v:.4f}**" if v == piv[c].max() else f"{v:.4f}")
            L.append(f"| {mname} | " + " | ".join(cells) + " |")
        L.append("")

    # notes
    L.append("## Columns removed from each dataset\n")
    for ds in DS_ORDER:
        if ds in summ:
            L.append(f"**{ds}** ({summ[ds]['source']}). Split: {summ[ds]['split_rule']}.")
            for k, v in summ[ds]["dropped"].items():
                L.append(f"- {k}: {v}")
            L.append("")
    (OUT / "RESULTS.md").write_text("\n".join(L))
    print(f"wrote {OUT/'RESULTS.md'}")


if __name__ == "__main__":
    main()
