"""Build the FraudLens data pack in ``backend/data/`` from the Assignment 2 files.

The data pack is everything the web app needs at run time except the trained models: the catalogue of datasets
and models (with thresholds and Assignment 2's metrics), the input schemas, 60 sample payments and a replay of
3,000 test-period payments per dataset, the score of every model on every validation row, and the KMeans group
profiles.

The build is deterministic: every random choice uses seed 42, so the same source gives the same files (only the
build time in ``pack_manifest.json`` and the zip timestamps inside the ``.npz`` files differ between runs).

Usage (from ``backend/``):
    python scripts/build_data_pack.py [--source ../../Assignment2/FraudLens-ML] [--output data]

Scoring every model on every validation row takes several minutes (the Random Forests are the slow part).
"""

from __future__ import annotations

import argparse
import gc
import hashlib
import json
import math
import re
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))                  # lets this script import the `app` package
sys.path.insert(0, str(BACKEND / "ml"))           # and Assignment 2's packages (utils, training_model, ...)

from app.services import data_pack, feature_builder, model_registry  # noqa: E402
from training_model.models import MODEL_INFO  # noqa: E402
from utils.tables import read_csv_typed  # noqa: E402

SEED = 42
SAMPLE_FRAUD, SAMPLE_LEGIT = 20, 40
REPLAY_ROWS, REPLAY_MAX_FRAUD = 3000, 150
LABEL = "_label"

# ----------------------------------------------------------------------------- dataset facts
# name: how Assignment 2's result files call the dataset. tables: folders of preprocessed_df/.
DATASETS: dict[str, dict] = {
    "ulb": {"name": "ULB card payments", "a2": "ULB", "kind": "real", "input_mode": "form", "entity": None,
            "currency": None, "tables": {"benchmark": "ulb", "optimized": None}, "final": "xgboost"},
    "ieee_cis": {"name": "IEEE-CIS e-commerce", "a2": "IEEE-CIS", "kind": "real", "input_mode": "sample",
                 "entity": None, "currency": None,
                 "tables": {"benchmark": "ieee_cis", "optimized": "ieee_cis_optimized"}, "final": "boosted_blend"},
    "xente": {"name": "Xente mobile money", "a2": "Xente", "kind": "real", "input_mode": "form",
              "entity": {"label": "account", "field_prefix": "acct"}, "currency": "UGX",
              "tables": {"benchmark": "xente", "optimized": "xente_optimized"}, "final": "tuned_random_forest"},
    "sparkov": {"name": "Sparkov card payments", "a2": "Sparkov", "kind": "synthetic", "input_mode": "form",
                "entity": {"label": "card", "field_prefix": "card"}, "currency": "USD",
                "tables": {"benchmark": "sparkov", "optimized": None}, "final": "xgboost"},
    "banksim": {"name": "BankSim payments", "a2": "BankSim", "kind": "synthetic", "input_mode": "form",
                "entity": {"label": "customer", "field_prefix": "cust"}, "currency": "EUR",
                "tables": {"benchmark": "banksim", "optimized": None}, "final": "xgboost"},
    "baf": {"name": "Bank Account Fraud applications", "a2": "Bank Account Fraud", "kind": "synthetic",
            "input_mode": "form", "entity": None, "currency": None,
            "tables": {"benchmark": "baf", "optimized": None}, "final": "xgboost"},
}

# Names the web app shows for the models of Assignment 2 (the six benchmark models exist for every dataset).
BENCHMARK_MODELS = [
    ("logistic_regression", "Logistic Regression", "classification", "probability",
     "Baseline linear model on scaled numbers and one-hot categories."),
    ("random_forest", "Random Forest", "classification", "probability",
     "200 decision trees voting on the fraud probability."),
    ("xgboost", "XGBoost", "classification", "probability", "Gradient-boosted trees (400 rounds)."),
    ("lightgbm", "LightGBM", "classification", "probability", "Gradient-boosted trees, leaf-wise growth."),
    ("kmeans", "KMeans (distance score)", "clustering", "distance",
     "Unsupervised: distance to the nearest behaviour group, relative to that group's typical distance."),
    ("isolation_forest", "Isolation Forest", "anomaly", "anomaly",
     "Unsupervised: how easily a payment is isolated from the rest."),
]


# ----------------------------------------------------------------------------- input schemas
def _field(name: str, label: str, kind: str, group: str, required: bool, source: tuple, unit: str | None = None,
           help: str = "") -> dict:
    """One input field definition. ``source`` = (table, column, transform) says where its range comes from."""
    return {"name": name, "label": label, "type": kind, "group": group, "required": required, "unit": unit,
            "help": help, "source": source}


