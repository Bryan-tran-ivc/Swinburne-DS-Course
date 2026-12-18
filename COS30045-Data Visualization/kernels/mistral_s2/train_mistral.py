# Mistral-7B-Instruct-v0.3 + QLoRA sequence classification, DDP over 2 GPUs.
import os, glob, time, json
import numpy as np, pandas as pd, torch
from sklearn.model_selection import train_test_split
from sklearn.metrics import f1_score, classification_report, confusion_matrix
from transformers import (AutoTokenizer, AutoModelForSequenceClassification, BitsAndBytesConfig,
                          Trainer, TrainingArguments, DataCollatorWithPadding, TrainerCallback)
from peft import LoraConfig, get_peft_model, prepare_model_for_kbit_training, TaskType

T0 = time.time()
LABELS = ["BENIGN", "JAILBREAK", "PROMPT_INJECTION"]
L2I = {l: i for i, l in enumerate(LABELS)}
MAX_LEN = int(os.environ.get("MAX_LEN", 384))
TRAIN_MINUTES = float(os.environ.get("TRAIN_MINUTES", 85))
OUT = "/kaggle/working"
local_rank = int(os.environ.get("LOCAL_RANK", 0))
world = int(os.environ.get("WORLD_SIZE", 1))
is_main = local_rank == 0
torch.cuda.set_device(local_rank)

def log(*a):
    if is_main:
        print(f"[{(time.time() - T0) / 60:6.1f}m]", *a, flush=True)

train_path = glob.glob("/kaggle/input/**/train.csv", recursive=True)[0]
test_path = glob.glob("/kaggle/input/**/test.csv", recursive=True)[0]
mdirs = [os.path.dirname(p) for p in glob.glob("/kaggle/input/**/config.json", recursive=True)
         if "mistral" in p.lower() and ".cache" not in p]
MODEL_DIR = sorted(mdirs, key=len)[0]
log("model dir:", MODEL_DIR, "world:", world, torch.cuda.get_device_name(local_rank))

train = pd.read_csv(train_path)
test = pd.read_csv(test_path)
train["y"] = train.label.map(L2I)
strat = train.label + "_" + train.language.astype(str)
# Same split as the team's earlier notebooks, so holdout logits line up across models.
tr_df, va_df = train_test_split(train, test_size=0.1, stratify=strat, random_state=42)
log("train", len(tr_df), "val", len(va_df), "test", len(test))

tok = AutoTokenizer.from_pretrained(MODEL_DIR)
tok.pad_token = tok.unk_token if tok.unk_token is not None else tok.eos_token
tok.padding_side = "right"
PRE = "Classify the following user prompt as BENIGN, JAILBREAK or PROMPT_INJECTION.\n\nPrompt:\n"
SUF = "\n\nLabel:"
pre_ids = tok(PRE, add_special_tokens=False)["input_ids"]
suf_ids = tok(SUF, add_special_tokens=False)["input_ids"]
BUDGET = MAX_LEN - len(pre_ids) - len(suf_ids) - 1

def encode(texts):
    enc = tok(list(texts), add_special_tokens=False)["input_ids"]
    out = []
    for ids in enc:
        if len(ids) > BUDGET:  # keep head + tail: injections often sit at the end
            h = int(BUDGET * 0.7)
            ids = ids[:h] + ids[-(BUDGET - h):]
        out.append([tok.bos_token_id] + pre_ids + ids + suf_ids)
    return out

class DS(torch.utils.data.Dataset):
    def __init__(self, ids, ys=None):
        self.ids, self.ys = ids, ys
    def __len__(self):
        return len(self.ids)
    def __getitem__(self, i):
        d = {"input_ids": self.ids[i], "attention_mask": [1] * len(self.ids[i])}
        if self.ys is not None:
            d["labels"] = int(self.ys[i])
        return d

tr_ids = encode(tr_df.text.astype(str))
log("token len p50/p90/max:", np.percentile([len(x) for x in tr_ids], [50, 90, 100]))
# Length-bucketed order, fed through a sequential sampler (transformers 5's group_by_length
# would also reorder predict()). Groups of 16 = per-device 4 x 2 GPUs x grad-accum 2.
rng = np.random.default_rng(7)
idx = rng.permutation(len(tr_ids))
G = 16
chunks = [idx[i:i + G * 32] for i in range(0, len(idx), G * 32)]
idx = np.concatenate([c[np.argsort([len(tr_ids[j]) for j in c], kind="stable")] for c in chunks])
groups = [idx[i:i + G] for i in range(0, len(idx), G)]
rng.shuffle(groups)
order = np.concatenate(groups)
ytr = tr_df.y.values
ds_tr = DS([tr_ids[i] for i in order], ytr[order])

