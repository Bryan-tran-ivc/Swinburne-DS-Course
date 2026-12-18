"""Build the report's LaTeX tables from FraudLens-ML/evaluation/results, and copy its figures.

Every number in a table comes straight from a results file, so the report cannot drift from
the logged runs. Run with the FraudLens-ML environment:
  ../FraudLens-ML/.venv/bin/python make_tables.py
"""

from __future__ import annotations

import shutil
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
ML = HERE.parent / "FraudLens-ML"
RES = ML / "evaluation" / "results"
TAB = HERE / "tables"
FIG = HERE / "figures"
ORDER = ["ULB", "IEEE-CIS", "Xente", "PaySim", "Sparkov", "BankSim", "Bank Account Fraud"]
MODELS = ["Logistic Regression", "Random Forest", "XGBoost", "KMeans (distance score)", "LightGBM", "Isolation Forest"]
SHORT = {"Logistic Regression": "Logistic Regression", "Random Forest": "Random Forest", "XGBoost": "XGBoost",
         "KMeans (distance score)": "KMeans distance", "LightGBM": "LightGBM", "Isolation Forest": "Isolation Forest"}


def tex(s) -> str:
    """Escape text for LaTeX."""
    return (str(s).replace("\\", r"\textbackslash{}").replace("&", r"\&").replace("%", r"\%")
            .replace("_", r"\_").replace("#", r"\#"))


def f3(v) -> str:
    return f"{v:.3f}"


def f4(v) -> str:
    """Accuracy needs four decimals: at three, most models round to 0.999 or 1.000."""
    return f"{v:.4f}"


def write(name: str, lines: list[str]):
    TAB.mkdir(exist_ok=True)
    (TAB / f"{name}.tex").write_text("\n".join(lines) + "\n")


def final_name(r, short: bool = False) -> str:
    if r["source"] == "benchmark":
        return SHORT.get(r["model"], r["model"])
    if r["source"] == "winners_ieee_cis":
        return "Boosted-tree blend" if short else "Boosted-tree blend with client features"
    if r["model"].startswith("Tuned"):
        return "Tuned Random Forest"
    return "High-value model"


