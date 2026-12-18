"""One chart style for every figure, so the report's charts read as one set.

Colours come from a colour-blind-checked categorical palette, used in a fixed order.
Each model keeps the same colour in every chart (colour follows the model, never its rank).
Figures are saved as vector PDF (for the LaTeX report) and PNG (for quick viewing).
"""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # draw to files only; no window is opened
import matplotlib.pyplot as plt

from utils.paths import ROOT

FIG_DIR = ROOT / "evaluation" / "figures"

# Categorical palette (fixed order).
BLUE, ORANGE, AQUA, YELLOW, MAGENTA, GREEN, VIOLET, RED = (
    "#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#6250d6", "#e34948")
INK, INK_2, MUTED, GRID = "#0b0b0b", "#52514e", "#8a8984", "#e4e3df"
SEQ_BLUE = ["#cde2fb", "#9ec5f4", "#6da7ec", "#3987e5", "#256abf", "#184f95", "#0d366b"]

MODEL_COLOURS = {
    "Logistic Regression": BLUE, "Random Forest": ORANGE, "XGBoost": AQUA,
    "KMeans (distance score)": YELLOW, "LightGBM": MAGENTA, "Isolation Forest": GREEN,
    "Final model": VIOLET,
}
CLASS_COLOURS = {"Legitimate": BLUE, "Fraud": ORANGE}


def setup():
    """Apply the shared look: a plain sans-serif font, light grid, no top/right frame."""
    plt.rcParams.update({
        "font.family": "DejaVu Sans",      # ships with matplotlib
        "font.size": 9.5, "axes.titlesize": 10, "axes.labelsize": 9.5,
        "xtick.labelsize": 8.5, "ytick.labelsize": 8.5, "legend.fontsize": 8.5,
        "axes.edgecolor": MUTED, "axes.labelcolor": INK_2, "text.color": INK,
        "xtick.color": INK_2, "ytick.color": INK_2,
        "axes.spines.top": False, "axes.spines.right": False,
        "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6,
        "axes.axisbelow": True, "legend.frameon": False,
        "figure.dpi": 150, "savefig.dpi": 200, "savefig.bbox": "tight",
        "pdf.fonttype": 42,                # embed fonts as TrueType in the PDF
        "lines.linewidth": 2, "patch.linewidth": 0,
    })


def save(fig, name: str) -> Path:
    """Save a figure as evaluation/figures/<name>.pdf and .png and close it."""
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIG_DIR / f"{name}.pdf")
    fig.savefig(FIG_DIR / f"{name}.png")
    plt.close(fig)
    return FIG_DIR / f"{name}.pdf"
