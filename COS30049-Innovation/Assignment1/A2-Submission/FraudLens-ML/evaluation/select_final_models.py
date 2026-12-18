"""Choose each dataset's final model on validation PR-AUC (project plan, 2.3.1 and 2.5.2).

Candidates are the six benchmark models and the extra models built for IEEE-CIS and Xente in
training_model/winners.py that follow the plan's rules (versions that build features from
later transactions are left out). The test set plays no part in the choice: the model with the highest
validation PR-AUC wins, and its test results are reported as they are.

"Blend + client averaging" on IEEE-CIS is also left out, because it needs each client's
earlier fraud labels at the moment of scoring, which a live system would not have.

Writes:
  evaluation/results/final_model_candidates.csv   every candidate with validation and test results
  evaluation/results/final_models.csv             the chosen model per dataset
  checkpoint/final_models.json                    what training_model/predict.py loads
  evaluation/sample_inputs/<dataset>.csv          50 test rows (frauds first) to try predict.py on

Usage:
  python evaluation/select_final_models.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))  # lets this script import the other project folders

import numpy as np
import pandas as pd

from utils.checkpoints import slug
from utils.paths import CHECKPOINT_DIR, PREPROCESSED_DIR, RESULTS_DIR
from utils.tables import LABEL, load_parts

KEYS = {"ULB": "ulb", "IEEE-CIS": "ieee_cis", "Xente": "xente", "PaySim": "paysim", "Sparkov": "sparkov",
        "BankSim": "banksim", "Bank Account Fraud": "baf"}
TEST_COLS = ["accuracy", "precision", "recall", "f1", "pr_auc", "roc_auc", "tp", "fp", "fn", "tn"]


def latest(path: Path, key_fields) -> list[dict]:
    """Latest record for each key in a .jsonl run log (re-runs replace earlier ones)."""
    recs = {}
    for line in open(path):
        r = json.loads(line)
        recs[tuple(r[k] for k in key_fields)] = r
    return list(recs.values())


def candidates() -> pd.DataFrame:
    rows = []
    for r in latest(RESULTS_DIR / "runs.jsonl", ("dataset", "model")):
        rows.append({"dataset": r["dataset"], "dataset_key": r["dataset_key"], "kind": r["kind"],
                     "model": r["model"], "member": r["model_key"], "source": "benchmark",
                     "checkpoint": f"{r['dataset_key']}/{r['model_key']}.joblib", "table": r["dataset_key"],
                     "threshold": r["threshold"], "val_pr_auc": r["val"]["pr_auc"],
                     **{k: r["test"][k] for k in TEST_COLS}})
    for r in latest(RESULTS_DIR / "winners_runs.jsonl", ("dataset", "approach", "version", "model")):
        if r["version"] == "as published" or "client averaging" in r["model"]:
            continue  # breaks the plan's rules, or cannot score a single new transaction
        key = KEYS[r["dataset"]]
        place = r["approach"].split(",")[0]                       # "1st place", "2nd place", "3rd place"
        member = r["model"].replace(" (best on validation)", "")
        if key == "ieee_cis":
            source, ckpt, table = "winners_ieee_cis", f"winners_ieee_cis/{slug(r['version'])}.joblib", \
                "ieee_cis_fraudsquad_history"
            label = ("Boosted-tree blend with client features" if member == "Blend (equal weights)"
                     else f"{member} with client features")
        else:
            name = {"2nd place": "2nd_place_fedotov", "3rd place": "3rd_place_wambui"}[place]
            source, ckpt, table = "winners_xente", f"winners_xente/{name}.joblib", "xente_competition"
            label = (member.replace(" (grid search)", "").replace("Random Forest", "Tuned Random Forest")
                     .replace("XGBoost", "Tuned XGBoost") if place == "3rd place"
                     else f"{member}, high-value payments only")
        rows.append({"dataset": r["dataset"], "dataset_key": key, "kind": "real", "model": label,
                     "member": member, "source": source, "checkpoint": ckpt, "table": table,
                     "threshold": r["threshold"], "val_pr_auc": r["val"]["pr_auc"],
                     **{k: r["test"][k] for k in TEST_COLS}})
    return pd.DataFrame(rows)


def write_sample(key: str, table: str):
    """50 rows of the final model's test table, frauds first, for trying predict.py."""
    parts, _ = load_parts(PREPROCESSED_DIR / table)
    test = parts["test"]
    fraud = test[test[LABEL] == 1].head(10)
    legit = test[test[LABEL] == 0].sample(50 - len(fraud), random_state=42)
    out = ROOT / "evaluation" / "sample_inputs"
    out.mkdir(parents=True, exist_ok=True)
    pd.concat([fraud, legit]).to_csv(out / f"{key}.csv", index=False)


def main():
    c = candidates()
    c.sort_values(["dataset", "val_pr_auc"], ascending=[True, False]).to_csv(
        RESULTS_DIR / "final_model_candidates.csv", index=False, float_format="%.4f")
    chosen = c.loc[c.groupby("dataset")["val_pr_auc"].idxmax()].copy()
    order = {d: i for i, d in enumerate(KEYS)}
    chosen = chosen.sort_values("dataset", key=lambda s: s.map(order))
    chosen.to_csv(RESULTS_DIR / "final_models.csv", index=False, float_format="%.4f")
    final = {r["dataset_key"]: {k: r[k] for k in ("dataset", "model", "member", "source", "checkpoint", "table",
                                                    "threshold", "val_pr_auc", "f1", "precision", "recall")}
             for r in chosen.to_dict("records")}
    (CHECKPOINT_DIR / "final_models.json").write_text(json.dumps(final, indent=2, default=float))
    for r in chosen.to_dict("records"):
        write_sample(r["dataset_key"], r["table"])
    print(chosen[["dataset", "model", "val_pr_auc", "precision", "recall", "f1", "accuracy"]].round(4)
          .to_string(index=False))
    print(f"wrote {RESULTS_DIR / 'final_models.csv'} and {CHECKPOINT_DIR / 'final_models.json'}")


if __name__ == "__main__":
    main()
