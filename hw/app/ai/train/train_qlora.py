#!/usr/bin/env python3
"""Phase `train` (M2): LoRA (bf16, default) or QLoRA (4-bit NF4, --method qlora) on Qwen3-4B-Instruct-2507.

Same arguments on 1 or 2 GPUs; only the launcher changes:
    python   train/train_qlora.py --phase-start $T0                                   # 1 GPU
    torchrun --standalone --nproc_per_node 2 train/train_qlora.py --phase-start $T0   # 2 GPUs (DDP)
The global batch is fixed (16): grad-accum = 16 / (per-device batch x processes), so 1 and 2 GPUs follow
the same optimizer steps and LR schedule; 2 GPUs only finish sooner.

Loss only on the assistant JSON (+ <|im_end|>); prompt tokens are -100. seed = SEED everywhere.
Logs: train-log.csv every optimizer step (flushed), val-log.csv after every epoch (val_loss on all 800
validation rows; val_metric = macro_f1_category of a greedy 24-token prefix on a fixed 200-row validation
subset). A wall-clock guard stops cleanly so that the last validation + packing end before --budget-min
(default 55) minutes after --phase-start. The best validated checkpoint (val_metric, then val_loss) becomes
~/hw/results/train/weights/adapter/ + adapter.tar.gz; train-config.json, model-card.json, curves.png.
"""
from __future__ import annotations

import argparse
import csv
import math
import os
import platform
import random
import shutil
import sys
import tarfile
import time
from contextlib import nullcontext
from pathlib import Path

AI_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(AI_DIR))
from common import hw, metrics, parse, prompt as P  # noqa: E402

T_PROCESS = time.time()
TRAIN_COLS = ["tag", "ts_utc", "step", "epoch", "train_loss", "lr", "gpu_mem_mb"]
VAL_COLS = ["tag", "ts_utc", "epoch", "step", "val_loss", "val_metric"]
LORA_TARGETS = ["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"]


