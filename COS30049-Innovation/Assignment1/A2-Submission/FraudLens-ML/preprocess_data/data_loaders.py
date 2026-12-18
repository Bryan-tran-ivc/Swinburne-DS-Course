"""Dataset loaders for the FraudLens model comparison.

Each loader reads one raw dataset, removes columns that are not known when a
transaction is scored (labels, post-transaction balances, system flags, IDs and
personal details), builds history features from earlier transactions only, and
splits the rows by time into train, validation and test sets with no overlap.

Real datasets (main baseline): ULB, IEEE-CIS, Xente.
Synthetic datasets (benchmark only): PaySim, Sparkov, BankSim, Bank Account Fraud.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from utils.paths import DATASET_DIR as RAW


@dataclass
class Split:
    name: str
    kind: str  # "real" or "synthetic"
    source: str
    X_train: pd.DataFrame
    y_train: np.ndarray
    X_val: pd.DataFrame
    y_val: np.ndarray
    X_test: pd.DataFrame
    y_test: np.ndarray
    num_cols: list[str]
    cat_cols: list[str]
    split_rule: str
    dropped: dict[str, str] = field(default_factory=dict)

    def __post_init__(self):
        # Ratios can divide by zero; treat +/-inf as missing so every model can read the data.
        for attr in ("X_train", "X_val", "X_test"):
            X = getattr(self, attr).copy()
            X[self.num_cols] = X[self.num_cols].replace([np.inf, -np.inf], np.nan)
            setattr(self, attr, X)

    def summary(self) -> dict:
        def part(y):
            return len(y), int(y.sum()), float(y.mean())

        tr, va, te = part(self.y_train), part(self.y_val), part(self.y_test)
        return {
            "dataset": self.name,
            "kind": self.kind,
            "source": self.source,
            "features": len(self.num_cols) + len(self.cat_cols),
            "train_rows": tr[0], "train_fraud": tr[1], "train_fraud_rate": tr[2],
            "val_rows": va[0], "val_fraud": va[1], "val_fraud_rate": va[2],
            "test_rows": te[0], "test_fraud": te[1], "test_fraud_rate": te[2],
            "split_rule": self.split_rule,
        }


# ---------------------------------------------------------------- helpers
def _time_cutoffs(t: pd.Series, train_frac=0.6, val_frac=0.2):
    """Cut points on the time column so that train < val < test with no overlap."""
    c1 = t.quantile(train_frac)
    c2 = t.quantile(train_frac + val_frac)
    return c1, c2


def _split_by_time(df, time_col, label, feats, cats, name, kind, source, dropped,
                   train_frac=0.6, val_frac=0.2, rule=None):
    """Split rows by time: the first 60% of the time range trains, the next 20% validates and
    the last 20% tests. Every validation row is later than every training row, as in real use."""
    t = df[time_col]
    c1, c2 = _time_cutoffs(t, train_frac, val_frac)
    tr, va, te = df[t < c1], df[(t >= c1) & (t < c2)], df[t >= c2]
    nums = [c for c in feats if c not in cats]
    rule = rule or (f"time-ordered on '{time_col}': train < {c1}, "
                    f"{c1} <= val < {c2}, test >= {c2}")
    return Split(name, kind, source,
                 tr[feats], tr[label].to_numpy(), va[feats], va[label].to_numpy(),
                 te[feats], te[label].to_numpy(), nums, cats, rule, dropped)


def _history(df, key, amt_col, ts_col, prefix, window="1D"):
    """History features that use only earlier rows of the same key.

    df must already be sorted by ts_col (a datetime column). No label is used.
    Counts and sums cover a trailing time window, so they do not grow with the
    length of the dataset (a running total would drift between train and test).
    """
    g = df.groupby(key, sort=False)
    # Running count and sum of the key's EARLIER rows (the current row is subtracted out).
    prev_count = g.cumcount()
    prev_sum = g[amt_col].cumsum() - df[amt_col]
    prev_mean = (prev_sum / prev_count.replace(0, np.nan)).replace(0, np.nan)
    # Payments in the trailing window; closed="left" leaves the current payment out.
    gs = df[[key, ts_col, amt_col]].groupby(key, sort=True)
    roll = gs.rolling(window, on=ts_col, closed="left")[amt_col]
    r_cnt, r_sum = roll.count(), roll.sum()
    # The rolling result is ordered group by group; map it back to row positions.
    pos = np.concatenate([np.asarray(v) for v in gs.indices.values()])
    assert (df[ts_col].to_numpy()[pos] == r_cnt.index.get_level_values(ts_col).to_numpy()).all()
    cnt = np.zeros(len(df)); cnt[pos] = np.nan_to_num(r_cnt.to_numpy())
    sm = np.zeros(len(df)); sm[pos] = np.nan_to_num(r_sum.to_numpy())
    cnt, sm = pd.Series(cnt, index=df.index), pd.Series(sm, index=df.index)
    df[f"{prefix}_prev_mean_amt"] = prev_mean.astype("float32")
    df[f"{prefix}_amt_to_prev_mean"] = (df[amt_col] / prev_mean).astype("float32")
    df[f"{prefix}_secs_since_prev"] = g[ts_col].diff().dt.total_seconds().astype("float32")
    df[f"{prefix}_count_{window}"] = cnt.astype("float32")
    df[f"{prefix}_amt_sum_{window}"] = sm.astype("float32")
    return [f"{prefix}_prev_mean_amt", f"{prefix}_amt_to_prev_mean", f"{prefix}_secs_since_prev",
            f"{prefix}_count_{window}", f"{prefix}_amt_sum_{window}"]


def _drop_constant(feats, df):
    """Remove columns with a single value; they carry no information."""
    return [c for c in feats if df[c].nunique(dropna=False) > 1]


# ---------------------------------------------------------------- real data
def load_ulb() -> Split:
    """ULB credit cards (European cardholders, two days of September 2013).

    V1-V28 are PCA components released by the bank to hide the original inputs; only Time and
    Amount are raw. There is no card or customer ID, so no history features can be built.
    """
    df = pd.read_csv(RAW / "ulb" / "creditcard.csv").sort_values("Time", kind="stable")
    df["hour"] = ((df["Time"] % 86400) / 3600).astype("float32")
    df["log_amount"] = np.log1p(df["Amount"]).astype("float32")
    feats = [f"V{i}" for i in range(1, 29)] + ["log_amount", "hour"]
    dropped = {"Class": "label", "Time": "used for the split; replaced by hour of day",
               "Amount": "replaced by log_amount"}
    return _split_by_time(df, "Time", "Class", feats, [], "ULB", "real",
                          "Machine Learning Group - ULB (Kaggle mlg-ulb/creditcardfraud)", dropped)


def load_ieee() -> Split:
    """IEEE-CIS (Vesta e-commerce payments, six months): the transaction table joined with the
    identity table on TransactionID. Text columns are kept as categories ("missing" when empty)
    and 64-bit decimals are stored as 32-bit to halve the memory needed.
    """
    d = RAW / "ieee_cis"
    tx = pd.read_csv(d / "train_transaction.csv")
    idn = pd.read_csv(d / "train_identity.csv")
    df = tx.merge(idn, on="TransactionID", how="left").sort_values("TransactionDT", kind="stable")
    del tx, idn
    df["hour"] = ((df["TransactionDT"] / 3600) % 24).astype("float32")
    df["weekday"] = ((df["TransactionDT"] // 86400) % 7).astype("float32")
    df["log_amt"] = np.log1p(df["TransactionAmt"]).astype("float32")
    skip = {"TransactionID", "isFraud", "TransactionDT", "TransactionAmt"}
    feats = [c for c in df.columns if c not in skip]
    cats = [c for c in feats if not pd.api.types.is_numeric_dtype(df[c])]
    for c in cats:
        df[c] = df[c].astype("string").fillna("missing").astype(object)
    for c in feats:
        if c not in cats and df[c].dtype == "float64":
            df[c] = df[c].astype("float32")
    feats = _drop_constant(feats, df)
    dropped = {"isFraud": "label", "TransactionID": "row ID",
               "TransactionDT": "used for the split; replaced by hour and weekday",
               "TransactionAmt": "replaced by log_amt"}
    return _split_by_time(df, "TransactionDT", "isFraud", feats, [c for c in cats if c in feats],
                          "IEEE-CIS", "real",
                          "IEEE-CIS and Vesta (Kaggle competition ieee-fraud-detection, labelled train files)",
                          dropped)


def load_xente() -> Split:
    """Xente (mobile-money and e-commerce payments in Uganda, Nov 2018 - Feb 2019).

    History features are built per AccountId from earlier payments only. Value is the size of the
    payment; the sign of Amount says whether it is a debit or a credit.
    """
    df = pd.read_csv(RAW / "xente" / "training.csv")
    df["ts"] = pd.to_datetime(df["TransactionStartTime"], utc=True)
    df = df.sort_values("ts", kind="stable").reset_index(drop=True)
    df["t_sec"] = (df["ts"] - df["ts"].min()).dt.total_seconds()
    df["hour"] = df["ts"].dt.hour.astype("float32")
    df["weekday"] = df["ts"].dt.weekday.astype("float32")
    df["log_value"] = np.log1p(df["Value"]).astype("float32")
    df["is_credit"] = (df["Amount"] < 0).astype("float32")
    df["PricingStrategy"] = df["PricingStrategy"].astype(str)
    hist = _history(df, "AccountId", "Value", "ts", "acct", window="1D")
    cats = ["ProviderId", "ProductId", "ProductCategory", "ChannelId", "PricingStrategy"]
    feats = ["log_value", "is_credit", "hour", "weekday"] + hist + cats
    dropped = {"FraudResult": "label",
               "TransactionId, BatchId, AccountId, SubscriptionId, CustomerId": "IDs (AccountId only used to build history features)",
               "CurrencyCode, CountryCode": "constant (UGX, 256)",
               "Amount, Value": "replaced by log_value and is_credit",
               "TransactionStartTime": "used for the split; replaced by hour and weekday"}
    return _split_by_time(df, "t_sec", "FraudResult", feats, cats, "Xente", "real",
                          "Xente Fraud Detection Challenge, Zindi 2019 (Kaggle mirror atwine/xente-challenge)",
                          dropped)


# ---------------------------------------------------------------- synthetic data
def load_paysim() -> Split:
    """PaySim (simulated mobile-money transfers over 30 days; one step = one hour).

    Fraud only happens in TRANSFER and CASH_OUT, so only those rows are kept. Balances after the
    transfer are dropped because they are only known once the money has moved (leakage).
    """
    df = pd.read_csv(RAW / "paysim" / "PS_20174392719_1491204439457_log.csv")
    df = df[df["type"].isin(["TRANSFER", "CASH_OUT"])].sort_values("step", kind="stable").reset_index(drop=True)
    df["hour"] = (df["step"] % 24).astype("float32")
    df["log_amount"] = np.log1p(df["amount"]).astype("float32")
    df["log_old_bal_orig"] = np.log1p(df["oldbalanceOrg"]).astype("float32")
    df["log_old_bal_dest"] = np.log1p(df["oldbalanceDest"]).astype("float32")
    df["amt_to_old_bal_orig"] = (df["amount"] / df["oldbalanceOrg"].replace(0, np.nan)).astype("float32")
    df["orig_bal_zero"] = (df["oldbalanceOrg"] == 0).astype("float32")
    df["dest_bal_zero"] = (df["oldbalanceDest"] == 0).astype("float32")
    df["ts"] = pd.Timestamp("2000-01-01") + pd.to_timedelta(df["step"], unit="h")  # step = 1 hour
    hist = _history(df, "nameDest", "amount", "ts", "dest", window="1D")
    cats = ["type"]
    feats = ["log_amount", "log_old_bal_orig", "log_old_bal_dest", "amt_to_old_bal_orig",
             "orig_bal_zero", "dest_bal_zero", "hour"] + hist + cats
    dropped = {"isFraud": "label",
               "newbalanceOrig, newbalanceDest": "known only after the transfer (leakage, plan 2.1.2)",
               "isFlaggedFraud": "output of the simulator's own rule, not an input",
               "nameOrig, nameDest": "IDs (nameDest only used to build history features)",
               "CASH_IN, DEBIT, PAYMENT rows": "no fraud occurs in these types"}
    return _split_by_time(df, "step", "isFraud", feats, cats, "PaySim", "synthetic",
                          "Lopez-Rojas et al. 2016 (Kaggle ealaxi/paysim1)", dropped)


def _haversine_km(lat1, lon1, lat2, lon2):
    lat1, lon1, lat2, lon2 = map(np.radians, (lat1, lon1, lat2, lon2))
    a = np.sin((lat2 - lat1) / 2) ** 2 + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2
    return 6371 * 2 * np.arcsin(np.sqrt(a))


def load_sparkov() -> Split:
    """Sparkov (simulated card payments, 2019-2020). The publisher's two files are already split
    by date, so fraudTest.csv is the test set and the end of fraudTrain.csv is the validation set.
    """
    d = RAW / "sparkov"
    tr = pd.read_csv(d / "fraudTrain.csv")
    te = pd.read_csv(d / "fraudTest.csv")
    tr["_part"], te["_part"] = "train", "test"
    df = pd.concat([tr, te], ignore_index=True)
    del tr, te
    df["ts"] = pd.to_datetime(df["trans_date_trans_time"])
    df = df.sort_values("ts", kind="stable").reset_index(drop=True)
    df["t_sec"] = (df["ts"] - df["ts"].min()).dt.total_seconds()
    df["hour"] = df["ts"].dt.hour.astype("float32")
    df["weekday"] = df["ts"].dt.weekday.astype("float32")
    df["age"] = ((df["ts"] - pd.to_datetime(df["dob"])).dt.days / 365.25).astype("float32")
    df["log_amt"] = np.log1p(df["amt"]).astype("float32")
    df["log_city_pop"] = np.log1p(df["city_pop"]).astype("float32")
    df["dist_km"] = _haversine_km(df["lat"], df["long"], df["merch_lat"], df["merch_long"]).astype("float32")
    hist = _history(df, "cc_num", "amt", "ts", "card", window="1D")
    cats = ["category", "gender", "state"]
    feats = ["log_amt", "hour", "weekday", "age", "log_city_pop", "dist_km"] + hist + cats

    # The publisher's own files are already split by date: fraudTest is the test set.
    # The last 20% (by time) of fraudTrain is the validation set.
    trn = df[df["_part"] == "train"]
    tst = df[df["_part"] == "test"]
    c = trn["t_sec"].quantile(0.8)
    a, v = trn[trn["t_sec"] < c], trn[trn["t_sec"] >= c]
    assert a["ts"].max() <= v["ts"].min() and v["ts"].max() <= tst["ts"].min()
    nums = [f for f in feats if f not in cats]
    rule = (f"publisher split by date: fraudTrain.csv -> train (first 80% by time, to {a['ts'].max()}) "
            f"and val (to {v['ts'].max()}); fraudTest.csv -> test (from {tst['ts'].min()})")
    dropped = {"is_fraud": "label",
               "first, last, street, city, zip, lat, long, dob, job, cc_num, trans_num": "personal details or IDs (replaced by age, distance, history features)",
               "merchant": "high-cardinality ID", "unix_time, trans_date_trans_time": "used for the split; replaced by hour and weekday"}
    return Split("Sparkov", "synthetic", "Harris (Sparkov generator), published by Shenoy 2020 (Kaggle kartik2112/fraud-detection)",
                 a[feats], a["is_fraud"].to_numpy(), v[feats], v["is_fraud"].to_numpy(),
                 tst[feats], tst["is_fraud"].to_numpy(), nums, cats, rule, dropped)


def load_banksim() -> Split:
    """BankSim (simulated card payments in Spain over 180 days; one step = one day).
    History features use a 7-day window because each step is a whole day.
    """
    df = pd.read_csv(RAW / "banksim" / "bs140513_032310.csv")
    for c in ["customer", "age", "gender", "merchant", "category"]:
        df[c] = df[c].str.strip("'")
    df = df.sort_values("step", kind="stable").reset_index(drop=True)
    df["weekday"] = (df["step"] % 7).astype("float32")
    df["log_amount"] = np.log1p(df["amount"]).astype("float32")
    df["ts"] = pd.Timestamp("2000-01-01") + pd.to_timedelta(df["step"], unit="D")  # step = 1 day
    hist = _history(df, "customer", "amount", "ts", "cust", window="7D")
    cats = ["age", "gender", "merchant", "category"]
    feats = ["log_amount", "weekday"] + hist + cats
    dropped = {"fraud": "label", "customer": "ID (only used to build history features)",
               "zipcodeOri, zipMerchant": "constant (28007)", "step": "used for the split"}
    return _split_by_time(df, "step", "fraud", feats, cats, "BankSim", "synthetic",
                          "Lopez-Rojas and Axelsson 2014 (Kaggle ealaxi/banksim1)", dropped)


def load_baf() -> Split:
    """Bank Account Fraud, Base variant (simulated account-opening applications over 8 months).
    Rows are applications, not payments, so there is no amount and no customer history.
    The split follows the dataset authors: months 0-4 train, 5 validation, 6-7 test.
    """
    df = pd.read_csv(RAW / "baf" / "Base.csv")
    cats = ["payment_type", "employment_status", "housing_status", "source", "device_os"]
    feats = [c for c in df.columns if c not in ("fraud_bool", "month")]
    feats = _drop_constant(feats, df)
    for c in feats:
        if c not in cats and df[c].dtype == "float64":
            df[c] = df[c].astype("float32")
    # Months 0-4 train, month 5 validation, months 6-7 test (the dataset authors test on months 6-7).
    tr, va, te = df[df.month <= 4], df[df.month == 5], df[df.month >= 6]
    nums = [c for c in feats if c not in cats]
    dropped = {"fraud_bool": "label", "month": "used for the split",
               "device_fraud_count": "constant in the Base variant"}
    return Split("Bank Account Fraud", "synthetic", "Jesus et al. 2022, NeurIPS (Kaggle sgpjesus/bank-account-fraud-dataset-neurips-2022, Base.csv)",
                 tr[feats], tr["fraud_bool"].to_numpy(), va[feats], va["fraud_bool"].to_numpy(),
                 te[feats], te["fraud_bool"].to_numpy(), nums, cats,
                 "by application month: train months 0-4, val month 5, test months 6-7", dropped)


LOADERS = {
    "ulb": load_ulb,
    "ieee_cis": load_ieee,
    "xente": load_xente,
    "paysim": load_paysim,
    "sparkov": load_sparkov,
    "banksim": load_banksim,
    "baf": load_baf,
}
REAL = ["ulb", "ieee_cis", "xente"]
SYNTHETIC = ["paysim", "sparkov", "banksim", "baf"]