def main():
    summ = pd.read_csv(RES / "dataset_summary.csv").set_index("dataset")
    eda = pd.read_csv(RES / "eda_summary.csv").set_index("dataset")
    test = pd.read_csv(RES / "metrics_test.csv")
    final = pd.read_csv(RES / "final_models.csv").set_index("dataset")

    # ---- datasets
    info = {
        "ULB": ("Real", "European card payments, 2 days (2013)", "Kaggle (mlg-ulb)"),
        "IEEE-CIS": ("Real", "Vesta e-commerce payments, 6 months", "Kaggle competition"),
        "Xente": ("Real", "Ugandan mobile money, Nov 2018--Feb 2019", "Zindi competition"),
        "PaySim": ("Synthetic", "Mobile-money transfers, 30 days", "Kaggle (ealaxi)"),
        "Sparkov": ("Synthetic", "US card payments, 2019--2020", "Kaggle (kartik2112)"),
        "BankSim": ("Synthetic", "Spanish card payments, 180 days", "Kaggle (ealaxi)"),
        "Bank Account Fraud": ("Synthetic", "Account-opening applications, 8 months", "Kaggle (sgpjesus)"),
    }
    L = [r"\begin{tabular}{@{}ll>{\raggedright\arraybackslash}p{4.2cm}rrr@{}}", r"\toprule",
         r"Dataset & Role & Content & Rows used & Features & Fraud (train) \\", r"\midrule"]
    for d in ORDER:
        s = summ.loc[d]
        rows = int(s.train_rows + s.val_rows + s.test_rows)
        L.append(f"{tex(d)} & {info[d][0]} & {info[d][1]} & {rows:,} & {int(s.features)} & "
                 f"{eda.loc[d, 'fraud_rate_pct']:.2f}\\% \\\\")
        if d == "Xente":
            L.append(r"\midrule")
    L += [r"\bottomrule", r"\end{tabular}"]
    write("datasets", L)

    # ---- real-data results: every model plus the final model
    L = [r"\begin{tabular}{@{}llrrrrr@{}}", r"\toprule",
         r"Dataset & Model & Accuracy & Precision & Recall & F1 & PR-AUC \\", r"\midrule"]
    for d in ORDER[:3]:
        t = test[test.dataset == d].set_index("model")
        best = t.loc[MODELS, "f1"].idxmax()
        for i, m in enumerate(MODELS):
            r = t.loc[m]
            name = SHORT[m] + (" $\\dagger$" if m == best else "")
            L.append(f"{tex(d) if i == 0 else ''} & {name} & {f4(r.accuracy)} & {f3(r.precision)} & "
                     f"{f3(r.recall)} & {f3(r.f1)} & {f3(r.pr_auc)} \\\\")
        fr = final.loc[d]
        L.append(f" & \\textbf{{Final: {tex(final_name(fr, short=True))}}} & \\textbf{{{f4(fr.accuracy)}}} & "
                 f"\\textbf{{{f3(fr.precision)}}} & \\textbf{{{f3(fr.recall)}}} & \\textbf{{{f3(fr.f1)}}} & "
                 f"\\textbf{{{f3(fr.pr_auc)}}} \\\\")
        if d != "Xente":
            L.append(r"\midrule")
    L += [r"\bottomrule", r"\end{tabular}"]
    write("results_real", L)

    # ---- synthetic results (appendix)
    L = [r"\begin{tabular}{@{}llrrrrr@{}}", r"\toprule",
         r"Dataset & Model & Accuracy & Precision & Recall & F1 & PR-AUC \\", r"\midrule"]
    for d in ORDER[3:]:
        t = test[test.dataset == d].set_index("model")
        best = t.loc[MODELS, "f1"].idxmax()
        for i, m in enumerate(MODELS):
            r = t.loc[m]
            name = SHORT[m] + (" $\\dagger$" if m == best else "")
            L.append(f"{tex(d) if i == 0 else ''} & {name} & {f4(r.accuracy)} & {f3(r.precision)} & "
                     f"{f3(r.recall)} & {f3(r.f1)} & {f3(r.pr_auc)} \\\\")
        if d != ORDER[-1]:
            L.append(r"\midrule")
    L += [r"\bottomrule", r"\end{tabular}"]
    write("results_synthetic", L)

    # ---- final models, all datasets
    L = [r"\begin{tabular}{@{}l>{\raggedright\arraybackslash}p{3.6cm}rrrrrr@{}}", r"\toprule",
         r"Dataset & Final model & \shortstack[r]{Val.\\PR-AUC} & Accuracy & Precision & Recall & F1 & \shortstack[r]{Accuracy if\\nothing flagged} \\",
         r"\midrule"]
    for d in ORDER:
        r = final.loc[d]
        nothing = 1 - summ.loc[d, "test_fraud_rate"]
        L.append(f"{tex(d)} & {tex(final_name(r))} & {f3(r.val_pr_auc)} & {f4(r.accuracy)} & {f3(r.precision)} & "
                 f"{f3(r.recall)} & {f3(r.f1)} & {f4(nothing)} \\\\")
        if d == "Xente":
            L.append(r"\midrule")
    L += [r"\bottomrule", r"\end{tabular}"]
    write("final_models", L)

    # ---- regression
    reg = pd.read_csv(RES / "regression_metrics.csv")
    reg = reg[reg.split == "test"]
    L = [r"\begin{tabular}{@{}llrrrr@{}}", r"\toprule",
         r"Dataset & Method & MAE (log) & RMSE (log) & $R^2$ (log) & MAE (currency) \\", r"\midrule"]
    for d in ["Xente", "Sparkov", "BankSim"]:
        g = reg[reg.dataset == d]
        for i, r in enumerate(g.itertuples()):
            name = r.model.replace("Random Forest regressor", r"\textbf{Random Forest regressor}")
            L.append(f"{d if i == 0 else ''} & {name.replace(chr(39), '’')} & {f3(r.mae_log)} & {f3(r.rmse_log)} & "
                     f"{f3(r.r2_log)} & {r.mae_amount:,.1f} {r.currency} \\\\")
        if d != "BankSim":
            L.append(r"\midrule")
    L += [r"\bottomrule", r"\end{tabular}"]
    write("regression", L)

    # ---- clustering
    ks = pd.read_csv(RES / "cluster_k_selection.csv")
    prof = pd.read_csv(RES / "cluster_profiles.csv")
    stab = pd.read_csv(RES / "cluster_stability.csv").set_index("dataset")
    L = [r"\begin{tabular}{@{}lrrrrr@{}}", r"\toprule",
         r"Dataset & $k$ & Silhouette & Seed agreement (ARI) & Highest group fraud rate & Lift \\", r"\midrule"]
    for d in ORDER:
        k = int(stab.loc[d, "k"])
        sil = ks[(ks.dataset == d) & (ks.k == k)].silhouette.iat[0]
        p = prof[prof.dataset == d].sort_values("fraud_rate").iloc[-1]
        L.append(f"{tex(d)} & {k} & {sil:.3f} & {stab.loc[d, 'adjusted_rand_index']:.3f} & "
                 f"{100 * p.fraud_rate:.2f}\\% & {p.lift:.1f}$\\times$ \\\\")
        if d == "Xente":
            L.append(r"\midrule")
    L += [r"\bottomrule", r"\end{tabular}"]
    write("clusters", L)

    # ---- figures: copy the vector PDFs next to the report so it compiles on its own (e.g. on Overleaf)
    FIG.mkdir(exist_ok=True)
    for f in (ML / "evaluation" / "figures").glob("*.pdf"):
        shutil.copy2(f, FIG / f.name)
    print(f"wrote {len(list(TAB.glob('*.tex')))} tables and copied {len(list(FIG.glob('*.pdf')))} figures")


if __name__ == "__main__":
    main()
