"""kwf.py - build a real KNIME workflow from node templates and execute it with the KNIME 5.12 engine.

    from kwf import KWF
    w = KWF()
    r  = w.node("CSV Reader", **{"settings/file_selection/path/path": "/home/claude/data/Iris.csv"})
    p  = w.node("Table Partitioner", method="Relative", samplingMethod="Random", fraction=0.8, random_seed=42)
    w.connect(r, 1, p, 1)
    res = w.run()                 # dict: "<label> port<n>" -> DataFrame ; res.status = node states
    w.export_knwf("quiz.knwf")    # open this in your own KNIME

Keys in **settings are paths inside the node's "model" config ("a/b/c").
Lists become KNIME string arrays. Use w.show("Node name") to print a template's model settings.
"""
import os, re, json, copy, shutil, subprocess, tempfile, zipfile, glob, csv, io
import xml.etree.ElementTree as ET
import pandas as pd

NS = "http://www.knime.org/2008/09/XMLConfig"
ET.register_namespace("", NS)
ET.register_namespace("xsi", "http://www.w3.org/2001/XMLSchema-instance")
_HERE = os.path.dirname(os.path.abspath(__file__))
TPL = os.environ.get("KWF_TEMPLATES", os.path.join(_HERE, "templates"))
RUN = os.environ.get("KWF_RUN", os.path.join(_HERE, "knime_run_mac.sh"))
INDEX = json.load(open(os.path.join(TPL, "index.json")))


def _q(tag):
    return f"{{{NS}}}{tag}"


def _find(elem, key):
    for c in elem:
        if c.get("key") == key:
            return c
    return None


def resolve_factory(name):
    if name in INDEX:
        return name
    hits = [f for f, v in INDEX.items() if f.split(".")[-1] == name or (v["name"] or "").lower() == name.lower()]
    if not hits:
        hits = [f for f, v in INDEX.items() if name.lower() in (v["name"] or "").lower() or name.lower() in f.lower()]
    if not hits:
        raise KeyError(f"No template for node {name!r}")
    hits.sort(key=lambda f: INDEX[f]["version"] or "", reverse=True)
    return hits[0]


def _entry(key, value, typ=None):
    e = ET.Element(_q("entry"))
    e.set("key", key)
    if value is None:
        e.set("type", typ or "xstring"); e.set("isnull", "true"); e.set("value", "")
        return e
    if typ is None:
        typ = "xboolean" if isinstance(value, bool) else "xint" if isinstance(value, int) else "xdouble" if isinstance(value, float) else "xstring"
    if typ == "xint" and isinstance(value, int) and not (-2**31 <= value < 2**31):
        typ = "xlong"
    v = ("true" if value else "false") if typ == "xboolean" else str(value)
    e.set("type", typ); e.set("value", v)
    return e


def _array(key, values):
    c = ET.Element(_q("config")); c.set("key", key)
    c.append(_entry("array-size", len(values), "xint"))
    for i, v in enumerate(values):
        c.append(_entry(str(i), v))
    return c


def set_path(model, path, value):
    parts = path.split("/")
    cur = model
    for p in parts[:-1]:
        nxt = _find(cur, p)
        if nxt is None:
            nxt = ET.SubElement(cur, _q("config")); nxt.set("key", p)
        cur = nxt
    k = parts[-1]
    old = _find(cur, k)
    if isinstance(value, (list, tuple)):
        new = _array(k, list(value))
    elif isinstance(value, ET.Element):
        new = value
    else:
        typ = None
        if old is not None and old.tag == _q("entry"):
            ot = old.get("type")
            if isinstance(value, bool):
                typ = "xboolean"
            elif isinstance(value, (int, float)) and ot in ("xint", "xlong", "xdouble", "xfloat", "xshort", "xbyte"):
                typ = ot if not (ot in ("xint", "xshort") and isinstance(value, float)) else "xdouble"
                if typ == "xint" and isinstance(value, int) and not (-2**31 <= value < 2**31):
                    typ = "xlong"
            elif ot == "xstring":
                typ = "xstring"; value = str(value)
            elif ot == "xchar":
                typ = "xchar"
        new = _entry(k, value, typ)
    if old is not None:
        idx = list(cur).index(old)
        cur.remove(old)
        cur.insert(idx, new)
    else:
        cur.append(new)


def delete_path(model, path):
    parts = path.split("/")
    cur = model
    for p in parts[:-1]:
        cur = _find(cur, p)
        if cur is None:
            return
    old = _find(cur, parts[-1])
    if old is not None:
        cur.remove(old)


def model_tree(elem, prefix=""):
    out = []
    for c in elem:
        k = c.get("key")
        if c.tag == _q("entry"):
            out.append(f"{prefix}{k} ({c.get('type')}) = {c.get('value')}")
        else:
            sub = model_tree(c, prefix + k + "/")
            out += sub if sub else [f"{prefix}{k}/ (empty config)"]
    return out


