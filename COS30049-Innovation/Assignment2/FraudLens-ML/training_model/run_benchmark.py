"""Train and test every model on every dataset.

For each dataset (each with its own features and time-based split):
  1. read the cleaned tables from preprocessed_df/ (built from dataset/ if missing),
  2. fit the model on the training set (labels unused for unsupervised models),
  3. choose the alert threshold that gives the best F1 on the validation set,
  4. open the test set once and report accuracy, precision, recall and F1 at
     that threshold, plus PR-AUC, ROC-AUC and the confusion matrix,
  5. save the fitted model and its threshold to checkpoint/<dataset>/.

Results for different datasets are kept separate and never averaged together.

Usage:
  python training_model/run_benchmark.py                       # everything
  python training_model/run_benchmark.py --datasets ulb xente  # a subset
  python training_model/run_benchmark.py --models xgboost lightgbm
"""

from __future__ import annotations

import argparse
import gc
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))  # lets this script import the other project folders

from evaluation.metrics import best_f1_threshold, metrics
from preprocess_data import data_loaders as dl
from preprocess_data.build_preprocessed import get_split
from training_model import models as mdl
from utils.checkpoints import save_model
from utils.paths import RESULTS_DIR as OUT


def log(msg, fh):
    line = f"[{datetime.now().strftime('%H:%M:%S')}] {msg}"
    print(line, flush=True)
    fh.write(line + "\n")
    fh.flush()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--datasets", nargs="*", default=dl.REAL + dl.SYNTHETIC)
    ap.add_argument("--models", nargs="*", default=mdl.ALL_MODELS)
    args = ap.parse_args()

    OUT.mkdir(parents=True, exist_ok=True)
    rows_path = OUT / "runs.jsonl"
    summ_path = OUT / "dataset_summary.jsonl"
    with open(OUT / "run_log.txt", "a") as fh, open(rows_path, "a") as rows, open(summ_path, "a") as summ:
        log(f"=== run started {datetime.now(timezone.utc).isoformat()} datasets={args.datasets} models={args.models}", fh)
        for ds in args.datasets:
            # Load the cleaned, time-split tables and record their size in the summary log.
            t0 = time.time()
            split = get_split(ds)
            s = split.summary()
            s["dropped"] = split.dropped
            s["loaded_utc"] = datetime.now(timezone.utc).isoformat()
            summ.write(json.dumps(s) + "\n"); summ.flush()
            log(f"{split.name} ({split.kind}) loaded in {time.time()-t0:.0f}s | "
                f"train {s['train_rows']:,} ({s['train_fraud']} fraud) | val {s['val_rows']:,} ({s['val_fraud']}) | "
                f"test {s['test_rows']:,} ({s['test_fraud']}) | {s['features']} features", fh)
            log(f"  split: {split.split_rule}", fh)

            for key in args.models:
                name, family, origin = mdl.MODEL_INFO[key]
                try:
                    # 1) fit on training rows only
                    t1 = time.time()
                    m = mdl.build(key, split.num_cols, split.cat_cols, split.y_train).fit(split.X_train, split.y_train)
                    fit_s = time.time() - t1
                    # 2) choose the alert threshold on validation rows
                    s_val = m.score(split.X_val)
                    thr = best_f1_threshold(split.y_val, s_val)
                    val = metrics(split.y_val, s_val, thr)
                    s_test = m.score(split.X_test)  # test set opened once, after the threshold is fixed
                    test = metrics(split.y_test, s_test, thr)
                    rec = {"dataset": split.name, "dataset_key": ds, "kind": split.kind,
                           "model": name, "model_key": key, "family": family, "origin": origin,
                           "threshold": thr, "fit_seconds": round(fit_s, 1),
                           "val": val, "test": test, "extra": m.extra(),
                           "finished_utc": datetime.now(timezone.utc).isoformat()}
                    # 3) log the result and save the model with its threshold
                    rows.write(json.dumps(rec) + "\n"); rows.flush()
                    save_model({"model": m, "threshold": thr, "dataset": split.name, "model_name": name,
                                "num_cols": split.num_cols, "cat_cols": split.cat_cols,
                                "saved_utc": rec["finished_utc"]}, ds, key)
                    log(f"  {name:<24} fit {fit_s:6.0f}s | TEST acc {test['accuracy']:.4f} prec {test['precision']:.4f} "
                        f"rec {test['recall']:.4f} F1 {test['f1']:.4f} PR-AUC {test['pr_auc']:.4f} "
                        f"| val PR-AUC {val['pr_auc']:.4f} {m.extra() or ''}", fh)
                    del m, s_val, s_test
                except Exception as e:  # keep going; record the failure
                    log(f"  {name:<24} FAILED: {type(e).__name__}: {e}", fh)
                gc.collect()
            del split
            gc.collect()
        log("=== run finished", fh)


if __name__ == "__main__":
    main()
