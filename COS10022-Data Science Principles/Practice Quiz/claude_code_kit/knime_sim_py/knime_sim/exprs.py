"""Expression languages: Rule Engine, String Manipulation, Math Formula (JEP)."""
import re, math
import numpy as np
import pandas as pd


def _missing(v):
    return v is None or (isinstance(v, float) and math.isnan(v)) or v is pd.NA


# =============================================================== Rule Engine
_TOK = re.compile(r'''
    (?P<ws>\s+)
  | (?P<arrow>=>)
  | (?P<op><=|>=|<>|!=|=|<|>)
  | (?P<lp>\()|(?P<rp>\))|(?P<comma>,)
  | (?P<str>"(?:\\.|[^"\\])*")
  | (?P<flow>\$\$\{[SDI][^}]*\}\$\$)
  | (?P<special>\$\$(?:ROWINDEX|ROWID|ROWCOUNT)\$\$)
  | (?P<col>\$[^$]+\$)
  | (?P<num>[+-]?(?:\d+\.\d*|\.\d+|\d+)(?:[eE][+-]?\d+)?)
  | (?P<word>[A-Za-z_]+)
''', re.X)


def _tokens(s):
    out, i = [], 0
    while i < len(s):
        m = _TOK.match(s, i)
        if not m:
            raise SyntaxError(f"Rule Engine: cannot parse near: {s[i:i+20]!r}")
        i = m.end()
        k = m.lastgroup
        if k == "ws":
            continue
        v = m.group(k)
        if k == "word":
            u = v.upper()
            k = u if u in ("AND", "OR", "XOR", "NOT", "LIKE", "MATCHES", "IN", "MISSING", "TRUE", "FALSE") else "word"
        out.append((k, v))
    return out


def _unq(s):
    return bytes(s[1:-1], "utf-8").decode("unicode_escape") if "\\" in s else s[1:-1]


class _P:
    def __init__(self, toks):
        self.t, self.i = toks, 0

    def peek(self, k=None):
        if self.i < len(self.t):
            return self.t[self.i] if k is None or self.t[self.i][0] == k else None
        return None

    def take(self, k=None):
        tok = self.peek(k)
        if tok is None:
            raise SyntaxError(f"Rule Engine: expected {k} at token {self.i}: {self.t[self.i:self.i+3]}")
        self.i += 1
        return tok

    # expr := xor (OR xor)*
    def expr(self):
        node = self.xor()
        while self.peek("OR"):
            self.take()
            node = ("or", node, self.xor())
        return node

    def xor(self):
        node = self.andx()
        while self.peek("XOR"):
            self.take()
            node = ("xor", node, self.andx())
        return node

    def andx(self):
        node = self.unary()
        while self.peek("AND"):
            self.take()
            node = ("and", node, self.unary())
        return node

    def unary(self):
        if self.peek("NOT"):
            self.take()
            return ("not", self.unary())
        if self.peek("TRUE"):
            self.take()
            return ("const", True)
        if self.peek("FALSE"):
            self.take()
            return ("const", False)
        if self.peek("MISSING"):
            self.take()
            return ("missing", self.operand())
        if self.peek("lp"):
            save = self.i
            self.take()
            try:
                e = self.expr()
                self.take("rp")
                return e
            except SyntaxError:
                self.i = save
        left = self.operand()
        tok = self.peek()
        if tok is None:
            raise SyntaxError("Rule Engine: incomplete condition")
        if tok[0] == "op":
            self.take()
            return ("cmp", tok[1], left, self.operand())
        if tok[0] == "LIKE":
            self.take()
            return ("like", left, self.operand())
        if tok[0] == "MATCHES":
            self.take()
            return ("matches", left, self.operand())
        if tok[0] == "IN":
            self.take()
            self.take("lp")
            items = [self.operand()]
            while self.peek("comma"):
                self.take()
                items.append(self.operand())
            self.take("rp")
            return ("in", left, items)
        raise SyntaxError(f"Rule Engine: unexpected {tok}")

    def operand(self):
        k, v = self.take()
        if k == "str":
            return ("lit", _unq(v))
        if k == "num":
            return ("lit", float(v) if re.search(r"[.eE]", v) else int(v))
        if k == "col":
            return ("col", v[1:-1])
        if k == "special":
            return ("special", v.strip("$"))
        if k == "flow":
            return ("lit", None)
        if k in ("TRUE", "FALSE"):
            return ("lit", k == "TRUE")
        raise SyntaxError(f"Rule Engine: bad operand {v!r}")


