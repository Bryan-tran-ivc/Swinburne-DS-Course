"""How every model is scored: pick the threshold on validation, then measure the test set once."""

from __future__ import annotations

import numpy as np
from sklearn.metrics import (accuracy_score, average_precision_score, confusion_matrix,
                             f1_score, precision_recall_curve, precision_score, recall_score,
                             roc_auc_score)


def best_f1_threshold(y, s):
    """The score cut-off with the highest F1 on the given (validation) labels and scores."""
    p, r, t = precision_recall_curve(y, s)
    f = 2 * p * r / np.clip(p + r, 1e-12, None)  # F1 at every candidate threshold
    i = int(np.nanargmax(f[:-1])) if len(t) else 0
    return float(t[i]) if len(t) else 0.5


def metrics(y, s, thr):
    """Accuracy, precision, recall and F1 at threshold thr (score >= thr means "flag"),
    plus the threshold-free PR-AUC and ROC-AUC and the confusion-matrix counts."""
    pred = (s >= thr).astype(int)
    tn, fp, fn, tp = confusion_matrix(y, pred, labels=[0, 1]).ravel()
    return {
        "accuracy": accuracy_score(y, pred),
        "precision": precision_score(y, pred, zero_division=0),
        "recall": recall_score(y, pred, zero_division=0),
        "f1": f1_score(y, pred, zero_division=0),
        "pr_auc": average_precision_score(y, s),
        "roc_auc": roc_auc_score(y, s),
        "tp": int(tp), "fp": int(fp), "fn": int(fn), "tn": int(tn), "alerts": int(tp + fp),
    }
