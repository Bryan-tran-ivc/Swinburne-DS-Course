"""Charts of the model results for the report (evaluation/figures/results_*.pdf and .png).

Run after training, the regression, the cluster analysis and select_final_models.py.
The test-set charts (PR curves, confusion matrices, feature importance) re-score the saved
test tables with the saved models in checkpoint/, so they show exactly the logged models.

  results_f1_heatmap          test F1 of every model on every dataset
  results_real_prf            precision, recall and F1 on the three real datasets
  results_accuracy_paradox    accuracy vs "flag nothing" vs F1, per dataset
  results_pr_curves           precision-recall curves on the real test sets
  results_confusion           confusion matrices of the three final models
  results_val_vs_test         validation vs test PR-AUC (does the result hold over time?)
  results_drift               fraud rate over time, with the train/validation/test periods
  results_feature_importance  the inputs the final models rely on most
  results_regression          expected-amount regression and the amount-gap experiment
  results_clusters            choosing k, and fraud rate per behaviour group

Usage:
  python evaluation/plots.py
"""

from __future__ import annotations

import gc
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))  # lets this script import the other project folders

import joblib
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import LinearSegmentedColormap
from sklearn.metrics import confusion_matrix, precision_recall_curve

from training_model import models as mdl
from training_model.predict import load_scorer
from utils import plot_style as ps
from utils.checkpoints import load_model
from utils.paths import CHECKPOINT_DIR, PREPROCESSED_DIR, RESULTS_DIR
from utils.tables import LABEL, load_parts

REAL = [("ulb", "ULB"), ("ieee_cis", "IEEE-CIS"), ("xente", "Xente")]
ORDER = ["ULB", "IEEE-CIS", "Xente", "PaySim", "Sparkov", "BankSim", "Bank Account Fraud"]
MODELS = [mdl.MODEL_INFO[k][0] for k in mdl.ALL_MODELS]
SHORT = {"Logistic Regression": "LogReg", "Random Forest": "RF", "XGBoost": "XGBoost",
         "KMeans (distance score)": "KMeans", "LightGBM": "LightGBM", "Isolation Forest": "IsoForest"}
CMAP = LinearSegmentedColormap.from_list("seq_blue", ps.SEQ_BLUE)


def final_label(row) -> str:
    """Short name of a final model for chart labels."""
    if row["source"] == "benchmark":
        return f"{SHORT.get(row['model'], row['model'])} (final)"
    if row["source"] == "winners_ieee_cis":
        return "Boosted blend (final)"
    return "Tuned RF (final)" if row["model"].startswith("Tuned") else "High-value model (final)"


def test_scores(key: str, final: dict) -> dict:
    """Test labels and scores of the six benchmark models and the final model on one dataset."""
    parts, _ = load_parts(PREPROCESSED_DIR / key)
    test = parts["test"]
    y = test.pop(LABEL).to_numpy()
    out = {"y": y, "scores": {}}
    for k in mdl.ALL_MODELS:
        saved = load_model(key, k)
        out["scores"][mdl.MODEL_INFO[k][0]] = saved["model"].score(test[saved["num_cols"] + saved["cat_cols"]])
    f = final[key]
    if f["source"] != "benchmark":   # the final model reads its own table; its rows are the same test rows
        score, _, entry = load_scorer(key)
        fparts, _ = load_parts(PREPROCESSED_DIR / entry["table"])
        ft = fparts["test"]
        assert np.array_equal(ft[LABEL].to_numpy(), y), "final model's test rows do not match"
        out["final"] = score(ft)
    else:
        out["final"] = out["scores"][f["model"]]
    out["final_threshold"] = f["threshold"]
    return out