def _val(o, row, ctx):
    if o[0] == "lit":
        return o[1]
    if o[0] == "col":
        if o[1] not in row:
            raise KeyError(f"Rule Engine: column {o[1]!r} not found")
        return row[o[1]]
    if o[0] == "special":
        return ctx[o[1]]


def _num(x):
    return isinstance(x, (int, float, np.integer, np.floating)) and not isinstance(x, bool)


def _ev(n, row, ctx):
    t = n[0]
    if t == "const":
        return n[1]
    if t == "not":
        return not _ev(n[1], row, ctx)
    if t == "and":
        return _ev(n[1], row, ctx) and _ev(n[2], row, ctx)
    if t == "or":
        return _ev(n[1], row, ctx) or _ev(n[2], row, ctx)
    if t == "xor":
        return bool(_ev(n[1], row, ctx)) != bool(_ev(n[2], row, ctx))
    if t == "missing":
        return _missing(_val(n[1], row, ctx))
    if t == "cmp":
        a, b = _val(n[2], row, ctx), _val(n[3], row, ctx)
        if _missing(a) or _missing(b):
            return False
        if _num(a) and _num(b):
            a, b = float(a), float(b)
        else:
            a, b = str(a), str(b)
        op = n[1]
        return {"=": a == b, "<>": a != b, "!=": a != b, "<": a < b, ">": a > b, "<=": a <= b, ">=": a >= b}[op]
    if t == "like":
        a, p = _val(n[1], row, ctx), _val(n[2], row, ctx)
        if _missing(a):
            return False
        rx = "^" + re.escape(str(p)).replace(r"\*", ".*").replace(r"\?", ".") + "$"
        return re.match(rx, str(a), re.S) is not None
    if t == "matches":
        a, p = _val(n[1], row, ctx), _val(n[2], row, ctx)
        return (not _missing(a)) and re.fullmatch(str(p), str(a)) is not None
    if t == "in":
        a = _val(n[1], row, ctx)
        if _missing(a):
            return False
        vals = [_val(x, row, ctx) for x in n[2]]
        return any((float(a) == float(v)) if _num(a) and _num(v) else str(a) == str(v) for v in vals)
    raise ValueError(t)


def parse_rules(lines):
    rules = []
    for ln in lines:
        s = (ln or "").strip()
        if not s or s.startswith("//"):
            continue
        toks = _tokens(s)
        idx = [i for i, t in enumerate(toks) if t[0] == "arrow"]
        if not idx:
            raise SyntaxError(f"Rule Engine: missing '=>' in rule: {s}")
        p = _P(toks[:idx[0]])
        cond = p.expr()
        if p.i != len(p.t):
            raise SyntaxError(f"Rule Engine: trailing tokens in: {s}")
        out = _P(toks[idx[0] + 1:]).operand()
        rules.append((cond, out, s))
    return rules


def apply_rules(df, lines):
    """Returns (values list, kind) where kind in String/Integer/Double/Boolean/column-type."""
    rules = parse_rules(lines)
    records = df.to_dict("records")
    rid = list(df.index)
    res = []
    for i, row in enumerate(records):
        ctx = {"ROWINDEX": i, "ROWID": rid[i], "ROWCOUNT": len(records)}
        v = None
        for cond, out, _ in rules:
            if _ev(cond, row, ctx):
                v = _val(out, row, ctx)
                break
        res.append(v)
    outs = [o for _, o, _ in rules]
    if outs and all(o[0] == "col" for o in outs) and len({o[1] for o in outs}) == 1 and outs[0][1] in df.columns:
        return pd.Series(res, index=df.index).astype(df[outs[0][1]].dtype, errors="ignore") if df[outs[0][1]].dtype != object else pd.Series(res, index=df.index, dtype=object)
    lits = [o[1] for o in outs if o[0] == "lit"]
    if lits and len(lits) == len(outs) and all(isinstance(x, bool) for x in lits):
        return pd.Series(res, index=df.index, dtype="boolean")
    if lits and len(lits) == len(outs) and all(_num(x) for x in lits):
        if all(isinstance(x, (int, np.integer)) for x in lits):
            return pd.Series(res, index=df.index, dtype="Int64")
        return pd.Series([np.nan if v is None else float(v) for v in res], index=df.index, dtype=float)
    return pd.Series([None if _missing(v) else (v if isinstance(v, str) else _jstr(v)) for v in res], index=df.index, dtype=object)


def _jstr(v):
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, float):
        return f"{int(v)}.0" if v == int(v) and abs(v) < 1e7 else repr(v)
    return str(v)


