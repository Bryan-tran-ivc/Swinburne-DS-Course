"""Customer-behaviour clustering analysis (project plan, work packages 2.4.1 and 2.4.2).

Uses the KMeans models trained by training_model/run_benchmark.py (checkpoint/<dataset>/kmeans.joblib).
KMeans never sees the fraud label; the label is only used here, afterwards, to describe the groups.

1. Number of groups: inertia (the elbow method) and silhouette score for k = 2..10 on a
   20,000-row training sample, next to the k the benchmark picked by silhouette.
2. Group profiles on all training rows: size, fraud rate, how much more fraud than average
   (lift), median amount, and the three inputs that most set the group apart. Groups get
   neutral names ("Group 1") - none is labelled as fraudulent.
3. Stability: KMeans is refitted with a different random seed; the adjusted Rand index
   (1 = identical groups, 0 = no better than chance) shows whether the groups are real.

Writes evaluation/results/cluster_k_selection.csv, cluster_profiles.csv, cluster_stability.csv

Usage:
  python evaluation/cluster_analysis.py
"""

from __future__ import annotations

import gc
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))  # lets this script import the other project folders

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.metrics import adjusted_rand_score, silhouette_score

from preprocess_data import data_loaders as dl
from preprocess_data.build_preprocessed import get_split
from utils.checkpoints import load_model
from utils.paths import RESULTS_DIR

SEED, OTHER_SEED = 42, 7
AMOUNT = {"ulb": "log_amount", "ieee_cis": "log_amt", "xente": "log_value", "paysim": "log_amount",
          "sparkov": "log_amt", "banksim": "log_amount"}


def analyse(key: str):
    split = get_split(key)
    saved = load_model(key, "kmeans")["model"]           # FraudModel: fitted preprocessing + KMeans scorer
    prep, scorer = saved.prep, saved.est
    Xt = np.asarray(prep.transform(split.X_train), dtype=np.float32)  # scaled numbers + one-hot categories
    names = list(prep.get_feature_names_out())
    y = split.y_train
    rng = np.random.default_rng(SEED)

    # ---- 1. how many groups?
    sample = Xt[rng.choice(len(Xt), size=min(20_000, len(Xt)), replace=False)]
    k_rows = []
    for k in range(2, 11):
        km = KMeans(n_clusters=k, n_init=4, random_state=SEED).fit(sample)
        sil = silhouette_score(sample, km.labels_, sample_size=min(5000, len(sample)), random_state=SEED)
        k_rows.append({"dataset": split.name, "k": k, "inertia": km.inertia_, "silhouette": sil,
                       "chosen": k == scorer.k_})

    # ---- 2. profiles of the groups the benchmark model found (all training rows)
    labels = scorer.km_.predict(Xt)
    mean, std = Xt.mean(axis=0), Xt.std(axis=0)
    std[std == 0] = 1.0
    overall = y.mean()
    profiles = []
    for c in range(scorer.k_):
        m = labels == c
        z = (scorer.km_.cluster_centers_[c] - mean) / std   # how far the centre sits from average, in SDs
        top = np.argsort(-np.abs(z))[:3]
        row = {"dataset": split.name, "group": f"Group {c + 1}", "rows": int(m.sum()), "share": m.mean(),
               "frauds": int(y[m].sum()), "fraud_rate": y[m].mean() if m.any() else np.nan,
               "lift": (y[m].mean() / overall) if m.any() and overall > 0 else np.nan,
               "stands_out_by": "; ".join(f"{names[i]} {z[i]:+.1f} sd" for i in top)}
        if key in AMOUNT:
            row["median_amount"] = float(np.median(np.expm1(split.X_train[AMOUNT[key]].to_numpy()[m]))) if m.any() else np.nan
        profiles.append(row)

    # ---- 3. same groups with another seed?
    fit_rows = rng.choice(len(Xt), size=min(100_000, len(Xt)), replace=False)
    other = KMeans(n_clusters=scorer.k_, n_init=4, random_state=OTHER_SEED).fit(Xt[fit_rows])
    ari = adjusted_rand_score(labels[fit_rows], other.labels_)
    stability = {"dataset": split.name, "k": scorer.k_, "seed_a": SEED, "seed_b": OTHER_SEED,
                 "adjusted_rand_index": ari, "rows_compared": len(fit_rows)}
    print(f"{split.name}: k={scorer.k_}, ARI between seeds {ari:.3f}, "
          f"fraud rate by group (%): {', '.join(f'{100 * p['fraud_rate']:.2f}' for p in profiles)}", flush=True)
    return k_rows, profiles, stability


def main():
    k_rows, profiles, stability = [], [], []
    for key in dl.REAL + dl.SYNTHETIC:
        a, b, c = analyse(key)
        k_rows += a; profiles += b; stability.append(c)
        gc.collect()
    pd.DataFrame(k_rows).to_csv(RESULTS_DIR / "cluster_k_selection.csv", index=False, float_format="%.4f")
    pd.DataFrame(profiles).to_csv(RESULTS_DIR / "cluster_profiles.csv", index=False, float_format="%.5f")
    pd.DataFrame(stability).to_csv(RESULTS_DIR / "cluster_stability.csv", index=False, float_format="%.4f")
    print(f"wrote cluster tables to {RESULTS_DIR}")


if __name__ == "__main__":
    main()
