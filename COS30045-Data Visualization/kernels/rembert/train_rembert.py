# google/rembert full fine-tune, one process per GPU. Usage: python train_rembert.py SEED TAG CLASS_WEIGHTS(0/1)
import os, sys, glob, time, random
import numpy as np, pandas as pd, torch
from sklearn.model_selection import train_test_split
from sklearn.metrics import f1_score
from transformers import AutoTokenizer, AutoModelForSequenceClassification, get_linear_schedule_with_warmup

SEED, TAG, USE_CW = int(sys.argv[1]), sys.argv[2], sys.argv[3] == "1"
MAX_LEN, BS, ACC, LR, EPOCHS, WARM = 384, 8, 2, 2e-5, 3, 0.1
TIME_LIMIT_MIN = float(os.environ.get("TIME_LIMIT_MIN", 95))
OUT = "/kaggle/working"
LABELS = ["BENIGN", "JAILBREAK", "PROMPT_INJECTION"]
L2I = {l: i for i, l in enumerate(LABELS)}
T0 = time.time()

def log(*a):
    print(f"[{TAG} {(time.time() - T0) / 60:6.1f}m]", *a, flush=True)

random.seed(SEED); np.random.seed(SEED); torch.manual_seed(SEED); torch.cuda.manual_seed_all(SEED)
device = "cuda"
train_path = glob.glob("/kaggle/input/**/train.csv", recursive=True)[0]
test_path = glob.glob("/kaggle/input/**/test.csv", recursive=True)[0]
mdirs = [os.path.dirname(p) for p in glob.glob("/kaggle/input/**/config.json", recursive=True)
         if "rembert" in p.lower() and ".cache" not in p]
MODEL_DIR = sorted(mdirs, key=len)[0]
log("model dir:", MODEL_DIR, torch.cuda.get_device_name(0))

train = pd.read_csv(train_path)
test = pd.read_csv(test_path)
train["y"] = train.label.map(L2I)
strat = train.label + "_" + train.language.astype(str)
tr_df, va_df = train_test_split(train, test_size=0.1, stratify=strat, random_state=42)

tok = AutoTokenizer.from_pretrained(MODEL_DIR)
BUDGET = MAX_LEN - 2

def encode(texts):
    enc = tok(list(texts), add_special_tokens=False)["input_ids"]
    out = []
    for ids in enc:
        if len(ids) > BUDGET:  # head + tail truncation
            h = int(BUDGET * 0.7)
            ids = ids[:h] + ids[-(BUDGET - h):]
        out.append([tok.cls_token_id] + ids + [tok.sep_token_id])
    return out

def batches(ids, ys, bs, shuffle):
    idx = np.arange(len(ids))
    if shuffle:  # bucket by length inside random chunks to cut padding
        np.random.shuffle(idx)
        chunks = [idx[i:i + bs * 50] for i in range(0, len(idx), bs * 50)]
        idx = np.concatenate([c[np.argsort([len(ids[j]) for j in c])] for c in chunks])
        bl = [idx[i:i + bs] for i in range(0, len(idx), bs)]
        random.shuffle(bl)
    else:
        idx = idx[np.argsort([len(ids[j]) for j in idx])]
        bl = [idx[i:i + bs] for i in range(0, len(idx), bs)]
    for b in bl:
        L = max(len(ids[j]) for j in b)
        x = np.full((len(b), L), tok.pad_token_id, dtype=np.int64)
        m = np.zeros((len(b), L), dtype=np.int64)
        for r, j in enumerate(b):
            x[r, :len(ids[j])] = ids[j]; m[r, :len(ids[j])] = 1
        yield b, torch.from_numpy(x), torch.from_numpy(m), (torch.tensor(ys[b]) if ys is not None else None)

tr_ids, va_ids = encode(tr_df.text.astype(str)), encode(va_df.text.astype(str))
te_ids = encode(test.text.astype(str))
ytr, yva = tr_df.y.values, va_df.y.values
log("tokenized; len p50/p90:", np.percentile([len(x) for x in tr_ids], [50, 90]))

