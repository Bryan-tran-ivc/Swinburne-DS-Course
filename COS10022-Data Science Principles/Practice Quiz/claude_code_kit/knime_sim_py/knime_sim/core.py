"""Core: KNIME settings.xml / workflow.knime parsing, Java RNG, table helpers."""
import os, re, io, math, zipfile, tempfile, glob, xml.etree.ElementTree as ET
import numpy as np
import pandas as pd

# ----------------------------------------------------------------- Java Random
_MASK = (1 << 48) - 1


class JavaRandom:
    """Bit-exact port of java.util.Random (used by KNIME for seeded sampling)."""

    def __init__(self, seed):
        self.s = (int(seed) ^ 0x5DEECE66D) & _MASK

    def next(self, bits):
        self.s = (self.s * 0x5DEECE66D + 0xB) & _MASK
        r = self.s >> (48 - bits)
        if bits == 32 and r & (1 << 31):
            r -= 1 << 32
        return r

    def nextInt(self, bound=None):
        if bound is None:
            return self.next(32)
        if bound & (bound - 1) == 0:
            return (bound * self.next(31)) >> 31
        while True:
            bits = self.next(31)
            val = bits % bound
            if bits - val + (bound - 1) < (1 << 31):
                return val

    def nextDouble(self):
        return ((self.next(26) << 27) + self.next(27)) * (1.0 / (1 << 53))


def java_shuffle(seq, seed):
    """java.util.Collections.shuffle(list, new Random(seed))."""
    a = list(seq)
    r = JavaRandom(seed)
    for i in range(len(a) - 1, 0, -1):
        j = r.nextInt(i + 1)
        a[i], a[j] = a[j], a[i]
    return a


# ------------------------------------------------------------ settings parsing
def _decode(v):
    if v is None:
        return None
    return re.sub(r"%%(\d{5})", lambda m: chr(int(m.group(1))), v)


def parse_config(elem):
    d = {}
    for c in elem:
        key = c.get("key")
        if c.tag.endswith("entry"):
            t, v = c.get("type"), c.get("value")
            if c.get("isnull") == "true":
                d[key] = None
                continue
            if t in ("xint", "xlong", "xshort", "xbyte"):
                d[key] = int(v)
            elif t in ("xdouble", "xfloat"):
                d[key] = float(v)
            elif t == "xboolean":
                d[key] = v == "true"
            else:
                d[key] = _decode(v)
        else:
            d[key] = parse_config(c)
    return d


def read_settings(path):
    return parse_config(ET.parse(path).getroot())


def arr(d, key=None):
    """Turn KNIME {'array-size': n, '0': .., '1': ..} into a list."""
    if key is not None:
        d = (d or {}).get(key)
    if not d:
        return []
    n = d.get("array-size", 0) or 0
    return [d.get(str(i)) for i in range(n)]


def g(d, *keys, default=None):
    """Nested get: g(cfg, 'a', 'b')."""
    cur = d
    for k in keys:
        if not isinstance(cur, dict) or k not in cur:
            return default
        cur = cur[k]
    return cur


# ------------------------------------------------------------ table helpers
def ktype(s):
    """KNIME-style type label of a pandas Series."""
    if isinstance(s.dtype, pd.BooleanDtype) or s.dtype == bool:
        return "Boolean"
    if pd.api.types.is_integer_dtype(s.dtype):
        return "Integer"
    if pd.api.types.is_float_dtype(s.dtype):
        return "Double"
    nn = s.dropna()
    if len(nn) and isinstance(nn.iloc[0], (frozenset, set)):
        return "Set"
    if len(nn) and isinstance(nn.iloc[0], (tuple, list)):
        return "List"
    return "String"


def is_numeric(s):
    return ktype(s) in ("Integer", "Double")


def is_nominal(s):
    return ktype(s) == "String"