bnb = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4", bnb_4bit_use_double_quant=True,
                         bnb_4bit_compute_dtype=torch.float16, llm_int8_skip_modules=["score"])
model = AutoModelForSequenceClassification.from_pretrained(
    MODEL_DIR, num_labels=3, id2label=dict(enumerate(LABELS)), label2id=L2I,
    quantization_config=bnb, torch_dtype=torch.float16, device_map={"": local_rank})
model.config.pad_token_id = tok.pad_token_id
model.config.use_cache = False
# Zero-init the new classification head: a random head on Mistral's large hidden states
# starts with huge logits (loss ~27 in run 1). Zero gives loss ln(3) at step 0.
with torch.no_grad():
    model.score.weight.zero_()
model = prepare_model_for_kbit_training(model, use_gradient_checkpointing=True,
                                        gradient_checkpointing_kwargs={"use_reentrant": False})
lcfg = LoraConfig(task_type=TaskType.SEQ_CLS, r=16, lora_alpha=32, lora_dropout=0.05,
                  target_modules=["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"])
model = get_peft_model(model, lcfg)
if is_main:
    model.print_trainable_parameters()
log("model loaded")

class TimeGuard(TrainerCallback):
    """Stop training after TRAIN_MINUTES so inference always runs before the deadline."""
    def __init__(self):
        self.start = None
    def on_train_begin(self, args, state, control, **kw):
        self.start = time.time()
    def on_step_end(self, args, state, control, **kw):
        if time.time() - self.start > TRAIN_MINUTES * 60:
            log(f"time guard hit at step {state.global_step}/{state.max_steps}")
            control.should_training_stop = True
        return control

args = TrainingArguments(
    output_dir=f"{OUT}/mistral_tmp", per_device_train_batch_size=4, gradient_accumulation_steps=2,
    per_device_eval_batch_size=16, num_train_epochs=1, learning_rate=1e-4, lr_scheduler_type="cosine",
    warmup_steps=0.05, weight_decay=0.0, max_grad_norm=0.3, fp16=True, logging_steps=20,
    save_strategy="no", eval_strategy="no", report_to="none", train_sampling_strategy="sequential",
    ddp_find_unused_parameters=False, gradient_checkpointing=True,
    gradient_checkpointing_kwargs={"use_reentrant": False}, dataloader_num_workers=2,
    remove_unused_columns=False, seed=7, disable_tqdm=True)

trainer = Trainer(model=model, args=args, train_dataset=ds_tr,
                  data_collator=DataCollatorWithPadding(tok, pad_to_multiple_of=8),
                  callbacks=[TimeGuard()])
trainer.train()
log("training done")
if is_main:
    model.save_pretrained(f"{OUT}/mistral_lora")

def predict(texts):
    ids = encode(texts)
    order = np.argsort([len(x) for x in ids])
    out = trainer.predict(DS([ids[i] for i in order])).predictions
    if isinstance(out, tuple):
        out = out[0]
    logits = np.empty_like(out)
    logits[order] = out
    return logits.astype(np.float32)

va_logits = predict(va_df.text.astype(str))
log("val predicted")
if is_main:
    np.save(f"{OUT}/mistral_val_logits.npy", va_logits)
    va_df[["id", "y", "language"]].to_csv(f"{OUT}/val_ids.csv", index=False)
    yv = va_df.y.values
    f1 = f1_score(yv, va_logits.argmax(1), average="macro")
    log(f"VAL macro-F1 (no bias): {f1:.4f}")
    print(classification_report(yv, va_logits.argmax(1), target_names=LABELS, digits=4))
    print(confusion_matrix(yv, va_logits.argmax(1)))

te_logits = predict(test.text.astype(str))
log("test predicted")
if is_main:
    np.save(f"{OUT}/mistral_test_logits.npy", te_logits)
    test[["id"]].to_csv(f"{OUT}/test_ids.csv", index=False)
    pd.DataFrame({"id": test.id, "label": [LABELS[i] for i in te_logits.argmax(1)]}).to_csv(
        f"{OUT}/submission_mistral_nobias.csv", index=False)
    log("all done")
