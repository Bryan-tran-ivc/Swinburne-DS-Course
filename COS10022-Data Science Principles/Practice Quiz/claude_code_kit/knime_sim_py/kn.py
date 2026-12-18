"""kn.py - simulate KNIME nodes in Python (COS10022 quiz helper).

Every function mirrors one KNIME node and its default behaviour.
Tables are pandas DataFrames whose index is the KNIME RowID (Row0, Row1, ...).

EXACT vs KNIME:  readers, filters, rename, missing value, statistics, normalizer,
    partitioning/row sampling (Take from top; Draw randomly WITH a seed - bit-exact Java RNG),
    rule engine, string manipulation, math formula, cell splitter, binner, groupby,
    pivoting, one-to-many, concatenate, sorter, joiner, linear regression,
    naive bayes, k-means (first-k init), DBSCAN, scorer, numeric scorer,
    association rule learner.
APPROXIMATE: Linear sampling (+-1 row near exact multiples), random sampling with no seed,
    shuffle order, decision tree (no MDL pruning), random forest / GBT / XGBoost, MLP,
    logistic regression (solved exactly by MLE; KNIME SAG may differ in 3rd decimal).
"""
import sys, os, re, math, itertools
from collections import Counter, OrderedDict
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from knime_sim.core import JavaRandom, java_shuffle, infer_series, fmt_num, ktype
from knime_sim import exprs

pd.set_option("display.width", 200)
pd.set_option("display.max_columns", 40)


def _ids(n):
    return [f"Row{i}" for i in range(n)]


def _miss(v):
    return v is None or v is pd.NA or (isinstance(v, float) and math.isnan(v))


# ============================================================ IO
def _read(path, delimiter, header, quote, comment, prefix, has_row_id, skip_first_lines=0, encoding=None):
    import csv
    for enc in ([encoding] if encoding else ["utf-8-sig", "cp1252"]):
        try:
            text = open(path, encoding=enc).read()
            break
        except UnicodeDecodeError:
            continue
    lines = text.splitlines()[skip_first_lines:]
    lines = [l for l in lines if l.strip() != "" and not (comment and l.startswith(comment))]
    rows = list(csv.reader(lines, delimiter=delimiter, quotechar=quote or '"'))
    if header:
        names, rows = rows[0], rows[1:]
    else:
        names = []
    ncol = max([len(r) for r in rows] + [len(names)])
    used = []
    for i in range(ncol):
        nm = names[i].strip() if i < len(names) and names[i].strip() else f"{prefix}{i}"
        base, k = nm, 1
        while nm in used:
            nm = f"{base} (#{k})"; k += 1
        used.append(nm)
    rid = None
    if has_row_id:
        rid = [r[0] for r in rows]
        rows = [r[1:] for r in rows]
        used = used[1:]
        ncol -= 1
    data = {}
    for i, nm in enumerate(used):
        vals = [(r[i] if i < len(r) else None) for r in rows]
        vals = [None if v is None or v == "" else v for v in vals]
        data[nm] = infer_series(vals)
    return pd.DataFrame(data, index=rid or _ids(len(rows)))


def csv_reader(path, has_header=True, delimiter=",", quote='"', comment="#", has_row_id=False, **kw):
    """CSV Reader node. No header -> columns Column0, Column1, ..."""
    return _read(path, delimiter, has_header, quote, comment, "Column", has_row_id, **kw)


def file_reader(path, has_header=True, delimiter=",", quote='"', comment=None, has_row_id=False, **kw):
    """(old) File Reader node. No header -> columns Col0, Col1, ...  (iris.data: has_header=False!)"""
    return _read(path, delimiter, has_header, quote, comment, "Col", has_row_id, **kw)


def csv_writer(df, path, write_header=True, write_row_id=False):
    df.to_csv(path, header=write_header, index=write_row_id)
    return path


# ============================================================ columns / rows
def column_filter(df, include=None, exclude=None, regex=None, wildcard=None, types=None):
    cols = list(df.columns)
    if include is not None:
        keep = [c for c in cols if c in include]
    elif exclude is not None:
        keep = [c for c in cols if c not in exclude]
    elif regex is not None:
        keep = [c for c in cols if re.fullmatch(regex, c)]
    elif wildcard is not None:
        rx = "^" + re.escape(wildcard).replace(r"\*", ".*").replace(r"\?", ".") + "$"
        keep = [c for c in cols if re.match(rx, c)]
    elif types is not None:
        keep = [c for c in cols if ktype(df[c]) in types]
    else:
        keep = cols
    return df[keep].copy()


def column_rename(df, mapping):
    return df.rename(columns=mapping)


def column_resorter(df, order):
    rest = [c for c in df.columns if c not in order]
    return df[[c for c in order if c in df.columns] + rest]


def column_splitter(df, include):
    """Returns (top = columns NOT selected, bottom = selected columns) like KNIME."""
    sel = [c for c in df.columns if c in include]
    return df.drop(columns=sel), df[sel]


