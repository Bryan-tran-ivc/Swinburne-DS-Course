# Builds the two Kaggle notebooks + kernel-metadata.json from the training scripts.
import json, os

HERE = os.path.dirname(os.path.abspath(__file__))
USER = "huytran2509"

def md(s):
    return {"cell_type": "markdown", "metadata": {}, "source": s}

def code(s):
    return {"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [], "source": s}

SETUP = """import importlib, subprocess, sys
for pkg in ["peft", "bitsandbytes"]:
    try:
        importlib.import_module(pkg); print(pkg, "ok")
    except Exception as e:
        print(pkg, "missing -> pip install", e)
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", pkg], check=False)
import torch, transformers
print("torch", torch.__version__, "transformers", transformers.__version__, "gpus", torch.cuda.device_count())
!nvidia-smi --query-gpu=name,memory.total --format=csv
"""

TUNE = """# Average log-probs of every model run in this notebook, then tune per-class logit bias on the holdout.
import glob, numpy as np, pandas as pd
from scipy.special import log_softmax
from sklearn.metrics import f1_score, classification_report, confusion_matrix
from sklearn.model_selection import train_test_split
LABELS = ["BENIGN", "JAILBREAK", "PROMPT_INJECTION"]; L2I = {l: i for i, l in enumerate(LABELS)}
train = pd.read_csv(glob.glob("/kaggle/input/**/train.csv", recursive=True)[0])
test = pd.read_csv(glob.glob("/kaggle/input/**/test.csv", recursive=True)[0])
train["y"] = train.label.map(L2I)
_, va_df = train_test_split(train, test_size=0.1, stratify=train.label + "_" + train.language.astype(str), random_state=42)
yv = va_df.y.values
files = sorted(glob.glob("/kaggle/working/*_val_logits.npy"))
print(files)
assert files, "no logits produced - see training log above"
V = [log_softmax(np.load(f), 1) for f in files]
T = [log_softmax(np.load(f.replace("_val_", "_test_")), 1) for f in files]
for f, v in zip(files, V):
    print(f, "val macro-F1", round(f1_score(yv, v.argmax(1), average="macro"), 4))
vl, tl = np.mean(V, 0), np.mean(T, 0)
base = f1_score(yv, vl.argmax(1), average="macro")
grid = np.arange(-2.0, 2.01, 0.1)
S = np.array([[f1_score(yv, (vl + np.array([0, bj, bp])).argmax(1), average="macro") for bp in grid] for bj in grid])
# Smooth over a 3x3 window so we pick the middle of a plateau, not a lucky spike.
from scipy.ndimage import uniform_filter
i, j = np.unravel_index(uniform_filter(S, 3, mode="nearest").argmax(), S.shape)
bias = np.array([0, grid[i], grid[j]])
if S[i, j] - base < 0.003:
    bias = np.zeros(3)
print(f"ensemble val macro-F1 no-bias {base:.4f} | bias {bias} -> {f1_score(yv, (vl + bias).argmax(1), average='macro'):.4f}")
pv = (vl + bias).argmax(1)
print(classification_report(yv, pv, target_names=LABELS, digits=4)); print(confusion_matrix(yv, pv))
for lang, g in va_df.assign(p=pv).groupby("language"):
    print(f"{lang:>4} n={len(g):4d} macro-F1={f1_score(g.y, g.p, average='macro'):.4f}")
sub = pd.DataFrame({"id": test.id, "label": [LABELS[k] for k in (tl + bias).argmax(1)]})
sub.to_csv("/kaggle/working/submission.csv", index=False)
print(sub.label.value_counts(normalize=True).round(3))
"""

def write_kernel(folder, slug, title, intro, script_name, run_cell, model_source):
    script = open(os.path.join(HERE, folder, script_name)).read()
    cells = [md(intro), code(SETUP), code(f"%%writefile {script_name}\n" + script), code(run_cell), code(TUNE)]
    nb = {"cells": cells, "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
                                       "language_info": {"name": "python"}}, "nbformat": 4, "nbformat_minor": 4}
    json.dump(nb, open(os.path.join(HERE, folder, f"{slug}.ipynb"), "w"), indent=1)
    meta = {"id": f"{USER}/{slug}", "title": title, "code_file": f"{slug}.ipynb", "language": "python",
            "kernel_type": "notebook", "is_private": True, "enable_gpu": True, "enable_tpu": False,
            "enable_internet": True, "keywords": [], "dataset_sources": [], "kernel_sources": [],
            "competition_sources": ["rmit-hackathon-2026"], "model_sources": [model_source],
            "machine_shape": "NvidiaTeslaT4"}
    json.dump(meta, open(os.path.join(HERE, folder, "kernel-metadata.json"), "w"), indent=1)
    os.remove(os.path.join(HERE, folder, script_name)) if False else None

