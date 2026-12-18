"""Export the final models' results for the FraudLens Assistant chatbot.

Each result holds a validation payment's fraud score, alert threshold, review flag, risk level and
main factors, written in the plain-English format the chatbot was trained to read. Only validation
rows are used, so the test sets stay scored once. Half the rows of each dataset are frauds, so these
results are for trying the chatbot and do not show how often payments are flagged.

Factors: each input is swapped for a typical validation value (the middle number, or the most common
category) and the payment is scored again. The inputs that moved the score most are the factors.
They are measured one at a time, so effects between inputs are not captured. Payments whose score no
single input moves are skipped.

Usage:
  python training_model/export_risk_results.py
  python training_model/export_risk_results.py --datasets xente --per-dataset 10
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))  # lets this script import the other project folders

import numpy as np
import pandas as pd

from training_model.models import SEED
from training_model.predict import load_scorer, read_input
from utils.paths import PREPROCESSED_DIR, RESULTS_DIR
from utils.tables import LABEL

OUTPUT = RESULTS_DIR / "risk_results.json"
CHANNELS = {"ulb": ("card", "card payment"), "ieee_cis": ("card", "card payment"), "xente": ("online", "online payment")}
TOP_FACTORS = 3

# Most inputs of these datasets are published anonymised (V14, C13), so they keep their own names.
FACTOR_NAMES = {
    "log_amount": "the payment amount",
    "TransactionAmt": "the payment amount",
    "TransactionAmt_uid_mean": "the client's average amount",
    "TransactionAmt_uid_std": "how much the client's amounts varied",
    "cents": "the cents part of the amount",
    "Amount": "the payment amount",
    "Value": "the payment value",
    "hour": "the hour of the payment",
    "ProductCD": "the product code",
    "ProductId": "the product",
    "ProductCategory": "the product category",
    "ProviderId": "the payment provider",
    "ChannelId": "the payment channel",
    "PricingStrategy": "the pricing strategy",
    "P_emaildomain": "the purchaser's email domain",
    "R_emaildomain": "the recipient's email domain",
    "DeviceType": "the device type",
    "DeviceInfo": "the device details",
}


def risk_level(score: float, threshold: float) -> str:
    """Low is below the alert threshold; high is the upper half of the range above it."""
    if score < threshold:
        return "low"
    return "high" if score >= (threshold + 1) / 2 else "medium"


def typical_values(df: pd.DataFrame) -> dict:
    """One real value per input, so each swapped copy keeps the column's type."""
    return {c: df[c].quantile(0.5, interpolation="nearest") if pd.api.types.is_numeric_dtype(df[c])
            else df[c].mode(dropna=True).iloc[0]
            for c in df.columns if df[c].notna().any()}


def top_factors(row: pd.DataFrame, typical: dict, score, base: float) -> list[tuple[str, str]]:
    """Score one copy of the one-row frame per changed input; keep the inputs that moved the score most."""
    columns = [c for c, value in typical.items() if row[c].iloc[0] != value]
    copies = row.iloc[[0] * len(columns)].reset_index(drop=True)
    for i, c in enumerate(columns):
        copies.loc[i, c] = typical[c]
    moved = base - score(copies)
    order = [i for i in np.argsort(-np.abs(moved))[:TOP_FACTORS] if abs(moved[i]) > 1e-6]
    return [(columns[i], "raised" if moved[i] > 0 else "lowered") for i in order]


def context(channel: str, score: float, threshold: float, factors: list[tuple[str, str]]) -> str:
    """The risk result as the chatbot reads it; the layout must match its training data."""
    lines = [f"Channel: {channel}", f"Risk level: {risk_level(score, threshold)}", f"Score: {score:.2f}",
             f"Review threshold: {threshold:.2f}", f"Flagged for review: {'yes' if score >= threshold else 'no'}",
             "Factors, most important first:"]
    return "\n".join(lines + [f"- {FACTOR_NAMES.get(c, f'the input {c}')} {verb} the score" for c, verb in factors])


def export(dataset: str, per_dataset: int, first_id: int) -> list[dict]:
    score, threshold, entry = load_scorer(dataset)
    threshold = float(threshold)
    df = read_input(PREPROCESSED_DIR / entry["table"] / "val.csv", entry["table"])
    typical = typical_values(df.drop(columns=[LABEL]))
    channel_key, channel = CHANNELS[dataset]
    rng = np.random.default_rng(SEED)
    chosen = {}
    for label in (1, 0):
        kept = 0
        for position in rng.permutation(np.flatnonzero(df[LABEL] == label)):
            row = df.iloc[[position]]
            s = float(score(row)[0])
            factors = top_factors(row, typical, score, s)
            if factors:  # the chatbot was trained on results with at least one factor
                chosen[int(position)] = (label, s, factors)
                kept += 1
            if kept == per_dataset // 2:
                break
    return [{"id": first_id + i, "dataset": entry["dataset"], "model": entry["model"], "actual_fraud": label == 1,
             "input": context(channel, s, threshold, factors),
             "facts": {"channel": channel_key, "level": risk_level(s, threshold), "score": s,
                       "threshold": threshold, "flagged": s >= threshold, "cluster": None}}
            for i, (_, (label, s, factors)) in enumerate(sorted(chosen.items()))]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--datasets", nargs="+", default=list(CHANNELS), choices=list(CHANNELS))
    ap.add_argument("--per-dataset", type=int, default=40)
    ap.add_argument("--output", type=Path, default=OUTPUT)
    args = ap.parse_args()

    results = []
    for dataset in args.datasets:
        new = export(dataset, args.per_dataset, len(results) + 1)
        results += new
        print(f"{new[0]['dataset']}: {len(new)} results, {sum(r['facts']['flagged'] for r in new)} flagged")
    args.output.write_text(json.dumps(results, indent=1), encoding="utf-8")
    print(f"wrote {args.output}")


if __name__ == "__main__":
    main()
