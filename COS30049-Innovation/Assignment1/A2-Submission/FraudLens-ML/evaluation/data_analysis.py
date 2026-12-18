"""Exploratory data analysis (project plan, work package 2.2.2).

Every chart answers one question about the data and uses TRAINING rows only, so nothing
seen here can leak information about the validation or test periods into model choices.

Charts (evaluation/figures/):
  eda_class_imbalance      How rare is fraud in each dataset?
  eda_amounts              Do fraudulent payments differ in size from normal ones? (real data)
  eda_hour_of_day          Does the fraud rate change with the hour of the day? (real data)
  eda_categories           Is fraud concentrated in some payment types or products?
  eda_history_ratio        Is a fraudulent payment unusual for that customer?
  eda_ieee_missing         How much of IEEE-CIS is missing? (shapes the model choice)
  eda_ulb_correlation      Which ULB components move with the fraud label?

Table (evaluation/results/eda_summary.csv): rows, features, fraud rate, missing values and
median amounts per dataset.

Usage:
  python evaluation/data_analysis.py
"""

from __future__ import annotations

import gc
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))  # lets this script import the other project folders

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.ticker import FuncFormatter

from preprocess_data import data_loaders as dl
from preprocess_data.build_preprocessed import get_split
from utils import plot_style as ps
from utils.paths import RESULTS_DIR

# The log-amount column of each dataset (all are log1p of the original amount) and its currency.
AMOUNT = {"ulb": ("log_amount", "EUR"), "ieee_cis": ("log_amt", "USD"), "xente": ("log_value", "UGX"),
          "paysim": ("log_amount", "units"), "sparkov": ("log_amt", "USD"), "banksim": ("log_amount", "EUR")}
# The customer's "amount / earlier average" feature, where the dataset has customer history.
HISTORY_RATIO = {"xente": "acct_amt_to_prev_mean", "sparkov": "card_amt_to_prev_mean",
                 "banksim": "cust_amt_to_prev_mean"}
CATEGORY = {"xente": "ProductCategory", "ieee_cis": "ProductCD", "paysim": "type"}


def money(v, _pos=None) -> str:
    """Tick label for an amount: 1, 10, 100, 1k, 10k, 1M ..."""
    v = float(np.round(v))  # undo tiny rounding from expm1(log1p(x))
    for size, unit in ((1e6, "M"), (1e3, "k")):
        if v >= size:
            return f"{v / size:g}{unit}"
    return f"{v:g}"


def load_train():
    """Training rows of every dataset (features + label), one dataset at a time."""
    for key in dl.REAL + dl.SYNTHETIC:
        split = get_split(key)
        yield key, split, split.X_train, split.y_train
        del split
        gc.collect()