# ======================================================= String Manipulation
def _s(x):
    return None if _missing(x) else (x if isinstance(x, str) else _jstr(x.item() if hasattr(x, "item") else x))


def _java_repl(r):
    return re.sub(r"\$(\d+)", r"\\\1", r)


SM_FUNCS = {
    "join": lambda *a: None if any(v is None for v in a) else "".join(_s(v) for v in a),
    "joinSep": lambda sep, *a: _s(sep).join(_s(v) for v in a if v is not None),
    "upperCase": lambda s: None if s is None else _s(s).upper(),
    "lowerCase": lambda s: None if s is None else _s(s).lower(),
    "capitalize": lambda s, *c: None if s is None else re.sub(r"\b(\w)", lambda m: m.group(1).upper(), _s(s)),
    "substr": lambda s, start, length=None: None if s is None else (_s(s)[int(start):] if length is None else _s(s)[int(start):int(start) + int(length)]),
    "replace": lambda s, a, b, *mods: None if s is None else (re.sub(re.escape(a), b.replace("\\", "\\\\"), _s(s), flags=re.I) if mods and "i" in mods[0] else _s(s).replace(a, b)),
    "replaceChars": lambda s, chars, repl: None if s is None else "".join((repl[chars.index(c)] if chars.index(c) < len(repl) else "") if c in chars else c for c in _s(s)),
    "regexReplace": lambda s, rx, repl, *mods: None if s is None else re.sub(rx, _java_repl(repl), _s(s)),
    "regexMatcher": lambda s, rx: None if s is None else ("True" if re.fullmatch(rx, _s(s)) else "False"),
    "strip": lambda s, *a: None if s is None else _s(s).strip(),
    "stripStart": lambda s, *a: None if s is None else _s(s).lstrip(),
    "stripEnd": lambda s, *a: None if s is None else _s(s).rstrip(),
    "length": lambda s: None if s is None else len(_s(s)),
    "indexOf": lambda s, t, *a: None if s is None else _s(s).find(t),
    "lastIndexOf": lambda s, t: None if s is None else _s(s).rfind(t),
    "count": lambda s, t, *m: None if s is None else _s(s).count(t),
    "string": lambda x: _s(x),
    "toInt": lambda x: None if _missing(x) else int(float(x)),
    "toLong": lambda x: None if _missing(x) else int(float(x)),
    "toDouble": lambda x: None if _missing(x) else float(x),
    "toBoolean": lambda x: None if _missing(x) else str(x).lower() == "true",
    "toNull": lambda s: None if s is None or s == "" else s,
    "toEmpty": lambda s: "" if s is None else s,
    "padLeft": lambda s, n, c=" ": None if s is None else _s(s).rjust(int(n), c),
    "padRight": lambda s, n, c=" ": None if s is None else _s(s).ljust(int(n), c),
    "removeChars": lambda s, chars=None: None if s is None else "".join(c for c in _s(s) if c not in (chars or " ")),
    "removeDuplicates": lambda s: None if s is None else re.sub(r"\s+", " ", _s(s)),
    "reverse": lambda s: None if s is None else _s(s)[::-1],
    "compare": lambda a, b: (a > b) - (a < b),
    "removeDiacritic": lambda s: s,
    "md5Checksum": lambda s: s,
}


def _translate(expr, cols, prefix):
    out, i = [], 0
    while i < len(expr):
        c = expr[i]
        if c == '"':
            j = i + 1
            while j < len(expr) and expr[j] != '"':
                j += 2 if expr[j] == "\\" else 1
            lit = expr[i:j + 1]
            out.append(repr(bytes(lit[1:-1], "utf-8").decode("unicode_escape")))
            i = j + 1
        elif expr.startswith("$$ROWINDEX$$", i):
            out.append(f"{prefix}('#ROWINDEX')"); i += 12
        elif expr.startswith("$$ROWID$$", i):
            out.append(f"{prefix}('#ROWID')"); i += 9
        elif expr.startswith("$$ROWCOUNT$$", i):
            out.append(f"{prefix}('#ROWCOUNT')"); i += 12
        elif expr.startswith("$${", i):
            j = expr.index("}$$", i)
            out.append("None"); i = j + 3
        elif c == "$":
            j = expr.index("$", i + 1)
            name = expr[i + 1:j]
            cols.add(name)
            out.append(f"{prefix}({name!r})")
            i = j + 1
        else:
            out.append(c)
            i += 1
    return "".join(out)