def infer_series(values):
    """Values: list of str or None -> typed Series (Int64 / float64 / object)."""
    nn = [v for v in values if v is not None]
    if nn:
        try:
            ints = [int(v) for v in nn]
            if all(re.fullmatch(r"[+-]?\d+", v.strip()) for v in nn) and all(-2**63 <= x < 2**63 for x in ints):
                return pd.array([int(v) if v is not None else None for v in values], dtype="Int64")
        except ValueError:
            pass
        try:
            [float(v) for v in nn]
            if all(re.fullmatch(r"[+-]?(\d+\.?\d*|\.\d+)([eE][+-]?\d+)?|[+-]?(NaN|Infinity)", v.strip()) for v in nn):
                return np.array([float(v) if v is not None else np.nan for v in values], dtype=float)
        except ValueError:
            pass
    return np.array(values, dtype=object)


def fmt_num(x):
    """Java-like number to string."""
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return None
    if isinstance(x, (int, np.integer)):
        return str(int(x))
    x = float(x)
    if x == int(x) and abs(x) < 1e7:
        return f"{int(x)}.0"
    r = repr(x)
    return r


def new_rowids(n, prefix="Row"):
    return [f"{prefix}{i}" for i in range(n)]


def uniq_name(name, existing):
    if name not in existing:
        return name
    i = 1
    while f"{name} (#{i})" in existing:
        i += 1
    return f"{name} (#{i})"


# --------------------------------------------------- column selection configs
_TYPEMAP = {
    "DoubleValue": ("Double", "Integer"), "IntValue": ("Integer",), "LongValue": ("Integer",),
    "StringValue": ("String",), "BooleanValue": ("Boolean",),
    "DoubleCell": ("Double",), "IntCell": ("Integer",), "LongCell": ("Integer",),
    "StringCell": ("String",), "BooleanCell": ("Boolean",),
}


def _wild(p):
    return "^" + re.escape(p).replace(r"\*", ".*").replace(r"\?", ".") + "$"


def select_columns(cfg, df, default_all=None):
    """Resolve any KNIME column-filter configuration against df (keeps df order)."""
    cols = list(df.columns)
    if not cfg:
        return cols if default_all is None else default_all
    if "mode" in cfg and ("manualFilter" in cfg or "patternFilter" in cfg):  # Web-UI style (KNIME 5)
        mode = cfg.get("mode")
        if mode == "MANUAL":
            mf = cfg.get("manualFilter", {})
            sel = arr(mf, "manuallySelected")
            if mf.get("includeUnknownColumns"):
                desel = set(arr(mf, "manuallyDeselected"))
                return [c for c in cols if c in sel or c not in desel]
            return [c for c in cols if c in sel]
        if mode in ("REGEX", "WILDCARD"):
            pf = cfg.get("patternFilter", {})
            pat = pf.get("pattern", "")
            rx = re.compile(pat if mode == "REGEX" else _wild(pat), 0 if pf.get("isCaseSensitive") else re.I)
            hit = [c for c in cols if rx.fullmatch(c)]
            return [c for c in cols if (c not in hit)] if pf.get("isInverted") else hit
        if mode == "TYPE":
            types = set()
            for t in arr(cfg.get("typeFilter", {}), "selectedTypes"):
                types.update(_TYPEMAP.get(str(t).split(".")[-1], ()))
            return [c for c in cols if ktype(df[c]) in types]
    if "InclList" in cfg:  # GroupBy-style
        if cfg.get("keep_all_columns_selected"):
            excl = set(arr(cfg, "ExclList"))
            return [c for c in cols if c not in excl]
        incl = arr(cfg, "InclList")
        return [c for c in cols if c in incl]
    ft = cfg.get("filter-type")
    if ft == "name_pattern":
        np_ = cfg.get("name_pattern", {})
        pat = np_.get("pattern", "")
        flags = 0 if np_.get("caseSensitive", True) else re.I
        rx = re.compile(pat if np_.get("type") == "Regex" else _wild(pat), flags)
        hit = [c for c in cols if rx.fullmatch(c)]
        if np_.get("excludeMatching"):
            hit = [c for c in cols if c not in hit]
        return hit
    if ft == "datatype":
        types = set()
        for k, v in g(cfg, "datatype", "typelist", default={}).items():
            if v:
                types.update(_TYPEMAP.get(k.split(".")[-1], ()))
        return [c for c in cols if ktype(df[c]) in types]
    incl = arr(cfg, "included_names")
    excl = arr(cfg, "excluded_names")
    enforce = cfg.get("enforce_option", "EnforceExclusion" if excl or not incl else "EnforceInclusion")
    if enforce == "EnforceInclusion":
        return [c for c in cols if c in incl]
    return [c for c in cols if c not in excl]