def parse_args(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--model", default=hw.BASE_MODEL)
    p.add_argument("--method", choices=["lora", "qlora"], default="lora")
    p.add_argument("--data-dir", default=str(hw.DATA_DIR))
    p.add_argument("--results-dir", default=str(hw.RESULTS / "train"))
    p.add_argument("--work-dir", default=str(hw.WORK / "train"))
    p.add_argument("--epochs", type=int, default=2)
    p.add_argument("--max-steps", type=int, default=-1, help=">0: stop after this many optimizer steps (smoke)")
    p.add_argument("--global-batch-size", type=int, default=16)
    p.add_argument("--per-device-batch-size", type=int, default=8)
    p.add_argument("--learning-rate", type=float, default=2e-4)
    p.add_argument("--warmup-steps", type=int, default=20)
    p.add_argument("--min-lr-ratio", type=float, default=0.1)
    p.add_argument("--weight-decay", type=float, default=0.0)
    p.add_argument("--max-grad-norm", type=float, default=1.0)
    p.add_argument("--lora-r", type=int, default=16)
    p.add_argument("--lora-alpha", type=int, default=32)
    p.add_argument("--lora-dropout", type=float, default=0.05)
    p.add_argument("--max-len", type=int, default=1024)
    p.add_argument("--no-grad-ckpt", dest="grad_ckpt", action="store_false")
    p.add_argument("--eval-batch-size", type=int, default=16)
    p.add_argument("--val-loss-rows", type=int, default=0, help="0 = all validation rows")
    p.add_argument("--gen-subset", type=int, default=200)
    p.add_argument("--gen-batch-size", type=int, default=50)
    p.add_argument("--gen-max-new-tokens", type=int, default=24)
    p.add_argument("--phase-start", type=float, default=None, help="epoch seconds when PHASE became train")
    p.add_argument("--budget-min", type=float, default=55.0)
    p.add_argument("--finalize-reserve-s", type=float, default=150.0)
    p.add_argument("--seed", type=int, default=hw.SEED)
    p.add_argument("--print-every", type=int, default=10)
    a = p.parse_args(argv)
    if a.seed != hw.SEED:
        print(f"WARNING: --seed {a.seed} differs from SEED {hw.SEED} (K2 expects SEED)", flush=True)
    return a


# ------------------------------------------------------------------ pure helpers (unit-tested offline)
def grad_accum(global_bs: int, per_device: int, world: int) -> int:
    per_step = per_device * world
    if global_bs % per_step:
        raise SystemExit(f"global batch {global_bs} is not a multiple of {per_device} x {world}")
    return global_bs // per_step


def lr_factor(step: int, total: int, warmup: int, min_ratio: float) -> float:
    """Linear warm-up, then cosine from 1 to min_ratio. `step` = optimizer steps already taken."""
    if step < warmup:
        return (step + 1) / warmup
    span = max(1, total - warmup)
    prog = min(1.0, (step - warmup) / span)
    return min_ratio + (1 - min_ratio) * 0.5 * (1 + math.cos(math.pi * prog))


def build_example(tok, im_end_id: int, user_text: str, target: str, max_len: int) -> dict:
    """Prompt tokenised alone (exactly what vLLM sees) + target tokens + <|im_end|>; labels -100 on the prompt."""
    prompt_text = tok.apply_chat_template(P.build_messages(user_text), tokenize=False, add_generation_prompt=True)
    p_ids = list(tok(prompt_text, add_special_tokens=False)["input_ids"])
    c_ids = list(tok(target, add_special_tokens=False)["input_ids"]) + [im_end_id]
    ids, labels = p_ids + c_ids, [-100] * len(p_ids) + c_ids
    return {"input_ids": ids[:max_len], "labels": labels[:max_len], "prompt_ids": p_ids}


def gen_subset_indices(n_val: int, k: int, seed: int) -> list[int]:
    return sorted(random.Random(seed).sample(range(n_val), min(k, n_val)))


def select_best(results: list[dict]) -> dict | None:
    """Highest val_metric, then lowest val_loss, then earliest step; rows without a metric rank last."""
    if not results:
        return None
    return sorted(results, key=lambda e: (e["val_metric"] is None, -(e["val_metric"] or 0.0),
                                          e["val_loss"] if e["val_loss"] is not None else float("inf"),
                                          e["step"]))[0]


class TimeGuard:
    def __init__(self, phase_start: float, budget_s: float, reserve_s: float, val_est_s: float = 150.0):
        self.deadline = phase_start + budget_s
        self.reserve_s = reserve_s
        self.val_est_s = val_est_s
        self.step_s = 0.0

    def note_step(self, seconds: float):
        self.step_s = seconds if self.step_s == 0 else 0.9 * self.step_s + 0.1 * seconds

    def note_validation(self, seconds: float):
        self.val_est_s = max(seconds, 30.0)

    def left(self, now: float | None = None) -> float:
        return self.deadline - (now if now is not None else time.time())

    def must_stop(self, now: float | None = None) -> bool:
        """True when one more step would eat into the time needed for a final validation + packing."""
        return self.left(now) < self.val_est_s * 1.2 + self.reserve_s + 2 * self.step_s


class CsvLog:
    def __init__(self, path: Path, cols: list[str]):
        self.f = open(path, "w", newline="", encoding="utf-8")
        self.w = csv.writer(self.f)
        self.w.writerow(cols)
        self.f.flush()

    def row(self, values: list):
        self.w.writerow(values)
        self.f.flush()
        os.fsync(self.f.fileno())

    def close(self):
        self.f.close()


def tar_dir(src: Path, dst: Path, arcname: str = "adapter"):
    with tarfile.open(dst, "w:gz") as t:
        for f in sorted(src.rglob("*")):
            if f.is_file():
                t.add(f, arcname=f"{arcname}/{f.relative_to(src).as_posix()}")


def plot_curves(path: Path, train_rows: list[tuple], results: list[dict], best: dict | None, title: str):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(9, 4.8))
    if train_rows:
        ax.plot([r[0] for r in train_rows], [r[1] for r in train_rows], color="#9db4d6", lw=0.8,
                label="train loss (per optimizer step)")
    vl = [e for e in results if e["val_loss"] is not None]
    if vl:
        ax.plot([e["step"] for e in vl], [e["val_loss"] for e in vl], "o-", color="#d1495b", lw=2,
                label="val loss (all validation rows)")
    ax.set_xlabel("optimizer step")
    ax.set_ylabel("cross-entropy (assistant tokens)")
    ax.grid(alpha=0.3)
    ax2 = ax.twinx()
    vm = [e for e in results if e["val_metric"] is not None]
    if vm:
        ax2.plot([e["step"] for e in vm], [e["val_metric"] for e in vm], "s--", color="#2a9d8f",
                 label="val macro_f1_category (fixed subset)")
    ax2.set_ylim(0, 1.02)
    ax2.set_ylabel("macro F1 (category)")
    if best is not None:
        ax.axvline(best["step"], color="black", ls=":", lw=1)
        ax.text(best["step"], ax.get_ylim()[1], f" selected step {best['step']}", va="top", fontsize=8)
    h1, l1 = ax.get_legend_handles_labels()
    h2, l2 = ax2.get_legend_handles_labels()
    ax.legend(h1 + h2, l1 + l2, loc="center right", fontsize=8)
    ax.set_title(title)
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)