def main():
    ps.setup()
    summary, train = [], {}
    keep_cols = {"ulb": None, "ieee_cis": None, "xente": None}  # real data: keep all columns for charts

    # ---- one pass over the data: the summary table and the columns the charts need
    for key, split, X, y in load_train():
        amt = AMOUNT.get(key, (None, None))[0]
        row = {"dataset": split.name, "kind": split.kind, "train_rows": len(X), "train_frauds": int(y.sum()),
               "fraud_rate_pct": 100 * y.mean(), "legit_per_fraud": (len(y) - y.sum()) / max(y.sum(), 1),
               "features": len(split.num_cols) + len(split.cat_cols),
               "numeric_features": len(split.num_cols), "category_features": len(split.cat_cols),
               "missing_cells_pct": 100 * X.isna().to_numpy().mean(),
               "features_with_missing": int(X.isna().any().sum())}
        if amt:
            a = np.expm1(X[amt].to_numpy(dtype="float64"))
            row.update({"median_amount_legit": np.median(a[y == 0]), "median_amount_fraud": np.median(a[y == 1]),
                        "currency": AMOUNT[key][1]})
        summary.append(row)
        cols = [c for c in [amt, "hour", CATEGORY.get(key), HISTORY_RATIO.get(key)] if c and c in X.columns]
        if key in keep_cols:
            cols = list(X.columns)
        train[key] = (split.name, X[cols].copy(), y.copy())
        if key == "ieee_cis":
            train["ieee_missing"] = X.isna().mean()
    pd.DataFrame(summary).to_csv(RESULTS_DIR / "eda_summary.csv", index=False, float_format="%.4f")

    # ---- 1. class imbalance
    s = pd.DataFrame(summary).iloc[::-1]
    fig, ax = plt.subplots(figsize=(6.3, 2.9))
    colours = [ps.BLUE if k == "real" else ps.ORANGE for k in s["kind"]]
    ax.barh(s["dataset"], s["fraud_rate_pct"], color=colours, height=0.6)
    ax.set_xscale("log")
    ax.set_xlabel("Fraud rate in the training period (% of rows, log scale)")
    for i, (rate, n, ratio) in enumerate(zip(s["fraud_rate_pct"], s["train_frauds"], s["legit_per_fraud"])):
        ax.text(rate * 1.08, i, f"{rate:.3g}%  ({n:,} frauds; 1 in {ratio + 1:,.0f})", va="center",
                fontsize=7.5, color=ps.INK_2)
    ax.set_xlim(0.08, 60)
    ax.set_xticks([0.1, 1, 10])
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, p: f"{v:g}%"))
    ax.grid(axis="y", visible=False)
    ax.legend(handles=[plt.Rectangle((0, 0), 1, 1, color=ps.BLUE), plt.Rectangle((0, 0), 1, 1, color=ps.ORANGE)],
              labels=["Real data (main baseline)", "Synthetic data (benchmark only)"],
              loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=2)
    ps.save(fig, "eda_class_imbalance")

    # ---- 2. amount distributions, fraud vs legitimate (real data)
    fig, axes = plt.subplots(1, 3, figsize=(7.2, 2.4))
    for ax, key in zip(axes, ["ulb", "ieee_cis", "xente"]):
        name, X, y = train[key]
        col, cur = AMOUNT[key]
        a = X[col].to_numpy(dtype="float64")
        bins = np.linspace(np.nanmin(a), np.nanmax(a), 40)
        for cls, mask in (("Legitimate", y == 0), ("Fraud", y == 1)):
            ax.hist(a[mask], bins=bins, density=True, histtype="step", linewidth=1.8,
                    color=ps.CLASS_COLOURS[cls], label=cls)
        ticks = [t for t in [1, 10, 100, 1e3, 1e4, 1e5, 1e6, 1e7] if np.log1p(t) <= bins[-1]]
        if len(ticks) > 6:
            ticks = ticks[::2]  # every other power of ten on wide ranges, so labels do not collide
        ax.set_xticks(np.log1p(ticks))
        ax.xaxis.set_major_formatter(FuncFormatter(lambda v, p: money(np.expm1(v))))
        ax.set_title(name)
        ax.set_xlabel(f"Amount ({cur}, log scale)")
        ax.set_yticks([])
    axes[0].set_ylabel("Share of transactions")
    axes[0].legend(loc="upper right")
    fig.tight_layout()
    ps.save(fig, "eda_amounts")

    # ---- 3. fraud rate by hour (real data)
    fig, axes = plt.subplots(1, 3, figsize=(7.2, 2.3), sharey=False)
    notes = {"ulb": "hours from the first record", "ieee_cis": "hours from the reference time",
             "xente": "hour of day (UTC)"}
    for ax, key in zip(axes, ["ulb", "ieee_cis", "xente"]):
        name, X, y = train[key]
        hour = np.floor(X["hour"].to_numpy()).astype(int) % 24
        rate = pd.Series(y).groupby(hour).mean() * 100
        ax.bar(rate.index, rate.to_numpy(), color=ps.BLUE, width=0.8)
        ax.axhline(100 * y.mean(), color=ps.INK_2, linewidth=1, linestyle="--")
        ax.set_title(name)
        ax.set_xlabel(notes[key])
        ax.set_xticks([0, 6, 12, 18, 23])
        ax.grid(axis="x", visible=False)
    axes[0].set_ylabel("Fraud rate (%)")
    axes[2].text(-0.5, 100 * train["xente"][2].mean(), "average", va="bottom", ha="left", fontsize=7.2,
                 color=ps.INK_2)
    fig.tight_layout()
    ps.save(fig, "eda_hour_of_day")

    # ---- 4. fraud rate by category
    fig, axes = plt.subplots(1, 3, figsize=(7.2, 2.6), gridspec_kw={"width_ratios": [1.4, 1, 0.8]})
    for ax, key in zip(axes, ["xente", "ieee_cis", "paysim"]):
        name, X, y = train[key]
        col = CATEGORY[key]
        g = pd.DataFrame({"c": X[col].astype(str), "y": y}).groupby("c")["y"].agg(["mean", "size", "sum"])
        g = g.sort_values("mean")
        ax.barh(g.index, 100 * g["mean"], color=ps.BLUE, height=0.6)
        for i, (r, n) in enumerate(zip(g["mean"], g["size"])):
            ax.text(100 * r, i, f" {100 * r:.2g}% of {n:,}", va="center", fontsize=7.2, color=ps.INK_2)
        ax.set_xlim(0, 100 * g["mean"].max() * 1.9)
        ax.set_title(f"{name}: {col}")
        ax.set_xlabel("Fraud rate (%)")
        ax.grid(axis="y", visible=False)
        ax.tick_params(axis="y", labelsize=7.6)
    fig.tight_layout()
    ps.save(fig, "eda_categories")

    # ---- 5. amount relative to the customer's earlier average
    fig, axes = plt.subplots(1, 3, figsize=(7.2, 2.3))
    for ax, key in zip(axes, ["xente", "sparkov", "banksim"]):
        name, X, y = train[key]
        r = np.log10(X[HISTORY_RATIO[key]].to_numpy(dtype="float64"))
        ok = np.isfinite(r)
        lo, hi = np.nanpercentile(r[ok], [0.5, 99.5])
        bins = np.linspace(min(lo, -2), max(hi, 2), 40)
        for cls, mask in (("Legitimate", y == 0), ("Fraud", y == 1)):
            ax.hist(np.clip(r[ok & mask], bins[0], bins[-1]), bins=bins, density=True, histtype="step",
                    linewidth=1.8, color=ps.CLASS_COLOURS[cls], label=cls)
        ax.axvline(0, color=ps.MUTED, linewidth=0.8)
        ax.set_xticks([-2, -1, 0, 1, 2])
        ax.set_xticklabels(["÷100", "÷10", "same", "×10", "×100"])
        ax.set_title(name)
        ax.set_yticks([])
    axes[0].set_ylabel("Share of transactions")
    fig.supxlabel("Amount compared with the customer's earlier average (log scale)", fontsize=9, color=ps.INK_2)
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower center", bbox_to_anchor=(0.5, 0.98), ncol=2)
    fig.tight_layout()
    ps.save(fig, "eda_history_ratio")

    # ---- 6. missing values in IEEE-CIS
    miss = train["ieee_missing"] * 100
    fig, ax = plt.subplots(figsize=(4.6, 2.3))
    ax.hist(miss, bins=np.linspace(0, 100, 21), color=ps.BLUE, rwidth=0.9)
    ax.set_xlabel("Missing values in a feature (% of training rows)")
    ax.set_ylabel("Number of features")
    ax.set_title(f"IEEE-CIS: {int((miss > 50).sum())} of {len(miss)} features are more than half empty")
    ax.grid(axis="x", visible=False)
    ps.save(fig, "eda_ieee_missing")

    # ---- 7. ULB: correlation of each component with the label
    name, X, y = train["ulb"]
    corr = X.apply(lambda c: np.corrcoef(c.to_numpy(dtype="float64"), y)[0, 1]).dropna()
    top = corr.reindex(corr.abs().sort_values(ascending=False).index[:12]).iloc[::-1]
    fig, ax = plt.subplots(figsize=(4.6, 2.8))
    ax.barh(top.index, top.to_numpy(), color=[ps.RED if v > 0 else ps.BLUE for v in top], height=0.6)
    ax.axvline(0, color=ps.MUTED, linewidth=0.8)
    ax.set_xlabel("Correlation with the fraud label (training rows)")
    ax.set_title("ULB: the 12 features most related to fraud")
    ax.grid(axis="y", visible=False)
    ps.save(fig, "eda_ulb_correlation")

    print(pd.DataFrame(summary).round(3).to_string(index=False))
    print(f"wrote charts to {ps.FIG_DIR} and {RESULTS_DIR / 'eda_summary.csv'}")


if __name__ == "__main__":
    main()
