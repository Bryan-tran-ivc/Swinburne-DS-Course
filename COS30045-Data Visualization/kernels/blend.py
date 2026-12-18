# Blend Mistral + RemBERT holdout/test logits downloaded from Kaggle; write candidate submissions.
# Usage: python -I blend.py <workspace_dir>
import glob, os, sys
import numpy as np, pandas as pd
from scipy.special import log_softmax
from scipy.ndimage import uniform_filter
from sklearn.metrics import f1_score, classification_report, confusion_matrix
from sklearn.model_selection import train_test_split

W = sys.argv[1]
OUT = os.path.join(W, "outputs")
LABELS = ["BENIGN", "JAILBREAK", "PROMPT_INJECTION"]; L2I = {l: i for i, l in enumerate(LABELS)}
train = pd.read_csv(f"{W}/data/train.csv"); test = pd.read_csv(f"{W}/data/test.csv")
train["y"] = train.label.map(L2I)
_, va_df = train_test_split(train, test_size=0.1, stratify=train.label + "_" + train.language.astype(str), random_state=42)
yv = va_df.y.values

def load(pattern):
    fs = sorted(glob.glob(f"{OUT}/**/{pattern}", recursive=True))
    if not fs:
        return None, None, []
    V = [log_softmax(np.load(f, allow_pickle=False), 1) for f in fs]
    T = [log_softmax(np.load(f.replace("_val_", "_test_"), allow_pickle=False), 1) for f in fs]
    for f, v in zip(fs, V):
        print(f"  {os.path.basename(f):40s} val macro-F1 {f1_score(yv, v.argmax(1), average='macro'):.4f}")
    return np.mean(V, 0), np.mean(T, 0), fs

def tune_bias(vl):
    base = f1_score(yv, vl.argmax(1), average="macro")
    grid = np.arange(-2.0, 2.01, 0.1)
    S = np.array([[f1_score(yv, (vl + np.array([0, a, b])).argmax(1), average="macro") for b in grid] for a in grid])
    i, j = np.unravel_index(uniform_filter(S, 3, mode="nearest").argmax(), S.shape)
    bias = np.array([0, grid[i], grid[j]])
    if S[i, j] - base < 0.003:
        bias = np.zeros(3)
    return bias, base, f1_score(yv, (vl + bias).argmax(1), average="macro")

def write(name, tl, bias):
    sub = pd.DataFrame({"id": test.id, "label": [LABELS[k] for k in (tl + bias).argmax(1)]})
    assert len(sub) == 6000 and sub.id.is_unique and set(sub.id) == set(test.id) and sub.label.isin(LABELS).all()
    path = f"{W}/submissions/{name}.csv"; os.makedirs(os.path.dirname(path), exist_ok=True)
    sub.to_csv(path, index=False)
    print(f"  wrote {path}  dist {sub.label.value_counts(normalize=True).round(3).to_dict()}")

models = {}
print("Mistral:"); mv, mt, _ = load("mistral_val_logits.npy")
if mv is not None: models["mistral"] = (mv, mt)
print("RemBERT:"); rv, rt, _ = load("rembert_*_val_logits.npy")
if rv is not None: models["rembert"] = (rv, rt)

for name, (vl, tl) in models.items():
    bias, base, tuned = tune_bias(vl)
    print(f"{name}: val no-bias {base:.4f}  bias {bias.round(2)} -> {tuned:.4f}")
    write(f"sub_{name}", tl, bias)

if len(models) == 2:
    ws = np.round(np.arange(0, 1.001, 0.05), 2)
    f = [f1_score(yv, (w * mv + (1 - w) * rv).argmax(1), average="macro") for w in ws]
    fs = uniform_filter(np.array(f), 3, mode="nearest")
    w = ws[fs.argmax()]
    print("blend weight curve (w = Mistral share):", dict(zip(ws.tolist(), np.round(f, 4).tolist())))
    vl, tl = w * mv + (1 - w) * rv, w * mt + (1 - w) * rt
    bias, base, tuned = tune_bias(vl)
    print(f"ENSEMBLE w={w}: val no-bias {base:.4f}  bias {bias.round(2)} -> {tuned:.4f}")
    pv = (vl + bias).argmax(1)
    print(classification_report(yv, pv, target_names=LABELS, digits=4)); print(confusion_matrix(yv, pv))
    for lang, g in va_df.assign(p=pv).groupby("language"):
        print(f"  {lang:>3} n={len(g):4d} macro-F1={f1_score(g.y, g.p, average='macro'):.4f}")
    write("sub_ensemble", tl, bias)