# ------------------------------------------------------------------ GPU part
def main(argv=None) -> int:
    a = parse_args(argv)
    import torch
    import torch.distributed as dist
    import transformers
    from peft import LoraConfig, get_peft_model
    from torch.utils.data import DataLoader, DistributedSampler
    from transformers import AutoModelForCausalLM, AutoTokenizer

    world = int(os.environ.get("WORLD_SIZE", "1"))
    rank = int(os.environ.get("RANK", "0"))
    local_rank = int(os.environ.get("LOCAL_RANK", "0"))
    ddp = world > 1
    if not torch.cuda.is_available():
        raise SystemExit("CUDA is not available")
    torch.cuda.set_device(local_rank)
    device = torch.device("cuda", local_rank)
    if ddp:
        from datetime import timedelta
        dist.init_process_group("nccl", timeout=timedelta(minutes=30))
    is_main = rank == 0

    def log(msg):
        if is_main:
            print(f"[{hw.utc_ms()}] {msg}", flush=True)

    random.seed(a.seed)
    torch.manual_seed(a.seed)
    torch.cuda.manual_seed_all(a.seed)
    try:
        import numpy as np
        np.random.seed(a.seed)
    except ImportError:
        pass
    transformers.set_seed(a.seed)

    phase_start = a.phase_start if a.phase_start else T_PROCESS
    guard = TimeGuard(phase_start, a.budget_min * 60, a.finalize_reserve_s)
    accum = grad_accum(a.global_batch_size, a.per_device_batch_size, world)
    res_dir, work_dir = Path(a.results_dir).expanduser(), Path(a.work_dir).expanduser()
    ckpt_root = work_dir / "ckpt"

    # ---- outputs: start clean (an older attempt moves to work/old/<ts>, outside results/)
    if is_main:
        res_dir.mkdir(parents=True, exist_ok=True)
        old = hw.WORK / "old" / time.strftime("%Y%m%dT%H%M%S")
        for name in ["train-log.csv", "val-log.csv", "train-config.json", "model-card.json", "curves.png",
                     "weights"]:
            if (res_dir / name).exists():
                old.mkdir(parents=True, exist_ok=True)
                shutil.move(str(res_dir / name), str(old / name))
        if ckpt_root.exists():
            shutil.rmtree(ckpt_root)
        ckpt_root.mkdir(parents=True, exist_ok=True)
    if ddp:
        dist.barrier()

    # ---- data
    tok = AutoTokenizer.from_pretrained(a.model)
    im_end = tok.convert_tokens_to_ids("<|im_end|>")
    pad_id = tok.pad_token_id if tok.pad_token_id is not None else im_end
    train_rows = hw.read_jsonl(Path(a.data_dir).expanduser() / "train.jsonl")
    val_rows = hw.read_jsonl(Path(a.data_dir).expanduser() / "val.jsonl")
    train_ex = [build_example(tok, im_end, r["instruction"], r["target"], a.max_len) for r in train_rows]
    val_ex = [build_example(tok, im_end, r["instruction"], r["target"], a.max_len) for r in val_rows]
    val_loss_ex = val_ex[:a.val_loss_rows] if a.val_loss_rows > 0 else val_ex
    gen_idx = gen_subset_indices(len(val_rows), a.gen_subset, a.seed)
    lens = [len(e["input_ids"]) for e in train_ex]
    log(f"world={world} per_device={a.per_device_batch_size} accum={accum} global={a.global_batch_size} "
        f"train={len(train_ex)} val={len(val_loss_ex)} gen_subset={len(gen_idx)} "
        f"len mean={sum(lens) / len(lens):.0f} max={max(lens)} prompt_sha={P.PROMPT_SHA256[:12]}")

    def collate(batch):
        n = max(len(b["input_ids"]) for b in batch)
        ids = torch.full((len(batch), n), pad_id, dtype=torch.long)
        lab = torch.full((len(batch), n), -100, dtype=torch.long)
        att = torch.zeros((len(batch), n), dtype=torch.long)
        for k, b in enumerate(batch):
            L = len(b["input_ids"])
            ids[k, :L] = torch.tensor(b["input_ids"])
            lab[k, :L] = torch.tensor(b["labels"])
            att[k, :L] = 1
        return {"input_ids": ids, "labels": lab, "attention_mask": att}

    sampler = DistributedSampler(train_ex, num_replicas=world, rank=rank, shuffle=True, seed=a.seed,
                                 drop_last=False)
    loader = DataLoader(train_ex, batch_size=a.per_device_batch_size, sampler=sampler, collate_fn=collate,
                        num_workers=0)
    steps_per_epoch = math.ceil(len(loader) / accum)
    total_steps = steps_per_epoch * a.epochs
    if a.max_steps > 0:
        total_steps = min(total_steps, a.max_steps)

    # ---- model
    major = int(transformers.__version__.split(".")[0])
    kw = {("dtype" if major >= 5 else "torch_dtype"): torch.bfloat16, "attn_implementation": "sdpa"}
    if a.method == "qlora":
        from peft import prepare_model_for_kbit_training
        from transformers import BitsAndBytesConfig
        kw["quantization_config"] = BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4",
                                                       bnb_4bit_use_double_quant=True,
                                                       bnb_4bit_compute_dtype=torch.bfloat16)
        kw["device_map"] = {"": local_rank}
        model = AutoModelForCausalLM.from_pretrained(a.model, **kw)
        model = prepare_model_for_kbit_training(model, use_gradient_checkpointing=a.grad_ckpt,
                                                gradient_checkpointing_kwargs={"use_reentrant": False})
    else:
        model = AutoModelForCausalLM.from_pretrained(a.model, **kw).to(device)
        if a.grad_ckpt:
            model.gradient_checkpointing_enable(gradient_checkpointing_kwargs={"use_reentrant": False})
    model.config.use_cache = False
    lcfg = LoraConfig(r=a.lora_r, lora_alpha=a.lora_alpha, lora_dropout=a.lora_dropout, bias="none",
                      task_type="CAUSAL_LM", target_modules=LORA_TARGETS)
    model = get_peft_model(model, lcfg)
    if a.grad_ckpt and hasattr(model, "enable_input_require_grads"):
        model.enable_input_require_grads()
    if is_main:
        model.print_trainable_parameters()
    params = [p for p in model.parameters() if p.requires_grad]
    opt = torch.optim.AdamW(params, lr=a.learning_rate, weight_decay=a.weight_decay, betas=(0.9, 0.999))
    sched = torch.optim.lr_scheduler.LambdaLR(
        opt, lambda s: lr_factor(s, total_steps, a.warmup_steps, a.min_lr_ratio))
    net = torch.nn.parallel.DistributedDataParallel(model, device_ids=[local_rank]) if ddp else model
    core = net.module if ddp else net

    gpu_names = [torch.cuda.get_device_name(i) for i in range(torch.cuda.device_count())]
    config = {
        "tag": hw.TAG, "nonce": hw.NONCE, "base_model": a.model, "method": a.method, "seed": a.seed,
        "epochs": a.epochs, "batch_size": a.global_batch_size, "learning_rate": a.learning_rate,
        "lora_rank": a.lora_r, "gpus": world, "selected_checkpoint": None,
        "lora_alpha": a.lora_alpha, "lora_dropout": a.lora_dropout, "lora_target_modules": LORA_TARGETS,
        "per_device_batch_size": a.per_device_batch_size, "gradient_accumulation_steps": accum,
        "steps_per_epoch": steps_per_epoch, "total_steps_planned": total_steps,
        "warmup_steps": a.warmup_steps, "lr_scheduler": f"linear warm-up + cosine to {a.min_lr_ratio} x lr",
        "optimizer": "AdamW", "weight_decay": a.weight_decay, "max_grad_norm": a.max_grad_norm,
        "precision": "bf16 base + fp32 LoRA" if a.method == "lora" else "4-bit NF4 base + LoRA",
        "gradient_checkpointing": a.grad_ckpt, "max_len": a.max_len,
        "loss": "cross-entropy on assistant JSON tokens + <|im_end|> only",
        "train_rows": len(train_ex), "val_rows": len(val_rows), "val_loss_rows": len(val_loss_ex),
        "val_metric": (f"macro_f1_category (problem §6) of the category read from a greedy "
                       f"{a.gen_max_new_tokens}-token generation on a fixed {len(gen_idx)}-row validation subset "
                       f"(sorted(Random(SEED).sample(range(800), {len(gen_idx)}))); unreadable = wrong"),
        "checkpoint_selection": "best val_metric, then lowest val_loss (validation rows only)",
        "served_model_name": hw.LORA_NAME, "prompt_sha256": P.PROMPT_SHA256,
        "gpu_names": gpu_names[:world] if world > 1 else gpu_names[local_rank:local_rank + 1],
        "time_budget": {"phase_start_utc": hw.utc_ms(phase_start), "budget_min": a.budget_min,
                        "finalize_reserve_s": a.finalize_reserve_s},
        "versions": {"python": platform.python_version(), "torch": torch.__version__,
                     "transformers": transformers.__version__, "peft": __import__("peft").__version__},
        "args": vars(a),
    }
    if is_main:
        hw.write_json(res_dir / "train-config.json", config)
        tlog = CsvLog(res_dir / "train-log.csv", TRAIN_COLS)
        vlog = CsvLog(res_dir / "val-log.csv", VAL_COLS)

    results: list[dict] = []
    train_hist: list[tuple] = []

    @torch.no_grad()
    def run_validation(step: int, epoch_f: float) -> dict:
        t0 = time.time()
        core.train(False)
        out = {"step": step, "epoch": round(epoch_f, 4), "val_loss": None, "val_metric": None}
        try:
            tot, ntok = 0.0, 0
            for i in range(0, len(val_loss_ex), a.eval_batch_size):
                b = collate(val_loss_ex[i:i + a.eval_batch_size])
                b = {k: v.to(device) for k, v in b.items()}
                with torch.autocast("cuda", dtype=torch.bfloat16):
                    o = core(**b)
                n = int((b["labels"][:, 1:] != -100).sum())
                tot += float(o.loss.float()) * n
                ntok += n
            out["val_loss"] = round(tot / max(ntok, 1), 6)
        except Exception as e:                                 # never let the metric kill the run
            log(f"val loss failed: {type(e).__name__}: {e}")
        try:
            truths, preds = [], []
            for i in range(0, len(gen_idx), a.gen_batch_size):
                part = gen_idx[i:i + a.gen_batch_size]
                chunk = [val_ex[j] for j in part]
                n = max(len(c["prompt_ids"]) for c in chunk)
                ids = torch.full((len(chunk), n), pad_id, dtype=torch.long)
                att = torch.zeros((len(chunk), n), dtype=torch.long)
                for k, c in enumerate(chunk):                  # left padding for generation
                    L = len(c["prompt_ids"])
                    ids[k, n - L:] = torch.tensor(c["prompt_ids"])
                    att[k, n - L:] = 1
                with torch.autocast("cuda", dtype=torch.bfloat16):
                    gen = core.generate(input_ids=ids.to(device), attention_mask=att.to(device),
                                        max_new_tokens=a.gen_max_new_tokens, do_sample=False, num_beams=1,
                                        use_cache=True, pad_token_id=pad_id, eos_token_id=[im_end])
                texts = tok.batch_decode(gen[:, n:], skip_special_tokens=True)
                preds += [parse.category_from_prefix(t) for t in texts]
                truths += [val_rows[j]["category"] for j in part]
            out["val_metric"] = round(float(metrics.macro_f1_parts(truths, preds)[0]), 4)
        except Exception as e:
            log(f"val metric failed: {type(e).__name__}: {e}")
        core.train(True)
        out["seconds"] = round(time.time() - t0, 1)
        out["ts_utc"] = hw.utc_ms()
        return out

    # ---- train
    log(f"start training: {total_steps} steps planned, {guard.left():.0f}s left in the phase budget")
    torch.cuda.reset_peak_memory_stats(device)
    t_train0 = time.time()
    step, stop_reason, stopped_mid_epoch, mb = 0, "completed", False, 0
    net.train()
    for epoch in range(a.epochs):
        sampler.set_epoch(epoch)
        n_mb = len(loader)
        acc_loss, acc_n, t_step0 = 0.0, 0, time.time()
        for mb, batch in enumerate(loader):
            group_start = (mb // accum) * accum
            group_size = min(accum, n_mb - group_start)
            last_in_group = mb == group_start + group_size - 1
            batch = {k: v.to(device, non_blocking=True) for k, v in batch.items()}
            sync = nullcontext() if (not ddp or last_in_group) else net.no_sync()
            with sync:
                with torch.autocast("cuda", dtype=torch.bfloat16):
                    loss = net(**batch).loss
                (loss / group_size).backward()
            acc_loss += float(loss.detach().float())
            acc_n += 1
            if not last_in_group:
                continue
            torch.nn.utils.clip_grad_norm_(params, a.max_grad_norm)
            lr_now = opt.param_groups[0]["lr"]
            opt.step()
            sched.step()
            opt.zero_grad(set_to_none=True)
            step += 1
            guard.note_step(time.time() - t_step0)
            loss_t = torch.tensor([acc_loss / acc_n], device=device)
            stop_t = torch.tensor([1.0 if guard.must_stop() else 0.0], device=device)
            if ddp:
                dist.all_reduce(loss_t, op=dist.ReduceOp.SUM)
                loss_t /= world
                dist.all_reduce(stop_t, op=dist.ReduceOp.MAX)
            step_loss, want_stop = float(loss_t.item()), stop_t.item() > 0
            if is_main:
                mem = torch.cuda.max_memory_reserved(device) / 2 ** 20
                ep = round(epoch + (mb + 1) / n_mb, 4)
                tlog.row([hw.TAG, hw.utc_ms(), step, ep, round(step_loss, 6), f"{lr_now:.6e}", round(mem, 1)])
                train_hist.append((step, step_loss))
                if step % a.print_every == 0 or step == 1:
                    log(f"step {step}/{total_steps} ep {ep:.3f} loss {step_loss:.4f} lr {lr_now:.2e} "
                        f"mem {mem:.0f}MB step {guard.step_s:.2f}s left {guard.left():.0f}s")
            acc_loss, acc_n, t_step0 = 0.0, 0, time.time()
            if want_stop or (a.max_steps > 0 and step >= a.max_steps):
                stop_reason = "time_guard" if want_stop else "max_steps"
                stopped_mid_epoch = mb != n_mb - 1
                break
        # ---- validation (rank 0) at the end of every epoch, or where training stopped
        if is_main:
            res = run_validation(step, epoch + (1.0 if not stopped_mid_epoch else (mb + 1) / n_mb))
            guard.note_validation(res["seconds"])
            ckpt = ckpt_root / f"checkpoint-{step}"
            core.save_pretrained(str(ckpt))
            res["dir"] = str(ckpt)
            results.append(res)
            vlog.row([hw.TAG, res["ts_utc"], res["epoch"], res["step"],
                      "" if res["val_loss"] is None else res["val_loss"],
                      "" if res["val_metric"] is None else res["val_metric"]])
            log(f"validation epoch {res['epoch']} step {step}: val_loss {res['val_loss']} "
                f"val_metric {res['val_metric']} ({res['seconds']}s)")
        flag = torch.tensor([1.0 if (is_main and guard.must_stop()) else 0.0], device=device)
        if ddp:
            dist.all_reduce(flag, op=dist.ReduceOp.MAX)
            dist.barrier()
        if flag.item() > 0 and stop_reason == "completed" and epoch < a.epochs - 1:
            stop_reason = "time_guard"
        if stop_reason != "completed":
            break
    train_seconds = round(time.time() - t_train0, 1)

    # ---- pack (rank 0)
    if is_main:
        tlog.close()
        vlog.close()
        best = select_best(results)
        weights = res_dir / "weights"
        adapter = weights / "adapter"
        if adapter.exists():
            shutil.rmtree(adapter)
        weights.mkdir(parents=True, exist_ok=True)
        shutil.copytree(best["dir"], adapter)
        tar_path = weights / "adapter.tar.gz"
        tar_dir(adapter, tar_path)
        sha, size = hw.sha256_file(tar_path), tar_path.stat().st_size
        config.update({
            "selected_checkpoint": f"checkpoint-{best['step']}",
            "outcome": {"stop_reason": stop_reason, "global_step": step,
                        "epochs_done": round(step / steps_per_epoch, 4), "train_seconds": train_seconds,
                        "elapsed_since_phase_start_s": round(time.time() - phase_start, 1),
                        "peak_mem_mb": round(torch.cuda.max_memory_reserved(device) / 2 ** 20, 1),
                        "best_step": best["step"], "best_epoch": best["epoch"],
                        "best_val_loss": best["val_loss"], "best_val_metric": best["val_metric"]},
        })
        hw.write_json(res_dir / "train-config.json", config)
        hw.write_json(res_dir / "model-card.json", {
            "tag": hw.TAG, "base_model": a.model, "train_seconds": train_seconds, "best_epoch": best["epoch"],
            "files": [{"name": "adapter.tar.gz", "sha256": sha, "bytes": size}],
            "created_utc": hw.utc_ms(), "seed": a.seed, "method": a.method,
            "served_model_name": hw.LORA_NAME, "selected_checkpoint": f"checkpoint-{best['step']}",
            "lora": {"r": a.lora_r, "alpha": a.lora_alpha, "dropout": a.lora_dropout,
                     "target_modules": LORA_TARGETS},
            "dataset": "bitext/Bitext-customer-support-llm-chatbot-training-dataset (train 8000 / val 800)",
            "prompt_sha256": P.PROMPT_SHA256,
            "validations": [{k: r[k] for k in ("step", "epoch", "val_loss", "val_metric", "ts_utc")}
                            for r in results],
            "adapter_files": sorted(p.name for p in adapter.iterdir()),
            "serve": f"vllm serve {a.model} --enable-lora --max-lora-rank {a.lora_r} "
                     f"--lora-modules {hw.LORA_NAME}=<weights/adapter>",
        })
        try:
            plot_curves(res_dir / "curves.png", train_hist, results, best,
                        f"{hw.TAG} · {a.method} r={a.lora_r} · Qwen3-4B-Instruct-2507 · {world} GPU")
        except Exception as e:
            log(f"curves.png failed: {e}")
        log(f"DONE stop={stop_reason} steps={step} selected=checkpoint-{best['step']} "
            f"(val_metric {best['val_metric']}, val_loss {best['val_loss']}) adapter.tar.gz {size} B sha256 {sha}")
    if ddp:
        dist.barrier()
        dist.destroy_process_group()
    return 0


if __name__ == "__main__":
    sys.exit(main())