def row_filter(df, column, pattern=None, regex=False, wildcard=False, case_sensitive=True,
               lower=None, upper=None, missing=False, include=True):
    """Classic Row Filter: pattern match / range / missing; include or exclude matches."""
    s = df[column] if column != "RowID" else pd.Series(df.index, index=df.index)
    if missing:
        m = s.isna()
    elif pattern is not None:
        flags = 0 if case_sensitive else re.I
        if regex:
            rx = re.compile(pattern, flags)
        elif wildcard:
            rx = re.compile("^" + re.escape(pattern).replace(r"\*", ".*").replace(r"\?", ".") + "$", flags)
        else:
            rx = re.compile("^" + re.escape(pattern) + "$", flags)
        m = s.map(lambda v: (not _miss(v)) and rx.fullmatch(v if isinstance(v, str) else fmt_num(v)) is not None)
    else:
        x = pd.to_numeric(s, errors="coerce")
        m = pd.Series(True, index=df.index)
        if lower is not None:
            m &= x >= lower
        if upper is not None:
            m &= x <= upper
        m &= x.notna()
    m = m.fillna(False).astype(bool)
    return df[m] if include else df[~m]


def row_filter_expr(df, cond, include=True):
    """KNIME 5 Row Filter / Rule-based Row Filter: give a Rule Engine condition, e.g. '$age$ > 30 AND $sex$ = "Male"'."""
    m = exprs.apply_rules(df, [f"{cond} => TRUE"]).fillna(False).astype(bool)
    return df[m] if include else df[~m]


def missing_value(df, number="mean", integer=None, string="most_frequent", per_column=None, fixed=None):
    """Missing Value node. Options: mean, median, most_frequent, min, max, fixed, remove_row, previous, next,
    linear, nothing. Integer columns follow `integer` (default = `number`); mean on Integer is rounded like KNIME."""
    out = df.copy()
    integer = integer or number
    per_column = per_column or {}
    drop = pd.Series(False, index=df.index)
    for c in df.columns:
        t = ktype(df[c])
        how = per_column.get(c, integer if t == "Integer" else number if t == "Double" else string)
        s = out[c]
        if not s.isna().any() or how == "nothing":
            continue
        if how == "remove_row":
            drop |= s.isna(); continue
        if how in ("mean", "median", "min", "max"):
            v = getattr(pd.to_numeric(s), how)()
            if t == "Integer":
                v = int(math.floor(v + 0.5))
            out[c] = s.fillna(v)
        elif how == "most_frequent":
            out[c] = s.fillna(s.dropna().value_counts(sort=True).index[0])
        elif how == "fixed":
            out[c] = s.fillna(fixed[c] if isinstance(fixed, dict) else fixed)
        elif how == "previous":
            out[c] = s.ffill()
        elif how == "next":
            out[c] = s.bfill()
        elif how == "linear":
            out[c] = pd.to_numeric(s).interpolate()
    return out[~drop]


def statistics(df, median=True):
    """Statistics node, output 1 (numeric). Std. deviation / Variance use n-1 like KNIME."""
    rows = OrderedDict()
    for c in df.columns:
        if ktype(df[c]) not in ("Integer", "Double"):
            continue
        x = pd.to_numeric(df[c], errors="coerce").astype(float)
        v = x.dropna()
        r = OrderedDict(Min=v.min(), Max=v.max(), Mean=v.mean(), **{"Std. deviation": v.std(ddof=1)},
                        Variance=v.var(ddof=1), Skewness=v.skew(), Kurtosis=v.kurt(), **{"Overall sum": v.sum()},
                        **{"No. zeros": int((v == 0).sum()), "No. missings": int(x.isna().sum()), "Row count": len(x)})
        if median:
            r["Median"] = v.median()
        rows[c] = r
    return pd.DataFrame(rows).T


def nominal_counts(df, column):
    """Statistics node 'Nominal' tab / Value Counter."""
    return df[column].value_counts(dropna=False).rename("Count").to_frame()


def number_to_string(df, columns):
    out = df.copy()
    for c in columns:
        out[c] = pd.Series([fmt_num(v) if not _miss(v) else None for v in df[c]], index=df.index, dtype=object)
    return out


def string_to_number(df, columns, to="double"):
    out = df.copy()
    for c in columns:
        x = pd.to_numeric(df[c], errors="coerce")
        out[c] = x.round().astype("Int64") if to == "int" else x.astype(float)
    return out


def double_to_int(df, columns, rounding="round"):
    """rounding: round (Java Math.round, .5 up) | floor | ceil"""
    f = {"round": lambda v: math.floor(v + 0.5), "floor": math.floor, "ceil": math.ceil}[rounding]
    out = df.copy()
    for c in columns:
        out[c] = pd.array([None if _miss(v) else int(f(float(v))) for v in df[c]], dtype="Int64")
    return out


def one_to_many(df, columns, remove_sources=False):
    out = df.copy()
    for c in columns:
        for val in pd.unique(df[c].dropna()):
            out[str(val)] = (df[c] == val).astype("Int64")
        if remove_sources:
            out = out.drop(columns=c)
    return out


# ============================================================ sampling
def _count(n, fraction=None, count=None):
    if count is not None:
        return min(int(count), n)
    return int(n * fraction + 1e-9) if fraction is not None else n