write_kernel(
    "mistral", "rmit-sgs-bunbohue367-c1-mistral7b", "RMIT_SGS_bunbohue367_C1_mistral7b",
    "# Challenge 1 — Mistral-7B QLoRA\n\nChosen model: **mistralai/Mistral-7B-Instruct-v0.3** (4-bit NF4 QLoRA, LoRA r=16 on all linear layers, "
    "sequence-classification head, 1 epoch, DDP over 2x T4). Holdout = 10% stratified by label+language (seed 42), "
    "used for per-class logit-bias tuning to maximise macro-F1.",
    "train_mistral.py",
    "!PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True torchrun --nproc_per_node=$(nvidia-smi -L | wc -l) train_mistral.py",
    "aisuko/mistral-7b-instruct-v0.3/Transformers/default/1")

RUN_REMBERT = """# Two RemBERT runs in parallel, one per GPU (seed 42 plain CE, seed 2025 sqrt class weights).
import subprocess, sys, os, time, torch
n = torch.cuda.device_count()
jobs = [("42", "s42", "0"), ("2025", "s2025cw", "1")][:max(1, n)]
procs = []
for g, (seed, tag, cw) in enumerate(jobs):
    env = dict(os.environ, CUDA_VISIBLE_DEVICES=str(g), PYTORCH_CUDA_ALLOC_CONF="expandable_segments:True")
    procs.append((tag, subprocess.Popen([sys.executable, "train_rembert.py", seed, tag, cw], env=env,
                                        stdout=open(f"log_{tag}.txt", "w"), stderr=subprocess.STDOUT)))
pos = {t: 0 for t, _ in procs}
while any(p.poll() is None for _, p in procs):
    time.sleep(45)
    for t, _ in procs:
        lines = open(f"log_{t}.txt").read().splitlines()
        for l in lines[pos[t]:]:
            if l.startswith("[") or "Error" in l or "error" in l:
                print(l, flush=True)
        pos[t] = len(lines)
for t, p in procs:
    print(t, "exit code", p.returncode)
    if p.returncode != 0:
        print("\\n".join(open(f"log_{t}.txt").read().splitlines()[-40:]))
"""

write_kernel(
    "rembert", "rmit-sgs-bunbohue367-c1-rembert", "RMIT_SGS_bunbohue367_C1_rembert",
    "# Challenge 1 — RemBERT\n\nChosen model: **google/rembert** (full fine-tune, batch size 8 x grad-accum 2, max_len 384 head+tail, "
    "lr 2e-5, 3 epochs, fp16 AMP). Two seeds trained in parallel on 2x T4 and averaged. Holdout = 10% stratified by "
    "label+language (seed 42), used for per-class logit-bias tuning.",
    "train_rembert.py", RUN_REMBERT, "aisuko/rembert/Transformers/default/1")
write_kernel(
    "mistral_s2", "rmit-sgs-bunbohue367-c1-mistral7b-s2", "RMIT_SGS_bunbohue367_C1_mistral7b_s2",
    "# Challenge 1 — Mistral-7B QLoRA (run 2)\n\nChosen model: **mistralai/Mistral-7B-Instruct-v0.3**. Same recipe as run 1 "
    "(4-bit NF4 QLoRA, LoRA r=16 on all linear layers, 1 epoch, DDP over 2x T4) with seed 7 and a zero-initialised "
    "classification head. Same 10% holdout (seed 42) so it can be ensembled with run 1 and RemBERT.",
    "train_mistral.py",
    "!PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True torchrun --nproc_per_node=$(nvidia-smi -L | wc -l) train_mistral.py",
    "aisuko/mistral-7b-instruct-v0.3/Transformers/default/1")
print("built")