def _history_fields(prefix: str, window: str, entity: str, unit: str) -> list[dict]:
    """The four history fields of a dataset (see feature_builder.HISTORY)."""
    return [
        _field(f"{prefix}_prev_mean_amt", f"Earlier average amount of this {entity}", "number", "history", False,
               ("benchmark", f"{prefix}_prev_mean_amt", "id"), unit,
               "Leave empty if there are no earlier payments or the server already knows them."),
        _field(f"{prefix}_secs_since_prev", f"Seconds since this {entity}'s previous payment", "number", "history",
               False, ("benchmark", f"{prefix}_secs_since_prev", "id"), "s", "Leave empty if there is no earlier payment."),
        _field(f"{prefix}_count_{window}", f"Payments by this {entity} in the last {'day' if window == '1D' else '7 days'}",
               "integer", "history", False, ("benchmark", f"{prefix}_count_{window}", "id"), None,
               "Number of earlier payments inside the window."),
        _field(f"{prefix}_amt_sum_{window}", f"Amount moved by this {entity} in the last {'day' if window == '1D' else '7 days'}",
               "number", "history", False, ("benchmark", f"{prefix}_amt_sum_{window}", "id"), unit,
               "Total of the earlier payments inside the window."),
    ]


# Labels and help for the 29 Bank Account Fraud application fields: (label, help).
BAF_TEXT = {
    "income": ("Income band", "Annual income of the applicant, as a band from 0.1 to 0.9."),
    "name_email_similarity": ("Name and email similarity", "How alike the email and the applicant's name are (0 to 1)."),
    "prev_address_months_count": ("Months at previous address", "-1 means there is no previous address."),
    "current_address_months_count": ("Months at current address", "-1 means unknown."),
    "customer_age": ("Applicant age band", "Age in decades (10, 20, ... 90)."),
    "days_since_request": ("Days since the request", "Days between the request and the application."),
    "intended_balcon_amount": ("Intended balance transfer", "Initial transfer amount the applicant intends."),
    "payment_type": ("Payment plan", "Credit payment plan, anonymised code."),
    "zip_count_4w": ("Applications from this zip, 4 weeks", "Number of applications with the same zip code."),
    "velocity_6h": ("Application velocity, 6 hours", "Applications per hour over the last 6 hours."),
    "velocity_24h": ("Application velocity, 24 hours", "Applications per hour over the last 24 hours."),
    "velocity_4w": ("Application velocity, 4 weeks", "Applications per hour over the last 4 weeks."),
    "bank_branch_count_8w": ("Applications at the branch, 8 weeks", "Applications at the chosen branch."),
    "date_of_birth_distinct_emails_4w": ("Emails with this birth date, 4 weeks", "Distinct emails sharing the birth date."),
    "employment_status": ("Employment status", "Anonymised code."),
    "credit_risk_score": ("Internal credit risk score", "Bank's internal risk score for the applicant."),
    "email_is_free": ("Free email provider", "Whether the email address is at a free provider."),
    "housing_status": ("Housing status", "Anonymised code."),
    "phone_home_valid": ("Home phone valid", "Whether the home phone number is valid."),
    "phone_mobile_valid": ("Mobile phone valid", "Whether the mobile phone number is valid."),
    "bank_months_count": ("Months with a previous bank account", "-1 means no previous account."),
    "has_other_cards": ("Has other cards", "Whether the applicant holds other cards from the bank."),
    "proposed_credit_limit": ("Proposed credit limit", "Credit limit requested in the application."),
    "foreign_request": ("Request from abroad", "Whether the request came from a different country."),
    "source": ("Application channel", "INTERNET or TELEAPP."),
    "session_length_in_minutes": ("Session length (minutes)", "-1 means unknown."),
    "device_os": ("Device operating system", "Operating system of the device used."),
    "keep_alive_session": ("Kept the session alive", "Whether the user chose to stay logged in."),
    "device_distinct_emails_8w": ("Emails from this device, 8 weeks", "Distinct emails seen on the device."),
}
BAF_MAIN = ["income", "customer_age", "employment_status", "housing_status", "payment_type",
            "proposed_credit_limit", "credit_risk_score", "source", "device_os", "name_email_similarity"]


