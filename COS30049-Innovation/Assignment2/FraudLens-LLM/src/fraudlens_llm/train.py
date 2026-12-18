"""Two-GPU DDP LoRA fine-tuning for Kaggle T4; launch with torchrun."""
import argparse
import hashlib
import json
import math
import os
import random
import shutil
import time
from datetime import timedelta
from pathlib import Path

import numpy as np
import torch
import torch.distributed as dist
import torch.nn.functional as F
from torch.nn.parallel import DistributedDataParallel as DDP

from .data import batch, load_encoded
from .model import adapter_state, build_model, load_adapter


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def loss_for(model, rows, device):
    ids, labels = batch(rows)
    with torch.autocast(device_type="cuda", dtype=torch.float16, enabled=device.type == "cuda"):
        logits = model(ids.to(device))
        loss = F.cross_entropy(logits.reshape(-1, logits.size(-1)).float(),
                               labels.to(device).reshape(-1), ignore_index=-100)
    return loss


@torch.no_grad()
def evaluate(model, rows, device):
    model.eval()
    total, tokens = 0.0, 0
    for row in rows:
        ids, labels = batch([row])
        with torch.autocast(device_type="cuda", dtype=torch.float16, enabled=device.type == "cuda"):
            logits = model(ids.to(device))
            total += float(F.cross_entropy(logits.reshape(-1, logits.size(-1)).float(),
                                           labels.to(device).reshape(-1),
                                           ignore_index=-100, reduction="sum"))
        tokens += int((labels != -100).sum())
    model.train()
    return total/tokens if tokens else None


def rng_state():
    return dict(torch=torch.get_rng_state(), numpy=np.random.get_state(),
                python=random.getstate(),
                cuda=torch.cuda.get_rng_state_all() if torch.cuda.is_available() else None)


def restore_rng(state):
    torch.set_rng_state(state["torch"])
    np.random.set_state(state["numpy"])
    random.setstate(state["python"])
    if state["cuda"] is not None:
        torch.cuda.set_rng_state_all(state["cuda"])


def save_best(run_dir, model):
    temp = run_dir/"best_adapter.tmp"
    torch.save(adapter_state(model), temp)
    os.replace(temp, run_dir/"best_adapter.pt")


def save_checkpoint(run_dir, model, optimizer, scaler, step, epoch, cursor, meta, rank, world, best_loss):
    states = [None] * world
    dist.all_gather_object(states, rng_state())
    if rank == 0:
        payload = dict(adapter=adapter_state(model), optimizer=optimizer.state_dict(),
                       scaler=scaler.state_dict(), step=step, epoch=epoch, cursor=cursor,
                       meta=meta, rank_rng=states, best_loss=best_loss)
        temp = run_dir/"checkpoint.tmp"
        torch.save(payload, temp)
        os.replace(temp, run_dir/"checkpoint.pt")
    dist.barrier()


