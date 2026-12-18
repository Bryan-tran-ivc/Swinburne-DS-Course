"""Where each part of the project lives on disk."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATASET_DIR = ROOT / "dataset"              # raw downloads, one folder per dataset
PREPROCESSED_DIR = ROOT / "preprocessed_df"  # cleaned train/validation/test tables (parquet)
CHECKPOINT_DIR = ROOT / "checkpoint"        # trained models (joblib)
RESULTS_DIR = ROOT / "evaluation" / "results"  # metrics, logs and reports