def main():
    ps.setup()
    test = pd.read_csv(RESULTS_DIR / "metrics_test.csv")
    val = pd.read_csv(RESULTS_DIR / "metrics_validation.csv")
    finals = pd.read_csv(RESULTS_DIR / "final_models.csv")
    final = {r["dataset_key"]: r for r in finals.to_dict("records")}
    summary = pd.read_csv(RESULTS_DIR / "dataset_summary.csv")

    # ---- 1. F1 heatmap
    f1 = test.pivot(index="dataset", columns="model", values="f1").reindex(index=ORDER, columns=MODELS)
    f1["Final model"] = [final[k]["f1"] for k in ["ulb", "ieee_cis", "xente", "paysim", "sparkov", "banksim", "baf"]]
    fig, ax = plt.subplots(figsize=(7.2, 3.3))
    ax.imshow(f1.to_numpy(), cmap=CMAP, vmin=0, vmax=1, aspect="auto")
    for i in range(f1.shape[0]):
        best = np.nanargmax(f1.iloc[i, :6].to_numpy())
        for j in range(f1.shape[1]):
            v = f1.iat[i, j]
            ax.text(j, i, f"{v:.2f}", ha="center", va="center", fontsize=8,
                    color="white" if v > 0.55 else ps.INK, fontweight="bold" if j == best else "normal")
    ax.axvline(5.5, color="white", linewidth=4)
    ax.axhline(2.5, color="white", linewidth=4)
    ax.set_xticks(range(f1.shape[1]), [SHORT.get(c, c) for c in f1.columns])
    ax.set_yticks(range(f1.shape[0]), f1.index)
    ax.tick_params(length=0)
    ax.grid(False)
    for s in ax.spines.values():
        s.set_visible(False)
    ax.set_title("Test F1 (bold = best of the six models; top three rows are real data)", loc="left")
    ps.save(fig, "results_f1_heatmap")

    # ---- 2. precision / recall / F1 on the real datasets
    fig, axes = plt.subplots(3, 1, figsize=(7.2, 6.6), sharey=True)
    for ax, (key, name) in zip(axes, REAL):
        d = test[test.dataset == name].set_index("model").reindex(MODELS)
        labels = [SHORT[m] for m in MODELS]
        vals = {m: d[m].to_numpy() for m in ("precision", "recall", "f1")}
        if final[key]["source"] != "benchmark":
            labels.append(final_label(final[key]).replace(" (final)", "\n(final)"))
            for m in vals:
                vals[m] = np.append(vals[m], final[key][m])
        x = np.arange(len(labels))
        for i, (m, colour) in enumerate(zip(("precision", "recall", "f1"), (ps.BLUE, ps.ORANGE, ps.AQUA))):
            ax.bar(x + (i - 1) * 0.26, vals[m], width=0.24, color=colour, label=m.capitalize() if m != "f1" else "F1")
        for xi, v in zip(x, vals["f1"]):
            ax.text(xi + 0.26, v + 0.02, f"{v:.2f}", ha="center", fontsize=7.2, color=ps.INK_2)
        ax.set_xticks(x, labels)
        ax.set_ylim(0, 1.12)
        ax.set_title(f"{name} (test set)" + ("  -  final model = XGBoost" if key == "ulb" else ""), loc="left")
        ax.grid(axis="x", visible=False)
    axes[0].legend(ncol=3, loc="lower center", bbox_to_anchor=(0.5, 1.12))
    fig.tight_layout()
    ps.save(fig, "results_real_prf")

    # ---- 3. accuracy paradox: accuracy of flagging nothing vs the final model
    fig, ax = plt.subplots(figsize=(6.4, 3.0))
    rows = []
    for key, f in final.items():
        s = summary[summary.dataset == f["dataset"]].iloc[0]
        rows.append((f["dataset"], 1 - s["test_fraud_rate"], f["accuracy"], f["f1"]))
    rows.sort(key=lambda r: ORDER.index(r[0]), reverse=True)
    yy = np.arange(len(rows))
    ax.scatter([r[1] for r in rows], yy, s=46, color=ps.MUTED, label="Accuracy of flagging nothing", zorder=3)
    ax.scatter([r[2] for r in rows], yy, s=46, color=ps.BLUE, label="Accuracy of the final model", zorder=3)
    ax.scatter([r[3] for r in rows], yy, s=46, color=ps.ORANGE, marker="D", label="F1 of the final model", zorder=3)
    for i, r in enumerate(rows):
        ax.plot([r[3], r[2]], [i, i], color=ps.GRID, linewidth=2, zorder=1)
    ax.set_yticks(yy, [r[0] for r in rows])
    ax.set_xlim(0, 1.02)
    ax.set_xlabel("Score on the test set")
    ax.legend(loc="lower center", bbox_to_anchor=(0.45, 1.0), ncol=3, fontsize=7.5)
    ax.grid(axis="y", visible=False)
    ps.save(fig, "results_accuracy_paradox")

    # ---- 4-5. PR curves and confusion matrices (re-scored from the checkpoints)
    scored = {}
    for key, name in REAL:
        scored[key] = test_scores(key, final)
        gc.collect()
    fig, axes = plt.subplots(1, 3, figsize=(7.2, 2.9))
    for ax, (key, name) in zip(axes, REAL):
        sc = scored[key]
        y = sc["y"]
        for m in MODELS:
            p, r, _ = precision_recall_curve(y, sc["scores"][m])
            ax.plot(r, p, color=ps.MODEL_COLOURS[m], linewidth=1.3, label=SHORT[m])
        if final[key]["source"] != "benchmark":
            p, r, _ = precision_recall_curve(y, sc["final"])
            ax.plot(r, p, color=ps.VIOLET, linewidth=1.8, linestyle="--", label="Final model")
        ax.axhline(y.mean(), color=ps.MUTED, linewidth=0.8, linestyle=":")
        ax.set_title(name)
        ax.set_xlabel("Recall")
        ax.set_xlim(0, 1)
        ax.set_ylim(0, 1.02)
    axes[0].set_ylabel("Precision")
    handles, labels = axes[1].get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower center", bbox_to_anchor=(0.5, 0.98), ncol=7, fontsize=7.5)
    fig.tight_layout()
    ps.save(fig, "results_pr_curves")

    fig, axes = plt.subplots(1, 3, figsize=(7.2, 2.5))
    for ax, (key, name) in zip(axes, REAL):
        sc = scored[key]
        pred = (sc["final"] >= sc["final_threshold"]).astype(int)
        cm = confusion_matrix(sc["y"], pred, labels=[0, 1])
        share = cm / cm.sum(axis=1, keepdims=True)
        ax.imshow(share, cmap=CMAP, vmin=0, vmax=1)
        for i in range(2):
            for j in range(2):
                ax.text(j, i, f"{cm[i, j]:,}\n{share[i, j]:.1%}", ha="center", va="center", fontsize=8,
                        color="white" if share[i, j] > 0.55 else ps.INK)
        ax.set_xticks([0, 1], ["Not flagged", "Flagged"])
        ax.set_yticks([0, 1], ["Legitimate", "Fraud"])
        ax.set_title(f"{name}: {final_label(final[key]).replace(' (final)', '')}", fontsize=8.5)
        ax.grid(False)
        ax.tick_params(length=0)
        for s in ax.spines.values():
            s.set_visible(False)
        assert cm[1, 1] == final[key]["tp"] and cm[0, 1] == final[key]["fp"], "re-scored result differs from the log"
    fig.tight_layout()
    ps.save(fig, "results_confusion")

    # ---- 6. validation vs test PR-AUC
    fig, axes = plt.subplots(1, 3, figsize=(7.2, 2.7), sharey=True)
    for ax, (key, name) in zip(axes, REAL):
        v = val[val.dataset == name].set_index("model")["pr_auc"].reindex(MODELS)
        t = test[test.dataset == name].set_index("model")["pr_auc"].reindex(MODELS)
        labels, vv, tt = [SHORT[m] for m in MODELS], list(v), list(t)
        labels.append("Final model")  # on ULB this is XGBoost again, so all panels have the same rows
        vv.append(final[key]["val_pr_auc"]); tt.append(final[key]["pr_auc"])
        yy = np.arange(len(labels))[::-1]
        for yi, a, b in zip(yy, vv, tt):
            ax.plot([a, b], [yi, yi], color=ps.GRID, linewidth=2.5, zorder=1)
        ax.scatter(vv, yy, color=ps.BLUE, s=30, zorder=3, label="Validation")
        ax.scatter(tt, yy, color=ps.ORANGE, s=30, zorder=3, label="Test")
        ax.set_yticks(yy, labels)
        ax.set_xlim(0, 1)
        ax.set_title(name)
        ax.set_xlabel("PR-AUC")
        ax.grid(axis="y", visible=False)
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower center", bbox_to_anchor=(0.5, 0.98), ncol=2)
    fig.tight_layout()
    ps.save(fig, "results_val_vs_test")

    # ---- 7. fraud rate over time
    fig, axes = plt.subplots(1, 3, figsize=(7.2, 2.4))
    for ax, (key, name) in zip(axes, REAL):
        parts, _ = load_parts(PREPROCESSED_DIR / key)
        ys = [parts[p][LABEL].to_numpy() for p in ("train", "val", "test")]
        y = np.concatenate(ys)
        blocks = np.array_split(np.arange(len(y)), 40)
        centres = [b.mean() / len(y) for b in blocks]
        ax.plot(centres, [100 * y[b].mean() for b in blocks], color=ps.BLUE, linewidth=1.6, marker="o", markersize=3)
        edges = np.cumsum([0] + [len(v) for v in ys]) / len(y)
        for (a, b), lab, shade in zip(zip(edges[:-1], edges[1:]), ("train", "val", "test"),
                                      ("#ffffff", "#f3f2ee", "#e9e8e3")):
            ax.axvspan(a, b, color=shade, zorder=0)
            ax.text((a + b) / 2, 0.97, lab, transform=ax.get_xaxis_transform(), ha="center", va="top",
                    fontsize=7.2, color=ps.INK_2)
        ax.set_title(name)
        ax.set_xlim(0, 1)
        ax.set_xticks([])
        ax.set_ylim(0, max(100 * y[b].mean() for b in blocks) * 1.25)
        del parts
    axes[0].set_ylabel("Fraud rate (%)")
    fig.supxlabel("Rows in time order, in 40 equal blocks", fontsize=9, color=ps.INK_2)
    fig.tight_layout()
    ps.save(fig, "results_drift")

    # ---- 8. feature importance of the final models
    fig, axes = plt.subplots(1, 3, figsize=(7.2, 3.0))
    for ax, (key, name) in zip(axes, REAL):
        f = final[key]
        saved = joblib.load(CHECKPOINT_DIR / f["checkpoint"])
        if f["source"] == "benchmark":
            m = saved["model"]
            imp = pd.Series(m.est.feature_importances_, index=m.prep.get_feature_names_out())
            how = "XGBoost gain"
        elif f["source"] == "winners_ieee_cis":
            ms, feats = saved["models"], saved["features"]
            parts = [pd.Series(ms["XGBoost"].feature_importances_, index=feats),
                     pd.Series(ms["LightGBM"].booster_.feature_importance("gain"), index=feats),
                     pd.Series(ms["CatBoost"].get_feature_importance(), index=feats)]
            imp = sum(p / p.sum() for p in parts) / 3
            how = "mean share of the three models"
        else:
            est, enc = saved["models"][f["member"]], saved["encoder"]
            names = [n.replace("_", " = ", 1) for n in enc.get_feature_names_out(saved["category_cols"])]
            imp = pd.Series(est.feature_importances_, index=names + saved["number_cols"])
            how = "Random Forest impurity"
        imp = (imp / imp.sum()).sort_values(ascending=False).head(10)[::-1]
        ax.barh([str(i)[:36] for i in imp.index], imp.to_numpy(), color=ps.BLUE, height=0.6)
        ax.set_title(f"{name}", fontsize=9)
        ax.set_xlabel(f"Share of importance\n({how})", fontsize=7.5)
        ax.tick_params(axis="y", labelsize=7.4)
        ax.grid(axis="y", visible=False)
    fig.tight_layout()
    ps.save(fig, "results_feature_importance")

    # ---- 9. expected-amount regression
    reg = pd.read_csv(RESULTS_DIR / "regression_metrics.csv")
    gap = pd.read_csv(RESULTS_DIR / "amount_gap_experiment.csv")
    fig, axes = plt.subplots(1, 3, figsize=(7.2, 2.6), gridspec_kw={"width_ratios": [1.2, 1, 1.1]})
    ax = axes[0]
    r = reg[reg.split == "test"]
    names = list(dict.fromkeys(r.dataset))
    methods = ["Random Forest regressor", "Customer's earlier average", "Overall median"]
    for i, (meth, colour) in enumerate(zip(methods, (ps.BLUE, ps.ORANGE, ps.AQUA))):
        v = [r[(r.dataset == d) & (r.model == meth)]["mae_log"].iat[0] for d in names]
        ax.bar(np.arange(len(names)) + (i - 1) * 0.26, v, width=0.24, color=colour,
               label=meth.replace("Random Forest regressor", "RF regressor"))
    ax.set_xticks(range(len(names)), names)
    ax.set_ylabel("MAE of log amount (test)")
    ax.set_ylim(0, 2.6)
    ax.set_title("Error on normal payments", fontsize=9)
    ax.legend(fontsize=7.2, loc="upper right")
    ax.grid(axis="x", visible=False)
    # predicted vs actual, Sparkov test (normal payments)
    ax = axes[1]
    sp, _ = load_parts(PREPROCESSED_DIR / "sparkov")
    t = sp["test"]
    t = t[t[LABEL] == 0].sample(40_000, random_state=42)
    rs = load_model("sparkov", "rf_regressor_expected_amount")
    pred = rs["model"].predict(t[rs["num_cols"] + rs["cat_cols"]])
    ax.hexbin(t[rs["target"]], pred, gridsize=35, cmap=CMAP, mincnt=1, bins="log", linewidths=0)
    lim = [0, max(t[rs["target"]].max(), pred.max())]
    ax.plot(lim, lim, color=ps.INK_2, linewidth=0.8)
    ticks = [1, 10, 100, 1000]
    ax.set_xticks(np.log1p(ticks), [f"{v:g}" for v in ticks])
    ax.set_yticks(np.log1p(ticks), [f"{v:g}" for v in ticks])
    ax.set_xlabel("Actual amount (USD)")
    ax.set_ylabel("Expected amount (USD)")
    ax.set_title("Sparkov, normal test payments", fontsize=9)
    ax.grid(False)
    del sp
    # PR-AUC with and without the amount gap
    ax = axes[2]
    g = gap[gap.family == "classifier"]
    for i, (variant, colour) in enumerate(zip(["XGBoost (benchmark inputs)", "XGBoost + amount gap"], (ps.BLUE, ps.ORANGE))):
        v = [g[(g.dataset == d) & (g.variant == variant)]["pr_auc"].iat[0] for d in names]
        ax.bar(np.arange(len(names)) + (i - 0.5) * 0.36, v, width=0.34, color=colour,
               label="XGBoost" if i == 0 else "XGBoost + amount gap")
        for xi, vv in zip(np.arange(len(names)) + (i - 0.5) * 0.36, v):
            ax.text(xi, vv + 0.02, f"{vv:.3f}", ha="center", va="bottom", rotation=90, fontsize=7.2,
                    color=ps.INK_2)
    ax.set_xticks(range(len(names)), names)
    ax.set_ylim(0, 1.85)  # headroom so the legend sits above the value labels
    ax.set_yticks([0, 0.25, 0.5, 0.75, 1.0])
    ax.set_ylabel("Test PR-AUC")
    ax.set_title("Gap as an extra fraud input", fontsize=9)
    ax.legend(fontsize=7.2, loc="upper left")
    ax.grid(axis="x", visible=False)
    fig.tight_layout()
    ps.save(fig, "results_regression")

    # ---- 10. clusters
    ks = pd.read_csv(RESULTS_DIR / "cluster_k_selection.csv")
    prof = pd.read_csv(RESULTS_DIR / "cluster_profiles.csv")
    fig, axes = plt.subplots(1, 3, figsize=(7.2, 2.5), gridspec_kw={"width_ratios": [1.2, 0.8, 1.2]})
    ax = axes[0]
    for (key, name), colour in zip(REAL + [("sparkov", "Sparkov")], (ps.BLUE, ps.ORANGE, ps.AQUA, ps.YELLOW)):
        d = ks[ks.dataset == name]
        ax.plot(d.k, d.silhouette, color=colour, marker="o", markersize=3.5, linewidth=1.6, label=name)
        ch = d[d.chosen]
        ax.scatter(ch.k, ch.silhouette, s=70, facecolors="none", edgecolors=ps.INK, linewidths=1, zorder=4)
    ax.set_xlabel("Number of groups (k)")
    ax.set_ylabel("Silhouette score")
    ax.set_title("Choosing k (circle = chosen)", fontsize=9)
    ax.legend(fontsize=7.2)
    for ax, name in zip(axes[1:], ["IEEE-CIS", "Sparkov"]):
        d = prof[prof.dataset == name]
        ax.bar(range(len(d)), 100 * d.fraud_rate, color=ps.BLUE, width=0.7)
        overall = 100 * (d.frauds.sum() / d.rows.sum())
        ax.axhline(overall, color=ps.INK_2, linewidth=1, linestyle="--")
        ax.set_xticks(range(len(d)), [str(i + 1) for i in range(len(d))])
        ax.set_xlabel("Group")
        ax.set_ylabel("Fraud rate (%)")
        ax.set_title(f"{name}: fraud rate per group", fontsize=9)
        ax.grid(axis="x", visible=False)
    fig.tight_layout()
    ps.save(fig, "results_clusters")

    print(f"wrote result charts to {ps.FIG_DIR}")


if __name__ == "__main__":
    main()