def main():
    session_started = time.monotonic()
    p = argparse.ArgumentParser()
    p.add_argument("--config", default="configs/kaggle_t4.json")
    p.add_argument("--data-dir", default="/kaggle/working/fraudlens_data")
    p.add_argument("--run-dir", default="/kaggle/working/fraudlens_run")
    p.add_argument("--max-steps", type=int)
    p.add_argument("--max-hours", type=float, help="Stop cleanly after this invocation's time budget and save progress")
    p.add_argument("--resume", action="store_true")
    p.add_argument("--ddp-smoke", action="store_true", help="offline two-process tiny-model training check")
    args = p.parse_args()
    if args.max_hours is not None and args.max_hours <= 0:
        raise ValueError("max-hours must be positive")
    rank = int(os.environ.get("RANK", "-1"))
    world = int(os.environ.get("WORLD_SIZE", "0"))
    local_rank = int(os.environ.get("LOCAL_RANK", "-1"))
    if world != 2 or rank < 0:
        raise RuntimeError("Run with torchrun --standalone --nproc_per_node=2 train.py ...")
    if not args.ddp_smoke and torch.cuda.device_count() != 2:
        raise RuntimeError("Training requires both Kaggle T4 GPUs visible")
    backend = "gloo" if args.ddp_smoke else "nccl"
    device = torch.device("cpu" if args.ddp_smoke else f"cuda:{local_rank}")
    if device.type == "cuda":
        torch.cuda.set_device(device)
        if torch.cuda.get_device_capability(device) != (7, 5):
            raise RuntimeError("This configuration targets T4 compute capability 7.5")
    # Long enough for one rank to download 6.4 GB and build XL while the other waits.
    dist.init_process_group(backend, timeout=timedelta(minutes=30))
    try:
        c = json.loads(Path(args.config).read_text())
        requested_base_revision = c["base_revision"]
        for name in ("batch_size", "gradient_accumulation", "epochs", "save_every", "eval_every"):
            if c[name] < 1:
                raise ValueError(f"{name} must be positive")
        if not 32 <= c["context_length"] <= 1024:
            raise ValueError("context_length must be 32..1024")
        if args.max_steps is not None and args.max_steps < 1:
            raise ValueError("max_steps must be positive")
        random.seed(c["seed"]+rank); np.random.seed(c["seed"]+rank)
        torch.manual_seed(c["seed"]+rank)
        if device.type == "cuda":
            torch.cuda.manual_seed_all(c["seed"]+rank)
        run_dir = Path(args.run_dir)
        run_dir.mkdir(parents=True, exist_ok=True)
        ckpt = run_dir/"checkpoint.pt"
        if args.resume and not ckpt.exists():
            raise FileNotFoundError(ckpt)
        if ckpt.exists() and not args.resume:
            raise FileExistsError("checkpoint exists; use --resume or a fresh run directory")
        state = torch.load(ckpt, map_location="cpu", weights_only=False) if args.resume else None
        if args.ddp_smoke:
            train = [([2+i%10, 3, 4, 5], [-100, 4, 5, 6]) for i in range(32)]
            dev, test = train[:2], train[2:4]
            test_fraudlens = test
            c["lora_rank"], c["lora_alpha"] = 2, 4
            data_hashes = {"smoke": "synthetic"}
            c["base_revision"] = "random-tiny"
        else:
            manifest = json.loads((Path(args.data_dir)/"manifest.json").read_text())
            for split, expected in manifest["sha256"].items():
                if sha(Path(args.data_dir)/f"{split}.json") != expected:
                    raise ValueError(f"{split} data hash mismatch")
            data_hashes = manifest["sha256"]
            train = load_encoded(args.data_dir, "train", c["context_length"])
            dev = load_encoded(args.data_dir, "dev", c["context_length"])
            test = load_encoded(args.data_dir, "test", c["context_length"])
            test_fraudlens = load_encoded(args.data_dir, "test", c["context_length"], source="fraudlens")
            if not train or not dev or not test:
                raise ValueError("empty encoded split")
            if state:
                c["base_revision"] = state["meta"]["resolved_config"]["base_revision"]
            else:
                resolved = [None]
                if rank == 0:
                    from huggingface_hub import HfApi
                    resolved[0] = HfApi().model_info(c["base_model"], revision=c["base_revision"]).sha
                dist.broadcast_object_list(resolved, src=0)
                c["base_revision"] = resolved[0]
        meta = dict(resolved_config=c, requested_base_revision=requested_base_revision,
                    data_sha256=data_hashes, world_size=world,
                    source="rasbt/LLMs-from-scratch fb009538a8875f481a10f3f1f7b93b9ee51a42e3")
        if state and state["meta"] != meta:
            raise ValueError("resume config/data/world-size mismatch")
        # Serialize XL loading so two processes do not simultaneously spike host RAM.
        model = None
        for turn in range(world):
            if rank == turn:
                model = build_model(c, tiny=args.ddp_smoke, device=device)
            dist.barrier()
        if state:
            model.load_state_dict(state["adapter"], strict=False)
        wrapped = DDP(model, device_ids=[local_rank] if device.type == "cuda" else None,
                      broadcast_buffers=False, find_unused_parameters=False)
        optimizer = torch.optim.AdamW((x for x in model.parameters() if x.requires_grad),
                                      lr=c["learning_rate"])
        scaler = torch.amp.GradScaler("cuda", enabled=device.type == "cuda")
        step = epoch = cursor = 0
        best_loss = math.inf
        if state:
            optimizer.load_state_dict(state["optimizer"])
            scaler.load_state_dict(state["scaler"])
            step, epoch, cursor = state["step"], state["epoch"], state["cursor"]
            best_loss = state["best_loss"]
            restore_rng(state["rank_rng"][rank])
        if device.type == "cuda":
            torch.cuda.reset_peak_memory_stats(device)
        start_step = step
        begin = time.monotonic()
        cap = args.max_steps
        time_budget_reached = False
        metrics_path = run_dir/"metrics.jsonl"
        log = metrics_path.open("a", encoding="utf-8") if rank == 0 else None
        try:
            while epoch < c["epochs"] and (cap is None or step < cap) and not time_budget_reached:
                order = list(range(len(train)))
                random.Random(c["seed"]+epoch).shuffle(order)
                usable = len(order) - len(order)%world
                # Drop at most one tail row so both ranks have equal batches.
                indices = order[:usable][rank::world]
                while cursor < len(indices) and (cap is None or step < cap) and not time_budget_reached:
                    optimizer.zero_grad(set_to_none=True)
                    micro_left = math.ceil((len(indices)-cursor)/c["batch_size"])
                    group = min(c["gradient_accumulation"], micro_left)
                    last_loss = None
                    for m in range(group):
                        selected = [train[indices[i]] for i in range(cursor, min(cursor+c["batch_size"], len(indices)))]
                        cursor += len(selected)
                        sync = m == group-1
                        # no_sync must enclose both forward and backward.
                        with wrapped.no_sync() if not sync else torch.enable_grad():
                            loss = loss_for(wrapped, selected, device)
                            if not torch.isfinite(loss):
                                raise FloatingPointError("nonfinite training loss")
                            scaler.scale(loss/group).backward()
                        last_loss = loss
                    scaler.unscale_(optimizer)
                    torch.nn.utils.clip_grad_norm_((x for x in model.parameters() if x.requires_grad), 1.0)
                    scaler.step(optimizer)
                    scaler.update()
                    step += 1
                    mean_loss = last_loss.detach().float().clone()
                    dist.all_reduce(mean_loss, op=dist.ReduceOp.SUM)
                    mean_loss /= world
                    # A falling scale means the scaler is skipping steps that step still counts.
                    record = dict(step=step, epoch=epoch, train_loss=float(mean_loss),
                                  grad_scale=scaler.get_scale(),
                                  elapsed_seconds=round(time.monotonic()-begin, 2))
                    stop = [bool(args.max_hours is not None and
                                 time.monotonic()-session_started >= args.max_hours*3600) if rank == 0 else None]
                    dist.broadcast_object_list(stop, src=0)
                    time_budget_reached = stop[0]
                    if step % c["eval_every"] == 0 and not time_budget_reached:
                        dist.barrier()
                        if rank == 0:
                            record["dev_loss"] = evaluate(model, dev, device)
                            if record["dev_loss"] < best_loss:
                                best_loss = record["dev_loss"]
                                save_best(run_dir, model)
                        dist.barrier()
                    if rank == 0:
                        log.write(json.dumps(record)+"\n")
                        log.flush()
                        print(json.dumps(record), flush=True)
                    if step % c["save_every"] == 0 or (cap and step >= cap) or time_budget_reached:
                        save_checkpoint(run_dir, model, optimizer, scaler, step, epoch, cursor, meta, rank, world, best_loss)
                if cursor >= len(indices):
                    epoch += 1
                    cursor = 0
            save_checkpoint(run_dir, model, optimizer, scaler, step, epoch, cursor, meta, rank, world, best_loss)
        finally:
            if log:
                log.close()
        peak_by_rank = [None] * world
        local_peak = round(torch.cuda.max_memory_allocated(device)/1024**3, 2) if device.type == "cuda" else None
        dist.all_gather_object(peak_by_rank, local_peak)
        dist.barrier()
        if rank == 0:
            torch.save(adapter_state(model), run_dir/"adapter.pt")
            final_dev = evaluate(model, dev, device) if not time_budget_reached else None
            if final_dev is not None and final_dev < best_loss:
                best_loss = final_dev
                save_best(run_dir, model)
            export = run_dir/"export"
            export.mkdir(exist_ok=True)
            # Export and test the best dev weights; a run with no dev check yet exports the last ones.
            best_path = run_dir/"best_adapter.pt"
            if best_path.exists():
                load_adapter(model, best_path)
            torch.save(adapter_state(model), export/"adapter.pt")
            (export/"model_config.json").write_text(json.dumps(c, indent=2))
            if not args.ddp_smoke:
                shutil.copy2(Path(args.data_dir)/"manifest.json", export/"data_manifest.json")
            (export/"PROVENANCE.txt").write_text(
                "Base: "+c["base_model"]+" @ "+c["base_revision"]+"\n"
                "Code: rasbt/LLMs-from-scratch @ fb009538a8875f481a10f3f1f7b93b9ee51a42e3 Apache-2.0\n"
                "Primary dataset: "+str(meta["data_sha256"])+"\n"
                "See prepared manifest for source revisions and Bitext CDLA-Sharing-1.0 attribution.\n")
            elapsed = time.monotonic()-begin
            final = dict(steps=step, elapsed_seconds=round(elapsed, 2),
                         completed=epoch >= c["epochs"],
                         stop_reason="completed" if epoch >= c["epochs"] else "time_budget" if time_budget_reached else "step_cap",
                         steps_per_second=round((step-start_step)/elapsed, 4),
                         peak_gpu_allocated_gb=max(peak_by_rank) if device.type == "cuda" else None,
                         peak_gpu_allocated_gb_by_rank=peak_by_rank,
                         dev_loss=final_dev,
                         best_dev_loss=best_loss if best_path.exists() else None,
                         test_loss=evaluate(model, test, device) if epoch >= c["epochs"] else None,
                         test_loss_fraudlens=evaluate(model, test_fraudlens, device) if epoch >= c["epochs"] else None,
                         test_note="Final test only after all epochs; do not tune on it.")
            (run_dir/"final.json").write_text(json.dumps(final, indent=2))
            print(json.dumps(final, indent=2), flush=True)
        dist.barrier()
    finally:
        dist.destroy_process_group()


if __name__ == "__main__":
    main()