model = AutoModelForSequenceClassification.from_pretrained(
    MODEL_DIR, num_labels=3, id2label=dict(enumerate(LABELS)), label2id=L2I).to(device)
# Freeze the big input word-embedding matrix (250k x 256) to save memory.
for n, p in model.named_parameters():
    if "word_embeddings" in n:
        p.requires_grad = False
# Weights + Adam state already take ~8GB; checkpoint activations so batch 8 x 384 fits a 15GB T4.
try:
    model.gradient_checkpointing_enable(gradient_checkpointing_kwargs={"use_reentrant": False})
    log("gradient checkpointing on")
except Exception as e:
    log("gradient checkpointing unavailable:", e)
    BS, ACC = 4, 4

if USE_CW:
    freq = np.bincount(ytr, minlength=3) / len(ytr)
    w = torch.tensor((1 / freq) ** 0.5, dtype=torch.float, device=device); w = w / w.mean()
else:
    w = None
loss_fn = torch.nn.CrossEntropyLoss(weight=w)
params = [p for p in model.parameters() if p.requires_grad]
nd = ["bias", "LayerNorm.weight", "layer_norm.weight"]
groups = [{"params": [p for n, p in model.named_parameters() if p.requires_grad and not any(k in n for k in nd)], "weight_decay": 0.01},
          {"params": [p for n, p in model.named_parameters() if p.requires_grad and any(k in n for k in nd)], "weight_decay": 0.0}]
opt = torch.optim.AdamW(groups, lr=LR)
steps_per_epoch = (len(tr_ids) + BS - 1) // BS
total = (steps_per_epoch // ACC) * EPOCHS
sched = get_linear_schedule_with_warmup(opt, int(WARM * total), total)
scaler = torch.amp.GradScaler("cuda")

@torch.no_grad()
def predict(ids):
    model.eval()
    out = np.zeros((len(ids), 3), dtype=np.float32)
    for b, x, m, _ in batches(ids, None, 32, False):
        with torch.autocast("cuda", dtype=torch.float16):
            out[b] = model(input_ids=x.to(device), attention_mask=m.to(device)).logits.float().cpu().numpy()
    return out

best_f1, best_ep = -1, -1
for ep in range(EPOCHS):
    model.train(); t0 = time.time(); run, nan_steps = 0.0, 0
    opt.zero_grad(set_to_none=True)
    for step, (b, x, m, y) in enumerate(batches(tr_ids, ytr, BS, True)):
        with torch.autocast("cuda", dtype=torch.float16):
            logits = model(input_ids=x.to(device), attention_mask=m.to(device)).logits
        loss = loss_fn(logits.float(), y.to(device))
        if not torch.isfinite(loss):
            nan_steps += 1; opt.zero_grad(set_to_none=True); continue
        scaler.scale(loss / ACC).backward()
        if (step + 1) % ACC == 0:
            scaler.unscale_(opt)
            torch.nn.utils.clip_grad_norm_(params, 1.0)
            scaler.step(opt); scaler.update(); sched.step()
            opt.zero_grad(set_to_none=True)
        run += loss.item()
        if step % 300 == 0:
            log(f"ep{ep} step{step}/{steps_per_epoch} loss {run / (step + 1):.4f} nan={nan_steps}")
    va_logits = predict(va_ids)
    f1 = f1_score(yva, va_logits.argmax(1), average="macro")
    log(f"epoch {ep}: VAL macro-F1 {f1:.4f} ({time.time() - t0:.0f}s, nan={nan_steps})")
    if f1 > best_f1:
        best_f1, best_ep = f1, ep
        np.save(f"{OUT}/rembert_{TAG}_val_logits.npy", va_logits)
        np.save(f"{OUT}/rembert_{TAG}_test_logits.npy", predict(te_ids))
        log("saved best logits")
    elapsed = (time.time() - T0) / 60
    if ep < EPOCHS - 1 and elapsed + (time.time() - t0) / 60 * 1.1 > TIME_LIMIT_MIN:
        log("time limit: stopping early"); break
log(f"done. best epoch {best_ep} VAL macro-F1 {best_f1:.4f}")