def field_specs(key: str, benchmark_meta: dict) -> list[dict]:
    """The input fields of a dataset, in the order the form shows them."""
    cat = lambda name, label, help="": _field(name, label, "category", "main", True, ("benchmark", name, "id"), None, help)  # noqa: E731
    if key == "xente":
        return [
            _field("amount", "Amount", "number", "main", True, ("optimized", "Amount", "id"), "UGX",
                   "Size of the payment. A negative amount is money into the account."),
            _field("hour", "Hour of day", "integer", "main", True, ("benchmark", "hour", "id"), None, "Hour of the payment, 0-23."),
            _field("weekday", "Weekday", "integer", "main", True, ("benchmark", "weekday", "id"), None, "0 = Monday ... 6 = Sunday."),
            {**cat("ProviderId", "Payment provider"), "source": ("optimized", "ProviderId", "id")},
            {**cat("ProductId", "Product"), "source": ("optimized", "ProductId", "id")},
            {**cat("ProductCategory", "Product category"), "source": ("optimized", "ProductCategory", "id")},
            {**cat("ChannelId", "Channel"), "source": ("optimized", "ChannelId", "id")},
            {**cat("PricingStrategy", "Pricing strategy"), "source": ("benchmark", "PricingStrategy", "id")},
            _field("value", "Value", "number", "advanced", False, ("optimized", "Value", "id"), "UGX",
                   "Value of the payment; leave empty to use the absolute amount."),
        ] + _history_fields("acct", "1D", "account", "UGX")
    if key == "sparkov":
        return [
            _field("amount", "Amount", "number", "main", True, ("benchmark", "log_amt", "expm1_2dp"), "USD", "Size of the payment."),
            _field("hour", "Hour of day", "integer", "main", True, ("benchmark", "hour", "id"), None, "Hour of the payment, 0-23."),
            _field("weekday", "Weekday", "integer", "main", True, ("benchmark", "weekday", "id"), None, "0 = Monday ... 6 = Sunday."),
            cat("category", "Merchant category"), cat("gender", "Cardholder gender"), cat("state", "Cardholder state"),
            _field("age", "Cardholder age", "number", "main", True, ("benchmark", "age", "id"), "years", "Age at the time of the payment."),
            _field("city_pop", "Population of the home city", "integer", "main", True, ("benchmark", "log_city_pop", "expm1_int"), None,
                   "Number of people living in the cardholder's city."),
            _field("dist_km", "Distance to the merchant", "number", "main", True, ("benchmark", "dist_km", "id"), "km",
                   "Straight-line distance between the cardholder's home and the merchant."),
        ] + _history_fields("card", "1D", "card", "USD")
    if key == "banksim":
        return [
            _field("amount", "Amount", "number", "main", True, ("benchmark", "log_amount", "expm1_2dp"), "EUR", "Size of the payment."),
            _field("weekday", "Weekday", "integer", "main", True, ("benchmark", "weekday", "id"), None, "0 = Monday ... 6 = Sunday."),
            cat("age", "Customer age band", "Age band code ('U' means unknown)."), cat("gender", "Customer gender"),
            cat("merchant", "Merchant"), cat("category", "Merchant category"),
        ] + _history_fields("cust", "7D", "customer", "EUR")
    if key == "ulb":
        return [
            _field("amount", "Amount", "number", "main", True, ("benchmark", "log_amount", "expm1_2dp"), None, "Size of the payment."),
            _field("hour", "Hour of day", "number", "main", True, ("benchmark", "hour", "id"), None,
                   "Decimal hour of the day, for example 14.5 is 14:30."),
        ] + [_field(f"V{i}", f"V{i}", "number", "advanced", False, ("benchmark", f"V{i}", "id"), None,
                    "Anonymised component released by the bank (PCA).") for i in range(1, 29)]
    if key == "baf":
        fields = []
        for column, dtype in benchmark_meta["dtypes"].items():
            if column == LABEL:
                continue
            label, help_text = BAF_TEXT[column]
            if column in benchmark_meta["cat_cols"]:
                kind = "category"
            elif dtype.startswith("int"):
                kind = "integer"
            else:
                kind = "number"
            group = "main" if column in BAF_MAIN else "advanced"
            fields.append(_field(column, label, kind, group, group == "main", ("benchmark", column, "id"), None, help_text))
        return fields
    return []  # ieee_cis: scored from samples only