def string_manipulation(df, expression, insert_missing_as_null=False, return_type="java.lang.String"):
    cols = set()
    code = _translate(expression.strip().rstrip(";"), cols, "__c")
    code = code.replace("&&", " and ").replace("||", " or ")
    for c in cols:
        if c not in df.columns:
            raise KeyError(f"String Manipulation: column {c!r} not found")
    comp = compile(code, "<string manipulation>", "eval")
    rec = df.to_dict("records")
    rid = list(df.index)
    res = []
    for i, row in enumerate(rec):
        special = {"#ROWINDEX": i, "#ROWID": rid[i], "#ROWCOUNT": len(rec)}
        if not insert_missing_as_null and any(_missing(row[c]) for c in cols):
            res.append(None)
            continue

        def __c(n, row=row, special=special):
            if n in special:
                return special[n]
            v = row[n]
            if _missing(v):
                return None
            return v.item() if hasattr(v, "item") else v
        try:
            res.append(eval(comp, {"__builtins__": {}}, dict(SM_FUNCS, __c=__c)))
        except Exception:
            res.append(None)
    rt = (return_type or "").split(".")[-1]
    if rt in ("Integer", "Long"):
        return pd.Series([None if _missing(v) else int(v) for v in res], index=df.index, dtype="Int64")
    if rt == "Double":
        return pd.Series([np.nan if _missing(v) else float(v) for v in res], index=df.index, dtype=float)
    if rt == "Boolean":
        return pd.Series(res, index=df.index, dtype="boolean")
    return pd.Series([None if _missing(v) else (v if isinstance(v, str) else _jstr(v)) for v in res], index=df.index, dtype=object)


# ============================================================ Math Formula
def _jround(x, n=None):
    x = np.asarray(x, dtype=float)
    if n is None:
        return np.floor(x + 0.5)
    f = 10.0 ** np.asarray(n)
    return np.floor(x * f + 0.5) / f


MF_FUNCS = {
    "abs": np.abs, "sqrt": np.sqrt, "exp": np.exp, "ln": np.log, "log": np.log10, "lg": np.log10, "ld": np.log2,
    "sin": np.sin, "cos": np.cos, "tan": np.tan, "asin": np.arcsin, "acos": np.arccos, "atan": np.arctan,
    "sinh": np.sinh, "cosh": np.cosh, "tanh": np.tanh, "floor": np.floor, "ceil": np.ceil,
    "round": _jround, "rint": np.rint, "pow": np.power, "signum": np.sign, "sgn": np.sign,
    "min": lambda *a: np.minimum.reduce([np.asarray(x, dtype=float) for x in a]),
    "max": lambda *a: np.maximum.reduce([np.asarray(x, dtype=float) for x in a]),
    "mod": np.mod, "if": lambda c, a, b: np.where(c, a, b), "isNaN": np.isnan,
    "pi": math.pi, "e": math.e, "PI": math.pi, "E": math.e,
}


def math_formula(df, expression, convert_to_int=False):
    cols = set()
    code = _translate(expression.strip().rstrip(";"), cols, "__c")
    agg = {}

    def colagg(m):
        fn, name = m.group(1), m.group(2)
        key = f"__agg{len(agg)}"
        s = pd.to_numeric(df[name], errors="coerce")
        agg[key] = {"COL_MEAN": s.mean(), "COL_MIN": s.min(), "COL_MAX": s.max(), "COL_SUM": s.sum(),
                    "COL_STDDEV": s.std(), "COL_VAR": s.var(), "COL_MEDIAN": s.median(), "COL_COUNT": s.count()}[fn]
        return key
    code = re.sub(r"(COL_[A-Z]+)\(__c\('([^']*)'\)\)", colagg, code)
    code = code.replace("^", "**").replace("&&", "&").replace("||", "|")
    code = re.sub(r"(?<![<>=!])=(?!=)", "==", code)
    n = len(df)
    env = dict(MF_FUNCS)
    env.update(agg)

    def __c(name):
        if name == "#ROWINDEX":
            return np.arange(n, dtype=float)
        if name == "#ROWCOUNT":
            return float(n)
        if name not in df.columns:
            raise KeyError(f"Math Formula: column {name!r} not found")
        return pd.to_numeric(df[name], errors="coerce").astype(float).to_numpy()
    env["__c"] = __c
    with np.errstate(all="ignore"):
        v = eval(code, {"__builtins__": {}}, env)
    v = np.broadcast_to(np.asarray(v, dtype=float), (n,)).copy()
    if convert_to_int:
        return pd.Series([None if np.isnan(x) else int(math.floor(x + 0.5)) for x in v], index=df.index, dtype="Int64")
    return pd.Series(v, index=df.index, dtype=float)