class _N:
    def __init__(self, nid, factory, label, root):
        self.id, self.factory, self.label, self.root = nid, factory, label, root
        self.model = _find(root, "model")
        self.folder = f"{label} (#{nid})"

    def __repr__(self):
        return f"<{self.folder}>"


class Result(dict):
    status = []

    def get_table(self, node, port=1):
        lab = node.label if isinstance(node, _N) else node
        nid = node.id if isinstance(node, _N) else None
        for k, v in self.items():
            if (nid is not None and re.search(rf"[:_]{nid} port{port}$", k)) or (nid is None and k.startswith(lab) and k.endswith(f"port{port}")):
                return v
        raise KeyError(f"no output {lab} port {port}; have {list(self)}")


class KWF:
    def __init__(self, name="Quiz_Workflow"):
        self.name = name
        self.nodes, self.conns = [], []

    @staticmethod
    def show(name, grep=None):
        f = resolve_factory(name)
        root = ET.parse(os.path.join(TPL, f + ".xml")).getroot()
        print(f"# {INDEX[f]['name']}  ({f})  template from {INDEX[f]['src']}")
        for l in model_tree(_find(root, "model")):
            if grep is None or re.search(grep, l, re.I):
                print("  " + l)

    def node(self, name, label=None, delete=(), **settings):
        f = resolve_factory(name)
        root = ET.parse(os.path.join(TPL, f + ".xml")).getroot()
        nid = len(self.nodes) + 1
        for k in ("state",):
            e = _find(root, k)
            if e is not None:
                e.set("value", "IDLE")
        for k in ("ports", "filestores", "internal_node_subsettings"):
            e = _find(root, k)
            if e is not None:
                for ch in list(e):
                    e.remove(ch)
        e = _find(root, "customDescription")
        if e is not None:
            root.remove(e)
        n = _N(nid, f, re.sub(r"[^A-Za-z0-9 _.()-]", "_", label or INDEX[f]["name"]), root)
        for d in delete:
            delete_path(n.model, d)
        for k, v in settings.items():
            set_path(n.model, k.replace("__", "/"), v)
        self.nodes.append(n)
        return n

    def set(self, node, **settings):
        for k, v in settings.items():
            set_path(node.model, k.replace("__", "/"), v)

    def connect(self, src, sport, dst, dport):
        self.conns.append((src.id, sport, dst.id, dport))

    # ------------------------------------------------------------- writing
    def save(self, wfdir):
        if os.path.exists(wfdir):
            shutil.rmtree(wfdir)
        os.makedirs(wfdir)
        root = ET.Element(_q("config")); root.set("key", "workflow.knime")
        root.append(_entry("created_by", "5.12.0.v202606180846"))
        root.append(_entry("created_by_nightly", False))
        root.append(_entry("version", "5.1.0"))
        root.append(_entry("name", None))
        root.append(_entry("state", "IDLE"))
        c = ET.SubElement(root, _q("config")); c.set("key", "workflow_credentials")
        c = ET.SubElement(root, _q("config")); c.set("key", "annotations")
        nodes = ET.SubElement(root, _q("config")); nodes.set("key", "nodes")
        for i, n in enumerate(self.nodes):
            nc = ET.SubElement(nodes, _q("config")); nc.set("key", f"node_{n.id}")
            nc.append(_entry("id", n.id))
            nc.append(_entry("node_settings_file", f"{n.folder}/settings.xml"))
            nc.append(_entry("node_is_meta", False))
            nc.append(_entry("node_type", "NativeNode"))
            nc.append(_entry("ui_classname", "org.knime.core.node.workflow.NodeUIInformation"))
            ui = ET.SubElement(nc, _q("config")); ui.set("key", "ui_settings")
            b = ET.SubElement(ui, _q("config")); b.set("key", "extrainfo.node.bounds")
            b.append(_entry("array-size", 4))
            for j, v in enumerate([40 + 160 * (i % 8), 60 + 140 * (i // 8), 75, 80]):
                b.append(_entry(str(j), v))
            os.makedirs(os.path.join(wfdir, n.folder))
            ET.ElementTree(n.root).write(os.path.join(wfdir, n.folder, "settings.xml"), encoding="UTF-8", xml_declaration=True)
        conns = ET.SubElement(root, _q("config")); conns.set("key", "connections")
        for i, (s, sp, d, dp) in enumerate(self.conns):
            cc = ET.SubElement(conns, _q("config")); cc.set("key", f"connection_{i}")
            for k, v in (("sourceID", s), ("destID", d), ("sourcePort", sp), ("destPort", dp)):
                cc.append(_entry(k, v))
            cc.append(_entry("ui_classname", "org.knime.core.node.workflow.ConnectionUIInformation"))
            ui = ET.SubElement(cc, _q("config")); ui.set("key", "ui_settings")
            ui.append(_entry("extrainfo.conn.bendpoints_size", 0))
        ET.ElementTree(root).write(os.path.join(wfdir, "workflow.knime"), encoding="UTF-8", xml_declaration=True)
        return wfdir

    def run(self, out=None, save_executed=None, verbose=True):
        tmp = tempfile.mkdtemp(prefix="kwf_")
        wfdir = self.save(os.path.join(tmp, self.name))
        return run_workflow_dir(wfdir, out or os.path.join(tmp, "out"), verbose=verbose, save_executed=save_executed)

    def export_knwf(self, path):
        tmp = tempfile.mkdtemp(prefix="kwfx_")
        wfdir = self.save(os.path.join(tmp, self.name))
        with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
            for f in glob.glob(wfdir + "/**", recursive=True):
                if os.path.isfile(f):
                    z.write(f, os.path.relpath(f, tmp))
        return path


def read_out_csv(path):
    with open(path, encoding="utf-8") as fh:
        rows = list(csv.reader(fh))
    hdr, types, data = rows[0], rows[1], rows[2:]
    df = pd.DataFrame([r[1:] for r in data], columns=hdr[1:], index=[r[0] for r in data])
    for c, t in zip(hdr[1:], types[1:]):
        if t.startswith("Number"):
            df[c] = pd.to_numeric(df[c].replace("?", None), errors="coerce")
        else:
            df[c] = df[c].replace("?", None)
    df.attrs["types"] = dict(zip(hdr[1:], types[1:]))
    return df


def run_workflow_dir(wfdir, out, verbose=True, save_executed=None):
    if os.path.exists(out):
        shutil.rmtree(out)
    args = [RUN, f"-workflow={wfdir}", f"-out={out}"]
    p = subprocess.run(args, capture_output=True, text=True, timeout=1200)
    res = Result()
    st = open(os.path.join(out, "status.txt")).read().splitlines() if os.path.exists(os.path.join(out, "status.txt")) else []
    res.status = st
    if verbose:
        for l in st:
            if l.startswith(("LOAD", "NODE-STATE", "EXECUTED")):
                print(l)
    if not st:
        print(p.stdout[-3000:])
    for f in sorted(glob.glob(os.path.join(out, "*.csv"))):
        res[os.path.basename(f)[:-4]] = read_out_csv(f)
    for f in sorted(glob.glob(os.path.join(out, "*.txt"))):
        if not f.endswith("status.txt"):
            res[os.path.basename(f)[:-4]] = open(f).read()
    return res


def run_knwf(path, data_map=None, out=None, verbose=True):
    """Run an existing .knwf/.zip/folder. data_map: {'old path substring or basename': 'new local path'}."""
    tmp = tempfile.mkdtemp(prefix="runk_")
    if os.path.isdir(path):
        shutil.copytree(path, os.path.join(tmp, "wf"))
    else:
        with zipfile.ZipFile(path) as z:
            z.extractall(os.path.join(tmp, "wf"))
    wfdir = os.path.dirname(sorted(glob.glob(os.path.join(tmp, "wf", "**", "workflow.knime"), recursive=True), key=len)[0])
    if data_map:
        for s in glob.glob(wfdir + "/**/settings.xml", recursive=True):
            txt = open(s, encoding="utf-8").read()
            new = txt
            for old, newp in data_map.items():
                new = re.sub(r'(value=")([^"]*' + re.escape(old) + r')(")', lambda m: m.group(1) + ("file:" + newp if m.group(2).startswith("file:") else newp) + m.group(3), new)
            if new != txt:
                open(s, "w", encoding="utf-8").write(new)
    return run_workflow_dir(wfdir, out or os.path.join(tmp, "out"), verbose=verbose)


# ----------------------------------------------------------- convenience nodes
def csv_reader(w, path, header=True, delimiter=",", label=None):
    return w.node("CSV Reader", label=label, delete=["table_spec_config_Internals"],
                  **{"settings/file_selection/path/path": path, "settings/file_selection/path/file_system_type": "LOCAL",
                     "settings/has_column_header": header, "settings/column_delimiter": delimiter,
                     "settings/row_delimiter": "%%00010"})


def partitioner(w, fraction=None, count=None, mode="Random", seed=None, class_column="", label=None):
    """mode: First (take from top) | Linear | Random | Stratified"""
    return w.node("Table Partitioner", label=label, method="Absolute" if count else "Relative",
                  samplingMethod=mode, fraction=float(fraction or 0.7), count=int(count or 100),
                  random_seed="" if seed is None else str(seed), class_column=class_column)