# ----------------------------------------------------------------------------- helpers
def clean(value):
    """Plain Python value for JSON: NumPy scalars unwrapped, NaN/inf turned into None."""
    if isinstance(value, np.generic):
        value = value.item()
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if isinstance(value, dict):
        return {k: clean(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [clean(v) for v in value]
    return value


def write_json(path: Path, obj) -> None:
    """Write JSON that browsers and Python both read (no NaN); parent folders are created."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(clean(obj), indent=1, allow_nan=False, ensure_ascii=False) + "\n", encoding="utf-8")


def natural_key(text: str):
    """Sort 'ProductId_2' before 'ProductId_10'."""
    return [int(p) if p.isdigit() else p for p in re.split(r"(\d+)", str(text))]


def log(message: str) -> None:
    """Progress line, flushed so it shows up while the build runs in the background."""
    print(f"[{time.strftime('%H:%M:%S')}] {message}", flush=True)


def read_table(source: Path, folder: str, split: str) -> pd.DataFrame:
    """Read one split of a preprocessed table with Assignment 2's typed reader."""
    meta = json.loads((source / "preprocessed_df" / folder / "meta.json").read_text())
    return read_csv_typed(source / "preprocessed_df" / folder / f"{split}.csv", meta["dtypes"])


def typical_row(frame: pd.DataFrame) -> dict:
    """One real value per column: the middle number, or the most common category (as Assignment 2's chatbot export)."""
    row = {}
    for column in frame.columns:
        if column == LABEL:
            continue
        values = frame[column]
        if values.notna().sum() == 0:
            row[column] = None
        elif pd.api.types.is_numeric_dtype(values):
            row[column] = values.quantile(0.5, interpolation="nearest")
        else:
            row[column] = values.mode(dropna=True).iloc[0]
    return clean(row)


def transformed(values: pd.Series, transform: str) -> pd.Series:
    """Apply a field's source transform to a column (undo Assignment 2's log columns)."""
    if transform == "expm1_2dp":
        return np.expm1(values.astype("float64")).round(2)
    if transform == "expm1_int":
        return np.expm1(values.astype("float64")).round(0)
    return values


# ----------------------------------------------------------------------------- schema
def build_schema(key: str, source: Path, out: Path) -> None:
    """Write ``schema/<key>.json``: fields with training ranges and options, the typical rows and table dtypes."""
    info = DATASETS[key]
    tables = {}
    train = {}
    # IEEE-CIS' training table is 480 MB of CSV; its validation split is used for the typical row instead.
    split_for_typical = "val" if key == "ieee_cis" else "train"
    for name, folder in info["tables"].items():
        if folder is None:
            continue
        meta = json.loads((source / "preprocessed_df" / folder / "meta.json").read_text())
        frame = read_table(source, folder, split_for_typical)
        train[name] = frame
        tables[name] = {"source_table": folder,
                        "columns": [c for c in meta["dtypes"] if c != LABEL],
                        "dtypes": meta["dtypes"]}
    bench_meta = json.loads((source / "preprocessed_df" / info["tables"]["benchmark"] / "meta.json").read_text())

    fields = []
    for spec in field_specs(key, bench_meta):
        table, column, transform = spec.pop("source")
        values = transformed(train[table][column], transform)
        field = {**spec, "min": None, "max": None, "options": None, "train_options": None, "default": None}
        if spec["type"] == "category":
            field["train_options"] = sorted({str(v) for v in values.dropna().unique()}, key=natural_key)
            # allowed options also include categories that only appear in the validation or test periods
            seen = set(field["train_options"])
            folder = info["tables"][table]
            for split in ("val", "test"):
                extra = pd.read_csv(source / "preprocessed_df" / folder / f"{split}.csv", usecols=[column],
                                    dtype=str, keep_default_na=False, na_values=[""])[column].dropna().unique()
                seen |= {str(v) for v in extra}
            field["options"] = sorted(seen, key=natural_key)
        elif spec["type"] == "boolean":
            pass
        else:
            low, high = float(values.min()), float(values.max())
            field["min"], field["max"] = (int(low), int(high)) if spec["type"] == "integer" else (round(low, 6), round(high, 6))
        fields.append(field)

    schema = {"dataset": key, "fields": fields, "tables": tables,
              "typical": {name: typical_row(frame) for name, frame in train.items()}}
    # BAF's 0/1 fields are yes/no questions for the analyst.
    for field in schema["fields"]:
        if field["type"] == "integer" and field["min"] == 0 and field["max"] == 1:
            field["type"], field["min"], field["max"] = "boolean", None, None
    write_json(out / "schema" / f"{key}.json", schema)
    del train
    gc.collect()


def fill_defaults(key: str, out: Path) -> None:
    """Set each field's ``default`` to the value of the dataset's typical row (history and value stay empty)."""
    data_pack.clear_cache()
    schema_path = out / "schema" / f"{key}.json"
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    if schema["fields"]:
        typical = feature_builder.inputs_from_tables(key, schema["typical"])
        for field in schema["fields"]:
            # History defaults stay empty on purpose: a pre-filled history would always count as "provided"
            # and block the server's own history. Xente's value is empty so that it follows the amount.
            keep_empty = field["group"] == "history" or (key == "xente" and field["name"] == "value")
            field["default"] = None if keep_empty else typical[field["name"]]
    write_json(schema_path, schema)
    data_pack.clear_cache()


# ----------------------------------------------------------------------------- catalogue
def csv_frame(path: Path) -> pd.DataFrame:
    """Read one of Assignment 2's results CSV files as plain text-and-number columns."""
    return pd.read_csv(path)


def row_dict(frame: pd.DataFrame, columns: list[str]) -> dict:
    """The listed columns of the single row of ``frame``; columns the file lacks become None."""
    if len(frame) != 1:
        raise ValueError(f"expected exactly one metrics row, found {len(frame)}")
    record = frame.iloc[0]
    return {c: clean(record[c]) if c in frame.columns else None for c in columns}


CLASS_METRICS = ["accuracy", "precision", "recall", "f1", "pr_auc", "roc_auc", "tp", "fp", "fn", "tn", "alerts"]


def model_entries(key: str, results: Path, final_models: dict) -> list[dict]:
    """The catalogue entries of one dataset's models, with Assignment 2's logged metrics (no thresholds yet)."""
    info = DATASETS[key]
    a2 = info["a2"]
    test = csv_frame(results / "metrics_test.csv")
    valid = csv_frame(results / "metrics_validation.csv")
    optimized = csv_frame(results / "metrics_optimized.csv")
    gap = csv_frame(results / "amount_gap_experiment.csv")
    regression = csv_frame(results / "regression_metrics.csv")
    entries = []

    for model_key, name, family, kind, description in BENCHMARK_MODELS:
        a2_name = MODEL_INFO[model_key][0]
        pick = lambda frame: frame[(frame["dataset"] == a2) & (frame["model"] == a2_name)]  # noqa: E731
        entries.append({
            "key": model_key, "name": name, "family": family, "score_kind": kind, "table": "benchmark",
            "source": "benchmark", "checkpoint": f"{key}/{model_key}.joblib", "member": None,
            "description": description,
            "metrics": {"validation": row_dict(pick(valid), CLASS_METRICS), "test": row_dict(pick(test), CLASS_METRICS)}})

    if key == "ieee_cis":
        # The saved blend and its members are the "history only" runs (the version that uses only what is known
        # when a payment is scored); final_models.csv confirms the blend's numbers.
        for model_key, name, member, description in [
            ("boosted_blend", "Boosted-tree blend", "Blend (equal weights)",
             "Average of XGBoost, LightGBM and CatBoost on client features built from earlier payments."),
            ("blend_xgboost", "XGBoost (client features)", "XGBoost", "Blend member: XGBoost."),
            ("blend_lightgbm", "LightGBM (client features)", "LightGBM", "Blend member: LightGBM."),
            ("blend_catboost", "CatBoost (client features)", "CatBoost", "Blend member: CatBoost.")]:
            row = optimized[(optimized["dataset"] == a2) & (optimized["version"] == "history only")
                            & (optimized["model"] == member)]
            logged = row_dict(row, CLASS_METRICS + ["val_pr_auc", "threshold"])
            entries.append({
                "key": model_key, "name": name, "family": "classification", "score_kind": "probability",
                "table": "optimized", "source": "optimized_ieee_cis", "checkpoint": "optimized_ieee_cis/boosted_blend.joblib",
                "member": member, "description": description, "logged_threshold": logged["threshold"],
                "metrics": {"validation": {**{c: None for c in CLASS_METRICS}, "pr_auc": logged["val_pr_auc"]},
                            "test": {c: logged[c] for c in CLASS_METRICS}}})
    if key == "xente":
        row = optimized[(optimized["dataset"] == a2) & (optimized["model"] == "Random Forest (grid search)")]
        logged = row_dict(row, CLASS_METRICS + ["val_pr_auc", "threshold"])
        entries.append({
            "key": "tuned_random_forest", "name": "Tuned Random Forest", "family": "classification",
            "score_kind": "probability", "table": "optimized", "source": "optimized_xente",
            "checkpoint": "optimized_xente/tuned_random_forest.joblib", "member": "Random Forest (grid search)",
            "description": "Grid-searched Random Forest on one-hot categories, Amount and Value.",
            "logged_threshold": logged["threshold"],
            "metrics": {"validation": {**{c: None for c in CLASS_METRICS}, "pr_auc": logged["val_pr_auc"]},
                        "test": {c: logged[c] for c in CLASS_METRICS}}})

    if key in ("xente", "sparkov", "banksim"):
        row = gap[(gap["dataset"] == a2) & (gap["variant"] == "XGBoost + amount gap")]
        logged = row_dict(row, CLASS_METRICS + ["val_pr_auc", "val_f1", "threshold", "kept"])
        entries.append({
            "key": "xgboost_with_amount_gap", "name": "XGBoost + amount gap", "family": "classification",
            "score_kind": "probability", "table": "benchmark", "source": "amount_gap",
            "checkpoint": f"{key}/xgboost_with_amount_gap.joblib", "member": None, "regressor": "expected_amount",
            "description": "XGBoost with one more input: how far the amount is from the expected amount.",
            "logged_threshold": logged["threshold"], "kept_in_assignment_2": logged["kept"],
            "metrics": {"validation": {**{c: None for c in CLASS_METRICS}, "pr_auc": logged["val_pr_auc"],
                                       "f1": logged["val_f1"]},
                        "test": {c: logged[c] for c in CLASS_METRICS}}})
        rows = regression[(regression["dataset"] == a2) & (regression["model"] == "Random Forest regressor")]
        columns = ["rows", "with_history", "mae_log", "rmse_log", "r2_log", "mae_amount", "median_ae_amount", "currency"]
        entries.append({
            "key": "expected_amount", "name": "Expected-amount regressor", "family": "regression",
            "score_kind": "money", "table": "benchmark", "source": "regressor",
            "checkpoint": f"{key}/rf_regressor_expected_amount.joblib", "member": None,
            "description": "Random Forest that predicts the amount of a normal next payment from the history.",
            "threshold": None, "high_threshold": None,
            "metrics": {"validation": row_dict(rows[rows["split"] == "val"], columns),
                        "test": row_dict(rows[rows["split"] == "test"], columns)}})
    for entry in entries:
        entry["is_final"] = entry["key"] == info["final"]
    return entries


def dataset_facts(key: str, results: Path) -> dict:
    """Row counts and fraud rates of the splits, copied from Assignment 2's dataset summary."""
    summary = csv_frame(results / "dataset_summary.csv")
    row = summary[summary["dataset"] == DATASETS[key]["a2"]].iloc[0]
    return clean({"train_rows": int(row.train_rows), "train_fraud_rate": row.train_fraud_rate,
                  "validation_rows": int(row.val_rows), "validation_frauds": int(row.val_fraud),
                  "validation_fraud_rate": row.val_fraud_rate,
                  "test_rows": int(row.test_rows), "test_frauds": int(row.test_fraud), "test_fraud_rate": row.test_fraud_rate,
                  "split_rule": row.split_rule})


# ----------------------------------------------------------------------------- samples, replay, scores
def pick_rows(labels: np.ndarray, fraud: int, legit: int, rng: np.random.Generator) -> np.ndarray:
    """Positions of ``fraud`` fraud rows and ``legit`` legitimate rows (fewer if the split has fewer), sorted."""
    chosen = []
    for value, wanted in ((1, fraud), (0, legit)):
        positions = np.flatnonzero(labels == value)
        chosen.append(rng.choice(positions, size=min(wanted, len(positions)), replace=False))
    return np.sort(np.concatenate(chosen))


def write_payments(frames: dict[str, pd.DataFrame], positions: np.ndarray, id_column: str, ids: np.ndarray,
                   folder: Path, key: str) -> None:
    """Write the chosen rows of every table to ``<folder>/<key>.csv`` (+ ``__optimized.csv``)."""
    folder.mkdir(parents=True, exist_ok=True)
    for name, frame in frames.items():
        chosen = frame.iloc[positions].reset_index(drop=True)
        # one concat instead of many inserts: IEEE-CIS has hundreds of columns
        chosen = pd.concat([pd.DataFrame({id_column: ids}), chosen.drop(columns=[LABEL]), chosen[[LABEL]]], axis=1)
        suffix = "" if name == "benchmark" else f"__{name}"
        chosen.to_csv(folder / f"{key}{suffix}.csv", index=False)


def load_split(source: Path, key: str, split: str) -> dict[str, pd.DataFrame]:
    """Read one split of every table of a dataset, checking that the tables are row-aligned."""
    frames = {name: read_table(source, folder, split)
              for name, folder in DATASETS[key]["tables"].items() if folder is not None}
    if len(frames) == 2:
        a, b = frames["benchmark"][LABEL].to_numpy(), frames["optimized"][LABEL].to_numpy()
        if not np.array_equal(a, b):
            raise ValueError(f"{key}/{split}: benchmark and optimized tables are not row-aligned")
    return frames


def high_threshold(entry: dict, threshold: float, max_score: float) -> float:
    """Score from which the risk is high: halfway between the threshold and the top of the score range."""
    top = 1.0 if entry["score_kind"] == "probability" else max_score
    return float(max(threshold, threshold + (top - threshold) / 2))


def build_dataset(key: str, source: Path, out: Path, entries: list[dict]) -> dict:
    """Samples, replay and validation scores of one dataset; fills thresholds into ``entries``."""
    rng = np.random.default_rng(SEED)
    info = DATASETS[key]

    log(f"{key}: reading the validation split")
    val = load_split(source, key, "val")
    labels = val["benchmark"][LABEL].to_numpy()
    positions = pick_rows(labels, SAMPLE_FRAUD, SAMPLE_LEGIT, rng)
    write_payments(val, positions, "_sample_id", np.arange(1, len(positions) + 1), out / "samples", key)

    log(f"{key}: scoring {len(labels):,} validation rows with every model")
    tables = {name: frame.drop(columns=[LABEL]) for name, frame in val.items()}
    arrays = {"label": labels.astype("int8")}
    for entry in entries:
        started = time.time()
        if entry["family"] == "regression":
            model_registry.expected_amount(key, tables)  # make sure the regressor loads and runs
            continue
        scores = model_registry.score(key, entry["key"], tables)
        entry["threshold"] = model_registry.threshold(key, entry["key"])
        if "logged_threshold" in entry and abs(entry.pop("logged_threshold") - entry["threshold"]) > 5e-5:
            raise ValueError(f"{key}/{entry['key']}: checkpoint threshold differs from Assignment 2's log")
        arrays[entry["key"]] = scores.astype("float32")
        entry["max_validation_score"] = float(arrays[entry["key"]].max())
        entry["high_threshold"] = high_threshold(entry, entry["threshold"], entry["max_validation_score"])
        # cross-check against Assignment 2's validation log: same number of alerts at the same threshold
        logged_alerts = entry["metrics"]["validation"].get("alerts")
        if logged_alerts is not None and int((scores >= entry["threshold"]).sum()) != int(logged_alerts):
            raise ValueError(f"{key}/{entry['key']}: {int((scores >= entry['threshold']).sum())} alerts on validation, "
                             f"Assignment 2 logged {int(logged_alerts)}")
        log(f"{key}: {entry['key']:<24} threshold {entry['threshold']:.4f}  ({time.time() - started:.0f}s)")
    (out / "validation_scores").mkdir(parents=True, exist_ok=True)
    np.savez_compressed(out / "validation_scores" / f"{key}.npz", **arrays)
    del val, tables
    model_registry.unload_all()  # the Random Forests are large; free them before the next dataset
    gc.collect()

    log(f"{key}: choosing replay payments from the test split")
    test = load_split(source, key, "test")
    test_labels = test["benchmark"][LABEL].to_numpy()
    n_fraud = min(REPLAY_MAX_FRAUD, int((test_labels == 1).sum()))
    rows = pick_rows(test_labels, n_fraud, REPLAY_ROWS - n_fraud, rng)
    write_payments(test, rows, "_row", rows, out / "replay", key)
    replay = {"rows": int(len(rows)), "fraud_rows": int(test_labels[rows].sum()),
              "legit_rows": int(len(rows) - test_labels[rows].sum())}
    del test
    gc.collect()
    return replay


def cluster_profiles(source: Path) -> dict:
    """KMeans group profiles from Assignment 2 (groups are numbered 1..k exactly as the model's centres)."""
    frame = csv_frame(source / "evaluation" / "results" / "cluster_profiles.csv")
    names = {info["a2"]: key for key, info in DATASETS.items()}
    result: dict[str, list] = {key: [] for key in DATASETS}
    for row in frame.itertuples():
        result[names[row.dataset]].append(clean({
            "group": int(row.group.split()[-1]), "rows": int(row.rows), "share": row.share, "frauds": int(row.frauds),
            "fraud_rate": row.fraud_rate, "lift": row.lift, "stands_out_by": row.stands_out_by,
            "median_amount": row.median_amount}))
    return result


def source_commit(source: Path) -> str | None:
    """Short git hash of the last commit that touched the source folder (None if git is not available)."""
    try:
        done = subprocess.run(["git", "-C", str(source), "log", "-1", "--format=%h", "--", "."],
                              capture_output=True, text=True, check=True)
        return done.stdout.strip() or None
    except (OSError, subprocess.CalledProcessError):
        return None


def write_manifest(out: Path, source: Path, started: float) -> None:
    """Record when and from what the pack was built, with a SHA-256 and the size of every file."""
    files = {}
    for path in sorted(out.rglob("*")):
        if path.is_file() and path.name != "pack_manifest.json":
            files[path.relative_to(out).as_posix()] = {
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest(), "bytes": path.stat().st_size}
    write_json(out / "pack_manifest.json", {
        "built_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "build_seconds": round(time.time() - started), "seed": SEED, "source": "Assignment2/FraudLens-ML",
        "source_commit": source_commit(source), "files": files})


# ----------------------------------------------------------------------------- main
def main() -> None:
    """Build the whole pack."""
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--source", type=Path, default=BACKEND / ".." / ".." / "Assignment2" / "FraudLens-ML",
                        help="the Assignment 2 folder (default: ../../Assignment2/FraudLens-ML next to backend/)")
    parser.add_argument("--output", type=Path, default=data_pack.DATA_DIR, help="where to write the pack")
    args = parser.parse_args()
    source, out = args.source.resolve(), args.output.resolve()
    if not (source / "preprocessed_df").exists():
        raise SystemExit(f"{source} does not look like FraudLens-ML (no preprocessed_df/)")
    if out != data_pack.DATA_DIR.resolve():
        raise SystemExit("the service layer reads backend/data only; build there (the default)")
    started = time.time()

    # The served models must be the ones in the source folder.
    results = source / "evaluation" / "results"
    final_models = json.loads((source / "checkpoint" / "final_models.json").read_text())
    if (source / "checkpoint" / "final_models.json").read_bytes() != (BACKEND / "ml" / "checkpoint" / "final_models.json").read_bytes():
        raise SystemExit("backend/ml/checkpoint/final_models.json differs from the source: refresh backend/ml first")

    # Phase 1: a catalogue without thresholds, enough for the schema and model code to look things up.
    catalog = {"version": 1, "source": "Assignment2/FraudLens-ML", "datasets": {}}
    for key, info in DATASETS.items():
        catalog["datasets"][key] = {
            "key": key, "name": info["name"], "kind": info["kind"], "input_mode": info["input_mode"],
            "entity": info["entity"], "currency": info["currency"], "tables": info["tables"],
            "final_model": info["final"], "models": model_entries(key, results, final_models),
            "facts": dataset_facts(key, results)}
        final = [m for m in catalog["datasets"][key]["models"] if m["is_final"]]
        # the final model named in Assignment 2 must be the one this catalogue marks as final
        a2_final = final_models[key]
        expected = {"ulb": "xgboost", "ieee_cis": "boosted_blend", "xente": "tuned_random_forest"}.get(key, a2_final["member"])
        if len(final) != 1 or final[0]["key"] != expected:
            raise SystemExit(f"{key}: final model in the catalogue does not match final_models.json")
    write_json(out / "catalog.json", catalog)
    write_json(out / "cluster_profiles.json", cluster_profiles(source))
    data_pack.clear_cache()

    # Phase 2: schemas (training ranges, options, typical rows), then defaults from the typical rows.
    for key in DATASETS:
        log(f"{key}: building the input schema")
        build_schema(key, source, out)
    for key in DATASETS:
        fill_defaults(key, out)

    # Phase 3: samples, replay payments and validation scores, then the finished catalogue.
    for key in DATASETS:
        replay = build_dataset(key, source, out, catalog["datasets"][key]["models"])
        catalog["datasets"][key]["replay"] = {
            **replay, "true_test_fraud_rate": catalog["datasets"][key]["facts"]["test_fraud_rate"],
            "note": "Fraud is over-represented in the replay for the demonstration."}
        catalog["datasets"][key]["samples"] = {"count": SAMPLE_FRAUD + SAMPLE_LEGIT, "fraud": SAMPLE_FRAUD}
        write_json(out / "catalog.json", catalog)  # saved after each dataset so a long build leaves progress
    data_pack.clear_cache()
    write_manifest(out, source, started)
    log(f"done in {time.time() - started:.0f}s")


if __name__ == "__main__":
    main()