# ------------------------------------------------------------------ workflow
class Node:
    def __init__(self, nid, folder, settings, kind, wfdir):
        self.id = nid
        self.folder = folder
        self.name = re.sub(r"\s*\(#\d+\)$", "", folder).replace("_", " ") if folder else f"node {nid}"
        self.title = f"{self.name} (#{nid})"
        self.settings = settings
        self.kind = kind  # NativeNode / SubNode / MetaNode
        self.factory = settings.get("factory") or ""
        self.short = self.factory.split(".")[-1]
        self.model = settings.get("model", {}) or {}
        self.wfdir = wfdir
        self.inner = None


class Workflow:
    def __init__(self, wfdir):
        self.dir = wfdir
        root = ET.parse(os.path.join(wfdir, "workflow.knime")).getroot()
        cfg = parse_config(root)
        self.name = os.path.basename(wfdir.rstrip("/"))
        self.nodes = {}
        for _, nd in (cfg.get("nodes") or {}).items():
            nid = nd["id"]
            sfile = nd.get("node_settings_file", "")
            folder = sfile.split("/")[0]
            kind = nd.get("node_type", "NativeNode")
            spath = os.path.join(wfdir, sfile)
            settings = read_settings(spath) if os.path.exists(spath) else {}
            n = Node(nid, folder, settings, kind, wfdir)
            if kind in ("SubNode", "MetaNode") or nd.get("node_is_meta"):
                inner_dir = os.path.join(wfdir, folder)
                if os.path.exists(os.path.join(inner_dir, "workflow.knime")):
                    n.inner = Workflow(inner_dir)
                    n.kind = "SubNode" if kind == "SubNode" else "MetaNode"
                if not n.short:
                    n.short = n.kind
            self.nodes[nid] = n
        self.conns = []
        for _, c in (cfg.get("connections") or {}).items():
            self.conns.append((c["sourceID"], c["sourcePort"], c["destID"], c["destPort"]))

    def order(self):
        deps = {n: set() for n in self.nodes}
        for s, _, d, _ in self.conns:
            if s in self.nodes and d in self.nodes:
                deps[d].add(s)
        done, out = set(), []
        while len(out) < len(self.nodes):
            ready = sorted(n for n in self.nodes if n not in done and deps[n] <= done)
            if not ready:  # cycle
                ready = sorted(n for n in self.nodes if n not in done)[:1]
            for n in ready:
                done.add(n)
                out.append(n)
        return out


def open_workflow(path):
    """Accept a .knwf file, a workflow folder, or a workflow.knime path."""
    if os.path.isfile(path) and path.endswith("workflow.knime"):
        return Workflow(os.path.dirname(path))
    if os.path.isdir(path):
        if os.path.exists(os.path.join(path, "workflow.knime")):
            return Workflow(path)
        hits = glob.glob(os.path.join(path, "*", "workflow.knime"))
        if hits:
            return Workflow(os.path.dirname(hits[0]))
        raise FileNotFoundError("no workflow.knime in " + path)
    tmp = tempfile.mkdtemp(prefix="knwf_")
    with zipfile.ZipFile(path) as z:
        z.extractall(tmp)
    hits = sorted(glob.glob(os.path.join(tmp, "**", "workflow.knime"), recursive=True), key=len)
    if not hits:
        raise FileNotFoundError("no workflow.knime inside " + path)
    return Workflow(os.path.dirname(hits[0]))