def _linear_idx(n, k):
    if k <= 0:
        return []
    if k >= n:
        return list(range(n))
    return sorted({(j * n) // k for j in range(k - 1)} | {n - 1})


def _select(df, mode, k, seed, class_column):
    n = len(df)
    if mode in ("top", "first", "take_from_top"):
        idx = list(range(k))
    elif mode == "linear":
        idx = _linear_idx(n, k)
    elif mode == "random":
        if seed is None:
            seed = np.random.randint(0, 2**62)
            print("[kn] WARNING: no seed -> KNIME gives a different split every run")
        idx = sorted(java_shuffle(range(n), seed)[:k])
    elif mode == "stratified":
        if seed is None:
            seed = np.random.randint(0, 2**62)
        frac = k / n
        idx = []
        for _, grp in df.reset_index(drop=True).groupby(class_column, sort=False):
            gi = list(grp.index)
            kk = int(round(len(gi) * frac))
            idx += [gi[i] for i in java_shuffle(range(len(gi)), seed)[:kk]]
        idx = sorted(idx)
    else:
        raise ValueError(mode)
    return idx


def partitioning(df, fraction=None, count=None, mode="random", seed=None, class_column=None):
    """Partitioning node -> (top/first partition, bottom/rest).
    mode: 'top' (Take from top) | 'linear' | 'random' (Draw randomly) | 'stratified'.
    Relative: k = floor(n*fraction).  Random+seed is bit-exact with KNIME."""
    k = _count(len(df), fraction, count)
    idx = _select(df, mode, k, seed, class_column)
    mask = np.zeros(len(df), bool)
    mask[idx] = True
    return df[mask], df[~mask]


def row_sampling(df, fraction=None, count=None, mode="random", seed=None, class_column=None):
    return partitioning(df, fraction, count, mode, seed, class_column)[0]


def shuffle(df, seed=None):
    """Order only (KNIME uses a different algorithm - numbers unaffected)."""
    return df.iloc[java_shuffle(range(len(df)), seed if seed is not None else np.random.randint(0, 2**62))]


def concatenate(top, bottom, duplicate="append_suffix", suffix="_dup", intersection=False):
    b = bottom.copy()
    if duplicate == "append_suffix":
        seen = set(top.index)
        new = []
        for r in b.index:
            while r in seen:
                r = r + suffix
            seen.add(r)
            new.append(r)
        b.index = new
    elif duplicate == "skip":
        b = b[~b.index.isin(top.index)]
    out = pd.concat([top, b], join="inner" if intersection else "outer")
    return out


def sorter(df, by, ascending=True, missing_to_end=False):
    by = [by] if isinstance(by, str) else by
    asc = [ascending] * len(by) if isinstance(ascending, bool) else ascending
    return df.sort_values(by, ascending=asc, kind="mergesort", na_position="last" if missing_to_end else "first")


def joiner(left, right, left_on, right_on=None, how="inner", suffix=" (right)"):
    """Joiner: how = inner | left | right | outer. RowIDs become left_right."""
    right_on = right_on or left_on
    L, R = left.reset_index(names="__lid"), right.reset_index(names="__rid")
    R = R.rename(columns={c: (c + suffix if c in L.columns and c not in ("__rid",) else c) for c in R.columns})
    ro = [c + suffix if c in left.columns else c for c in ([right_on] if isinstance(right_on, str) else right_on)]
    m = L.merge(R, left_on=left_on, right_on=ro, how=how)
    m.index = [f"{a}_{b}" if isinstance(a, str) and isinstance(b, str) else (a if isinstance(a, str) else b) for a, b in zip(m["__lid"], m["__rid"])]
    return m.drop(columns=["__lid", "__rid"])


# ============================================================ expressions
def rule_engine(df, rules, new_column="prediction", replace=None):
    """rules: list of strings, e.g. ['$Class$ = "Iris-setosa" => "class 1"', 'TRUE => "class 3"']"""
    if isinstance(rules, str):
        rules = rules.strip().splitlines()
    out = df.copy()
    out[replace or new_column] = exprs.apply_rules(df, rules)
    return out


def string_manipulation(df, expression, new_column=None, replace=None, return_type="String"):
    out = df.copy()
    out[replace or new_column] = exprs.string_manipulation(df, expression, return_type="java.lang." + return_type)
    return out


def math_formula(df, expression, new_column=None, replace=None, convert_to_int=False):
    """JEP syntax: $col$, + - * / ^, abs sqrt ln log(=log10) exp round floor ceil min max if(), COL_MEAN($c$) ..."""
    out = df.copy()
    out[replace or new_column] = exprs.math_formula(df, expression, convert_to_int)
    return out


def cell_splitter(df, column, delimiter, output="columns", remove_whitespace=True, n_cols=None):
    """output: 'columns' -> col_Arr[0], col_Arr[1]... (types guessed) | 'list' | 'set' (removes duplicates)."""
    out = df.copy()
    parts = [None if _miss(v) else [p.strip() if remove_whitespace else p for p in str(v).split(delimiter)] for v in df[column]]
    if output == "set":
        out[column + "_SplitResultSet"] = [None if p is None else frozenset(x for x in p if x != "") for p in parts]
        return out
    if output == "list":
        out[column + "_SplitResultList"] = [None if p is None else tuple(p) for p in parts]
        return out
    n = n_cols or max((len(p) for p in parts if p), default=0)
    for i in range(n):
        out[f"{column}_Arr[{i}]"] = infer_series([p[i] if p and i < len(p) and p[i] != "" else None for p in parts])
    return out


def numeric_binner(df, column, bins, new_column=None):
    """bins: list of (name, left, right, left_open, right_open); e.g. ('Bin1', -inf, 0, True, True)."""
    vals = []
    for v in pd.to_numeric(df[column], errors="coerce"):
        lab = None
        if not _miss(v):
            for name, lo, hi, lo_open, hi_open in bins:
                okl = v > lo if lo_open else v >= lo
                okh = v < hi if hi_open else v <= hi
                if okl and okh:
                    lab = name
                    break
        vals.append(lab)
    out = df.copy()
    out[new_column or column] = pd.Series(vals, index=df.index, dtype=object)
    return out


def auto_binner(df, column, n_bins, method="equal_width", new_column=None):
    x = pd.to_numeric(df[column], errors="coerce")
    if method == "equal_width":
        lab = pd.cut(x, n_bins, labels=[f"Bin {i+1}" for i in range(n_bins)], include_lowest=True)
    else:
        lab = pd.qcut(x, n_bins, labels=[f"Bin {i+1}" for i in range(n_bins)], duplicates="drop")
    out = df.copy()
    out[new_column or f"{column} [Binned]"] = lab.astype(object)
    return out


def normalizer(df, columns=None, mode="minmax", new_min=0.0, new_max=1.0):
    """mode: minmax | zscore (sample SD, n-1) | decimal. Returns (normalized df, model)."""
    columns = columns or [c for c in df.columns if ktype(df[c]) in ("Integer", "Double")]
    model = {"mode": mode, "new_min": new_min, "new_max": new_max, "params": {}}
    for c in columns:
        x = pd.to_numeric(df[c]).astype(float)
        if mode == "minmax":
            model["params"][c] = (x.min(), x.max())
        elif mode == "zscore":
            model["params"][c] = (x.mean(), x.std(ddof=1))
        else:
            m = x.abs().max()
            j = 0
            while m / (10 ** j) >= 1:
                j += 1
            model["params"][c] = (j,)
    return normalizer_apply(model, df), model


def normalizer_apply(model, df):
    out = df.copy()
    for c, p in model["params"].items():
        x = pd.to_numeric(df[c]).astype(float)
        if model["mode"] == "minmax":
            lo, hi = p
            out[c] = (x - lo) / (hi - lo) * (model["new_max"] - model["new_min"]) + model["new_min"] if hi != lo else model["new_min"]
        elif model["mode"] == "zscore":
            mu, sd = p
            out[c] = (x - mu) / sd
        else:
            out[c] = x / 10 ** p[0]
    return out


# ============================================================ aggregation
_AGG = {
    "mean": ("Mean", lambda s: pd.to_numeric(s).mean()),
    "sum": ("Sum", lambda s: pd.to_numeric(s).sum()),
    "count": ("Count", lambda s: int(s.notna().sum())),
    "unique count": ("Unique count", lambda s: int(s.nunique())),
    "min": ("Minimum", lambda s: s.min()),
    "max": ("Maximum", lambda s: s.max()),
    "median": ("Median", lambda s: pd.to_numeric(s).median()),
    "std": ("Standard deviation", lambda s: pd.to_numeric(s).std(ddof=1)),
    "variance": ("Variance", lambda s: pd.to_numeric(s).var(ddof=1)),
    "first": ("First", lambda s: s.iloc[0] if len(s) else None),
    "last": ("Last", lambda s: s.iloc[-1] if len(s) else None),
    "mode": ("Mode", lambda s: s.mode().iloc[0] if len(s.dropna()) else None),
    "range": ("Range", lambda s: pd.to_numeric(s).max() - pd.to_numeric(s).min()),
    "list": ("List", lambda s: list(s.dropna())),
    "set": ("Set", lambda s: sorted(set(s.dropna()), key=str)),
    "concatenate": ("Concatenate", lambda s: ", ".join(map(str, s.dropna()))),
    "percent": ("Percent", None),
}


def groupby(df, groups, aggs=None, naming="method(column)"):
    """aggs: list of (column, method) e.g. [('Petal_Length','mean'), ('Class','count')].
    naming: 'method(column)' -> Mean(Petal_Length) | 'keep' -> original names."""
    groups = [groups] if isinstance(groups, str) else list(groups)
    aggs = aggs or []
    rows = []
    key_iter = df.groupby(groups, sort=True, dropna=False) if groups else [((), df)]
    for key, grp in key_iter:
        key = key if isinstance(key, tuple) else (key,)
        r = OrderedDict(zip(groups, key))
        for col, meth in aggs:
            label, fn = _AGG[meth.lower()]
            name = col if naming == "keep" else f"{label}({col})"
            r[name] = (len(grp) / len(df) * 100) if meth.lower() == "percent" else fn(grp[col])
        rows.append(r)
    return pd.DataFrame(rows, index=_ids(len(rows)))


def pivoting(df, groups, pivots, aggs):
    """Returns (pivot table, group totals, pivot totals). Columns '<pivot value>+Mean(col)'."""
    groups = [groups] if isinstance(groups, str) else list(groups)
    pivots = [pivots] if isinstance(pivots, str) else list(pivots)
    pvals = sorted({tuple(r) for r in df[pivots].dropna().itertuples(index=False)})
    rows = []
    for key, grp in df.groupby(groups, sort=True):
        key = key if isinstance(key, tuple) else (key,)
        r = OrderedDict(zip(groups, key))
        for pv in pvals:
            sub = grp
            for c, v in zip(pivots, pv):
                sub = sub[sub[c] == v]
            for col, meth in aggs:
                label, fn = _AGG[meth.lower()]
                r[f"{'_'.join(map(str, pv))}+{label}({col})"] = fn(sub[col]) if len(sub) else None
        rows.append(r)
    piv = pd.DataFrame(rows, index=_ids(len(rows)))
    return piv, groupby(df, groups, aggs), None


def crosstab(df, row_var, col_var):
    """Crosstab node: counts + chi-square test."""
    from scipy.stats import chi2_contingency
    t = pd.crosstab(df[row_var], df[col_var])
    chi2, p, dof, exp = chi2_contingency(t, correction=False)
    return t, {"Chi-Square": chi2, "DF": dof, "p-value": p}


# ============================================================ models
def _design(df, cols, levels=None):
    X, names, levels = [], [], dict(levels or {})
    for c in cols:
        if ktype(df[c]) in ("Integer", "Double"):
            X.append(pd.to_numeric(df[c]).astype(float).to_numpy()); names.append(c)
        else:
            lv = levels.get(c) or list(pd.unique(df[c].dropna()))
            levels[c] = lv
            for v in lv[1:]:
                X.append((df[c] == v).astype(float).to_numpy()); names.append(f"{c}={v}")
    return np.column_stack(X) if X else np.zeros((len(df), 0)), names, levels


def linear_regression_learner(df, target, inputs=None, intercept=True):
    """Returns model; model['coef_table'] = Coefficients and Statistics (Variable, Coeff., Std. Err., t-value, P>|t|)."""
    from scipy import stats
    inputs = inputs or [c for c in df.columns if c != target and ktype(df[c]) in ("Integer", "Double")]
    X, names, levels = _design(df, inputs)
    y = pd.to_numeric(df[target]).astype(float).to_numpy()
    if intercept:
        X = np.column_stack([X, np.ones(len(y))]); names = names + ["Intercept"]
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    res = y - X @ beta
    n, p = X.shape
    sigma2 = res @ res / (n - p)
    se = np.sqrt(np.diag(sigma2 * np.linalg.pinv(X.T @ X)))
    t = beta / se
    pv = 2 * stats.t.sf(np.abs(t), n - p)
    tab = pd.DataFrame({"Variable": names, "Coeff.": beta, "Std. Err.": se, "t-value": t, "P>|t|": pv})
    r2 = 1 - res @ res / ((y - y.mean()) @ (y - y.mean()))
    return {"type": "linreg", "target": target, "inputs": inputs, "levels": levels, "beta": beta, "names": names,
            "intercept": intercept, "coef_table": tab, "R2": r2, "adjR2": 1 - (1 - r2) * (n - 1) / (n - p)}


def regression_predictor(model, df, name=None):
    X, _, _ = _design(df, model["inputs"], model["levels"])
    if model["intercept"]:
        X = np.column_stack([X, np.ones(len(df))])
    out = df.copy()
    out[name or f"Prediction ({model['target']})"] = X @ model["beta"]
    return out


def logistic_regression_learner(df, target, inputs=None, reference=None):
    """Multinomial logit by maximum likelihood. Reference category default = last in sorted order (KNIME)."""
    import statsmodels.api as sm
    inputs = inputs or [c for c in df.columns if c != target]
    X, names, levels = _design(df, inputs)
    cats = sorted(pd.unique(df[target].dropna()), key=str)
    reference = reference if reference is not None else cats[-1]
    order = [reference] + [c for c in cats if c != reference]
    y = df[target].map({c: i for i, c in enumerate(order)}).to_numpy()
    Xc = sm.add_constant(X, has_constant="add")
    fit = sm.MNLogit(y, Xc).fit(disp=0, maxiter=500)
    rows = []
    for k, cat in enumerate(order[1:]):
        for j, nm in enumerate(["Constant"] + names):
            rows.append({"Logit": cat, "Variable": nm, "Coeff.": fit.params[j, k], "Std. Err.": fit.bse[j, k],
                         "z-score": fit.tvalues[j, k], "P>|z|": fit.pvalues[j, k]})
    return {"type": "logreg", "target": target, "inputs": inputs, "levels": levels, "fit": fit, "order": order,
            "coef_table": pd.DataFrame(rows)}


def logistic_regression_predictor(model, df, name=None, probabilities=False):
    import statsmodels.api as sm
    X, _, _ = _design(df, model["inputs"], model["levels"])
    P = model["fit"].predict(sm.add_constant(X, has_constant="add"))
    out = df.copy()
    out[name or f"Prediction ({model['target']})"] = [model["order"][i] for i in P.argmax(1)]
    if probabilities:
        for i, c in enumerate(model["order"]):
            out[f"P ({model['target']}={c})"] = P[:, i]
    return out


def naive_bayes_learner(df, class_column, default_prob=1e-4, min_sd=1e-4):
    """Gaussian for numeric attributes, frequencies for nominal ones (zero counts -> default_prob)."""
    y = df[class_column]
    classes = list(pd.unique(y.dropna()))
    m = {"type": "nb", "target": class_column, "classes": classes, "prior": {}, "num": {}, "nom": {},
         "default_prob": default_prob}
    for c in classes:
        sub = df[y == c]
        m["prior"][c] = len(sub) / int(y.notna().sum())
        for col in df.columns:
            if col == class_column:
                continue
            if ktype(df[col]) in ("Integer", "Double"):
                x = pd.to_numeric(sub[col]).dropna()
                m["num"][(col, c)] = (x.mean(), max(x.std(ddof=1) if len(x) > 1 else 0.0, min_sd), len(x))
            elif ktype(df[col]) == "String":
                vc = sub[col].value_counts()
                m["nom"][(col, c)] = (vc.to_dict(), int(sub[col].notna().sum()))
    return m


def naive_bayes_predictor(model, df, name=None, probabilities=False):
    out = df.copy()
    preds, probs = [], []
    for _, row in df.iterrows():
        logp = {}
        for c in model["classes"]:
            lp = math.log(model["prior"][c])
            for (col, cc), (mu, sd, _) in model["num"].items():
                if cc != c or col not in row or _miss(row[col]):
                    continue
                lp += -0.5 * math.log(2 * math.pi * sd * sd) - (float(row[col]) - mu) ** 2 / (2 * sd * sd)
            for (col, cc), (cnt, tot) in model["nom"].items():
                if cc != c or col not in row or _miss(row[col]):
                    continue
                p = cnt.get(row[col], 0) / tot if tot else 0
                lp += math.log(p if p > 0 else model["default_prob"])
            logp[c] = lp
        mx = max(logp.values())
        z = sum(math.exp(v - mx) for v in logp.values())
        preds.append(max(logp, key=logp.get))
        probs.append({c: math.exp(v - mx) / z for c, v in logp.items()})
    out[name or f"Prediction ({model['target']})"] = preds
    if probabilities:
        for c in model["classes"]:
            out[f"P ({model['target']}={c})"] = [p[c] for p in probs]
    return out


def _onehot_fit(df, inputs):
    X, names, levels = [], [], {}
    for c in inputs:
        if ktype(df[c]) in ("Integer", "Double"):
            names.append(c)
        else:
            levels[c] = list(pd.unique(df[c].dropna()))
            names += [f"{c}={v}" for v in levels[c]]
    return names, levels


def _onehot(df, inputs, levels):
    cols = []
    for c in inputs:
        if c in levels:
            cols += [(df[c] == v).astype(float).to_numpy() for v in levels[c]]
        else:
            cols.append(pd.to_numeric(df[c]).astype(float).fillna(-1e18).to_numpy())
    return np.column_stack(cols)


def tree_learner(df, target, inputs=None, kind="decision_tree", quality="gini", min_records=2, n_models=100,
                 seed=0, max_depth=None, regression=False, learning_rate=0.1, hidden=(12,), max_iter=300):
    """APPROXIMATE (sklearn). kind: decision_tree | random_forest | tree_ensemble | gbt | xgboost | mlp."""
    from sklearn import tree, ensemble, neural_network
    inputs = inputs or [c for c in df.columns if c != target]
    names, levels = _onehot_fit(df, inputs)
    X = _onehot(df, inputs, levels)
    y = df[target].to_numpy() if not regression else pd.to_numeric(df[target]).astype(float).to_numpy()
    crit = {"gini": "gini", "gain_ratio": "entropy", "information_gain": "entropy", "entropy": "entropy"}.get(quality, "gini")
    rs = int(seed) % (2**32)
    if kind == "decision_tree":
        est = (tree.DecisionTreeRegressor(min_samples_split=max(2, min_records), random_state=rs) if regression else
               tree.DecisionTreeClassifier(criterion=crit, min_samples_split=max(2, min_records), random_state=rs))
    elif kind in ("random_forest", "tree_ensemble"):
        mf = "sqrt" if kind == "random_forest" else None
        est = (ensemble.RandomForestRegressor(n_models, max_features=mf, random_state=rs, max_depth=max_depth) if regression
               else ensemble.RandomForestClassifier(n_models, criterion=crit, max_features=mf, random_state=rs, max_depth=max_depth))
    elif kind == "gbt":
        est = (ensemble.GradientBoostingRegressor if regression else ensemble.GradientBoostingClassifier)(
            n_estimators=n_models, learning_rate=learning_rate, max_depth=max_depth or 4, random_state=rs)
    elif kind == "xgboost":
        import xgboost as xgb
        if regression:
            est = xgb.XGBRegressor(n_estimators=n_models, max_depth=max_depth or 6, learning_rate=0.3, random_state=rs)
        else:
            cl = list(pd.unique(df[target].dropna()))
            y = np.array([cl.index(v) for v in y])
            est = xgb.XGBClassifier(n_estimators=n_models, max_depth=max_depth or 6, learning_rate=0.3, random_state=rs)
            est.fit(X, y)
            return {"type": "tree", "target": target, "inputs": inputs, "levels": levels, "est": est, "classes": cl}
    elif kind == "mlp":
        est = (neural_network.MLPRegressor if regression else neural_network.MLPClassifier)(
            hidden_layer_sizes=hidden, activation="logistic", max_iter=max_iter, random_state=rs)
    est.fit(X, y)
    return {"type": "tree", "target": target, "inputs": inputs, "levels": levels, "est": est, "classes": None,
            "regression": regression}


def tree_predictor(model, df, name=None):
    X = _onehot(df, model["inputs"], model["levels"])
    p = model["est"].predict(X)
    if model.get("classes"):
        p = [model["classes"][int(i)] for i in p]
    out = df.copy()
    out[name or f"Prediction ({model['target']})"] = p
    return out


def k_means(df, k, columns=None, init="first", seed=None, max_iter=99):
    """init 'first' = first k rows (exact KNIME). Returns (data with 'Cluster' = cluster_0.., centroids)."""
    columns = columns or [c for c in df.columns if ktype(df[c]) in ("Integer", "Double")]
    X = df[columns].astype(float).to_numpy()
    if init == "first":
        C = X[:k].copy()
    else:
        C = X[java_shuffle(range(len(X)), seed or 0)[:k]].copy()
    lab = None
    for _ in range(max_iter):
        d = ((X[:, None, :] - C[None]) ** 2).sum(-1)
        new = d.argmin(1)
        if lab is not None and (new == lab).all():
            break
        lab = new
        for j in range(k):
            if (lab == j).any():
                C[j] = X[lab == j].mean(0)
    out = df.copy()
    out["Cluster"] = [f"cluster_{i}" for i in lab]
    return out, pd.DataFrame(C, columns=columns, index=[f"cluster_{i}" for i in range(k)])


def cluster_assigner(centroids, df):
    X = df[list(centroids.columns)].astype(float).to_numpy()
    d = ((X[:, None, :] - centroids.to_numpy()[None]) ** 2).sum(-1)
    out = df.copy()
    out["Cluster"] = [centroids.index[i] for i in d.argmin(1)]
    return out


def dbscan(df, eps, min_pts, columns=None, p=2):
    """Numeric Distances (L-norm p) + DBSCAN. Output 'Cluster' = Cluster_0.. / Noise."""
    from sklearn.neighbors import NearestNeighbors
    columns = columns or [c for c in df.columns if ktype(df[c]) in ("Integer", "Double")]
    X = df[columns].astype(float).to_numpy()
    nb = NearestNeighbors(radius=eps, p=p).fit(X).radius_neighbors(X, return_distance=False)
    n = len(X)
    lab = np.full(n, -2)
    cid = -1
    for i in range(n):
        if lab[i] != -2:
            continue
        if len(nb[i]) < min_pts:
            lab[i] = -1
            continue
        cid += 1
        lab[i] = cid
        stack = list(nb[i])
        while stack:
            j = stack.pop()
            if lab[j] == -1:
                lab[j] = cid
            if lab[j] != -2:
                continue
            lab[j] = cid
            if len(nb[j]) >= min_pts:
                stack.extend(nb[j])
    out = df.copy()
    out["Cluster"] = ["Noise" if l < 0 else f"Cluster_{l}" for l in lab]
    return out


# ============================================================ scoring
def scorer(df, actual, predicted, show=True):
    """Scorer node. Returns (confusion matrix, accuracy statistics) - same rows/cols as KNIME."""
    a, p = df[actual].astype(object), df[predicted].astype(object)
    labels = sorted(set(a.dropna()) | set(p.dropna()), key=str)
    cm = pd.crosstab(a, p).reindex(index=labels, columns=labels, fill_value=0)
    n = int(cm.values.sum())
    rows = OrderedDict()
    for c in labels:
        tp = int(cm.loc[c, c]); fp = int(cm[c].sum() - tp); fn = int(cm.loc[c].sum() - tp); tn = n - tp - fp - fn
        rec = tp / (tp + fn) if tp + fn else float("nan")
        prec = tp / (tp + fp) if tp + fp else float("nan")
        spec = tn / (tn + fp) if tn + fp else float("nan")
        f = 2 * prec * rec / (prec + rec) if prec + rec else float("nan")
        rows[c] = OrderedDict(TruePositives=tp, FalsePositives=fp, TrueNegatives=tn, FalseNegatives=fn, Recall=rec,
                              Precision=prec, Sensitivity=rec, Specificity=spec, **{"F-measure": f})
    acc = np.trace(cm.values) / n
    pe = sum(cm.loc[c].sum() * cm[c].sum() for c in labels) / n ** 2
    kappa = (acc - pe) / (1 - pe) if pe != 1 else float("nan")
    stats = pd.DataFrame(rows).T
    stats.loc["Overall", "Accuracy"] = acc
    stats.loc["Overall", "Cohen's kappa"] = kappa
    if show:
        print("Confusion matrix (rows = actual, columns = predicted):\n", cm, "\n")
        print(stats.to_string(float_format=lambda v: f"{v:.3f}"))
        print(f"\nAccuracy = {acc:.4f}   Error = {1-acc:.4f}   Cohen's kappa = {kappa:.4f}   "
              f"Correct = {np.trace(cm.values)}   Wrong = {n - np.trace(cm.values)}")
    return cm, stats


def numeric_scorer(df, reference, predicted, show=True):
    y = pd.to_numeric(df[reference]).astype(float).to_numpy()
    p = pd.to_numeric(df[predicted]).astype(float).to_numpy()
    e = y - p
    r = OrderedDict([("R^2", 1 - (e @ e) / ((y - y.mean()) @ (y - y.mean()))),
                     ("mean absolute error", np.abs(e).mean()), ("mean squared error", (e ** 2).mean()),
                     ("root mean squared error", math.sqrt((e ** 2).mean())), ("mean signed difference", (p - y).mean()),
                     ("mean absolute percentage error", np.mean(np.abs(e / y)) if (y != 0).all() else float("nan"))])
    if show:
        for k, v in r.items():
            print(f"{k:32s} {v:.6f}")
    return r


def roc_auc(df, actual, score_column, positive):
    from sklearn.metrics import roc_auc_score
    return roc_auc_score((df[actual] == positive).astype(int), df[score_column])


# ============================================================ association rules
def _transactions(df, column=None):
    if column:
        return [frozenset(t) for t in df[column] if t is not None]
    cols = list(df.columns)  # 0/1 item columns
    return [frozenset(c for c in cols if str(r[c]) in ("1", "1.0", "True", "true", "y", "Y")) for _, r in df.iterrows()]


def frequent_itemsets(transactions, min_support):
    n = len(transactions)
    need = min_support * n - 1e-9
    items = sorted({i for t in transactions for i in t}, key=str)
    L, k, cur = {}, 1, [frozenset([i]) for i in items]
    while cur:
        cnt = {c: sum(1 for t in transactions if c <= t) for c in cur}
        lk = {c: v for c, v in cnt.items() if v >= need}
        L.update(lk)
        k += 1
        keys = list(lk)
        cand = {a | b for a in keys for b in keys if len(a | b) == k}
        cur = [c for c in cand if all(frozenset(s) in lk for s in itertools.combinations(c, k - 1))]
    return {s: v / n for s, v in L.items()}


def association_rule_learner(df, min_support=0.1, min_confidence=0.8, column=None, single_consequent=True):
    """KNIME Association Rule Learner (column = Cell Splitter 'As set' column, or 0/1 item columns).
    Rules X -> Y with Support, Confidence, Lift, Leverage."""
    T = _transactions(df, column)
    F = frequent_itemsets(T, min_support)
    rules = []
    for s, sup in F.items():
        if len(s) < 2:
            continue
        for r in range(1, len(s)):
            for cons in itertools.combinations(sorted(s, key=str), len(s) - r):
                if single_consequent and len(cons) != 1:
                    continue
                cons = frozenset(cons)
                ant = s - cons
                conf = sup / F[ant]
                if conf >= min_confidence - 1e-12:
                    rules.append({"Antecedent": ", ".join(sorted(ant, key=str)), "Consequent": ", ".join(sorted(cons, key=str)),
                                  "Support": sup, "Confidence": conf, "Lift": conf / F[cons],
                                  "Leverage": sup - F[ant] * F[cons], "Items": len(s)})
    out = pd.DataFrame(rules)
    if len(out):
        out = out.sort_values(["Confidence", "Support"], ascending=False).reset_index(drop=True)
    freq = pd.DataFrame([{"Itemset": ", ".join(sorted(s, key=str)), "Support": v, "Size": len(s)} for s, v in F.items()])
    if len(freq):
        freq = freq.sort_values(["Size", "Support"], ascending=[True, False]).reset_index(drop=True)
    return out, freq


def apriori_weka(df, min_confidence=0.9, lower_bound_support=0.1, upper_bound_support=1.0, delta=0.05, n_rules=10):
    """Weka Apriori (3.7) on 0/1 columns (-Z: only 'item=1' counted). Lowers support from upper bound by delta
    until n_rules rules with confidence >= min_confidence are found or the lower bound is reached."""
    T = _transactions(df)
    n = len(T)
    sup = upper_bound_support - delta
    rules = []
    while True:
        need = int(sup * n + 0.5)
        F = frequent_itemsets(T, need / n)
        rules = []
        for s, sp in F.items():
            for r in range(1, len(s)):
                for cons in itertools.combinations(sorted(s, key=str), r):
                    cons = frozenset(cons); ant = s - cons
                    conf = sp / F[ant]
                    if conf >= min_confidence - 1e-12:
                        rules.append({"Premise": ", ".join(sorted(ant, key=str)), "Consequence": ", ".join(sorted(cons, key=str)),
                                      "Support count": round(sp * n), "Confidence": conf, "Lift": conf / F[cons]})
        if len(rules) >= n_rules or sup - delta < lower_bound_support - 1e-9:
            break
        sup -= delta
    out = pd.DataFrame(rules)
    if len(out):
        out = out.sort_values(["Confidence", "Support count"], ascending=False).head(n_rules).reset_index(drop=True)
    print(f"[kn] Weka Apriori stopped at minimum support {sup:.2f} ({int(sup*n+0.5)} instances)")
    return out
