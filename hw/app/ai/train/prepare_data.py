#!/usr/bin/env python3
"""Phase `setup` (M1): download Bitext, build the split exactly as problem §2, write
~/hw/results/train/{split.json, DATA-CARD.md, prompt.md} and the JSONL files used by training/eval.

    split by row index i of split `train`: i%10 in 0..7 = train pool, 8 = val pool, 9 = FORBIDDEN
    train = sorted(random.Random(SEED).sample(train_pool, 8000))
    val   = sorted(random.Random(SEED).sample(val_pool, 800))      (a fresh Random(SEED))

K6 guard: if hidden_eval/ is present, refuse (exit 3) when any train/val text equals a hidden text
(whitespace-normalised, whole text) or its sha256 equals a manifest sha256. Case-only matches are warnings.
"""
from __future__ import annotations

import argparse
import json
import os
import random
import sys
import unicodedata
from collections import Counter
from pathlib import Path

AI_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(AI_DIR))
from common import hw, prompt as P  # noqa: E402

DATASET = "bitext/Bitext-customer-support-llm-chatbot-training-dataset"
N_ROWS = 26872
N_TRAIN, N_VAL = 8000, 800


def pools(n_rows: int) -> tuple[list[int], list[int], list[int]]:
    train_pool = [i for i in range(n_rows) if i % 10 <= 7]
    val_pool = [i for i in range(n_rows) if i % 10 == 8]
    forbidden = [i for i in range(n_rows) if i % 10 == 9]
    return train_pool, val_pool, forbidden


def make_split(n_rows: int, seed: int = hw.SEED, n_train: int = N_TRAIN, n_val: int = N_VAL):
    train_pool, val_pool, _ = pools(n_rows)
    train = sorted(random.Random(seed).sample(train_pool, n_train))
    val = sorted(random.Random(seed).sample(val_pool, n_val))
    return train, val


def norm_exact(s: str) -> str:
    return " ".join(unicodedata.normalize("NFC", s).split())


def k6_check(split_texts: dict[str, str], hidden_texts: dict[str, str], hidden_sha: dict[str, str]):
    """-> (exact matches [(split_id, hidden_id)], casefold-only warnings [(split_id, hidden_id)])."""
    exact_idx, fold_idx = {}, {}
    for hid, t in hidden_texts.items():
        if t is None:
            continue
        exact_idx.setdefault(norm_exact(t), hid)
        fold_idx.setdefault(norm_exact(t).casefold(), hid)
    sha_idx = {v: k for k, v in hidden_sha.items() if v}
    exact, warn = [], []
    for sid, t in split_texts.items():
        n = norm_exact(t)
        if n in exact_idx:
            exact.append((sid, exact_idx[n]))
        elif hw.sha256_text(t) in sha_idx:
            exact.append((sid, sha_idx[hw.sha256_text(t)]))
        elif n.casefold() in fold_idx:
            warn.append((sid, fold_idx[n.casefold()]))
    return exact, warn


def load_hidden_for_k6(hidden_dir: Path):
    if not (hidden_dir / "manifest.csv").exists():
        return None, None
    man = hw.read_manifest(hidden_dir)
    texts, shas = {}, {}
    for r in man:
        i = r["id"].strip()
        p = hidden_dir / f"{i}.txt"
        texts[i] = p.read_text(encoding="utf-8") if p.exists() else None
        shas[i] = (r.get("sha256") or "").strip().lower()
    return texts, shas


def write_jsonl(path: Path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def prompt_md() -> str:
    body = json.dumps(P.request_body(hw.LORA_NAME, "<customer text>", stream=True), ensure_ascii=False, indent=2)
    body = body.replace(json.dumps(P.SYSTEM_PROMPT, ensure_ascii=False), '"<SYSTEM_PROMPT>"')
    return f"""# SupportTriage · prompt (`{hw.TAG}`)

One system prompt, one message format, used unchanged by the Baseline (`{hw.BASE_MODEL}` without adapter),
the trained model (LoRA served as `{hw.LORA_NAME}`), training targets, validation/hidden evaluation,
the web Dispatcher and the serving benchmark (`loadgen`). Source: `hw/app/ai/common/prompt.py`.

- prompt sha256: `{P.PROMPT_SHA256}`
- decoding: `temperature = 0` · `max_tokens = {hw.MAX_TOKENS}` · `logprobs = true` · `top_logprobs = 1`
- served names: Baseline `{hw.BASE_MODEL}` · trained `{hw.LORA_NAME}` (same vLLM server, `--enable-lora`)
- expected output: ONE JSON object, keys in order `category`, `intent`, `reply`
  (training target: `reply` = first ≤ {P.REPLY_MAX_CHARS} characters of the dataset `response`)

## System prompt

```text
{P.SYSTEM_PROMPT}
```

## Messages

```json
[
  {{"role": "system", "content": "<SYSTEM_PROMPT>"}},
  {{"role": "user", "content": "<customer text, trimmed>"}}
]
```

## Request body (stream, as sent by the Dispatcher and loadgen; eval uses the same body with `"stream": false`)

```json
{body}
```

## Training target (assistant turn, loss only on these tokens + `<|im_end|>`)

```json
{P.target_json("REFUND", "track_refund", "I understand you want to track your refund ...")}
```

## answer (computed by the caller from the text + logprobs)

`{{"category": upper(trim), "intent": lower(trim), "conf_pct": floor(exp(sum logprob of the tokens that overlap the category value)) x 100, "reply_len": code points of trim(reply)}}` ·
text that is not one JSON object with string `category`/`intent`/`reply` → `answer = null`.
"""


def data_card(meta: dict, train_rows, val_rows, pool_sizes, k6) -> str:
    cats = list(P.CATEGORIES)
    ct, cv = Counter(r["category"] for r in train_rows), Counter(r["category"] for r in val_rows)
    it, iv = Counter(r["intent"] for r in train_rows), Counter(r["intent"] for r in val_rows)
    lines = [
        f"# SupportTriage · DATA-CARD (`{hw.TAG}`)", "",
        f"- **Dataset:** [`{DATASET}`](https://huggingface.co/datasets/{DATASET}) · split `train` · "
        f"revision `{meta.get('revision') or 'unknown'}`",
        f"- **License:** `{meta.get('license') or 'see dataset page'}` (read from the dataset card at download time)",
        f"- **Rows in split `train`:** {meta['n_rows']:,}",
        f"- **Pools by row index i:** i%10 in 0–7 train pool = {pool_sizes[0]:,} · i%10 = 8 validation pool = "
        f"{pool_sizes[1]:,} · i%10 = 9 forbidden = {pool_sizes[2]:,} (never read for training, checkpoint "
        f"selection or prompt design)",
        f"- **SEED:** `{hw.SEED}` = int(sha256(nonce)[:8], 16) · train = `sorted(random.Random(SEED).sample("
        f"train_pool, {N_TRAIN}))` · val = `sorted(random.Random(SEED).sample(val_pool, {N_VAL}))`",
        f"- **Target:** JSON `{{\"category\", \"intent\", \"reply\"}}` with `reply` = first ≤ "
        f"{P.REPLY_MAX_CHARS} characters of `response`; placeholders such as `{{{{Order Number}}}}` kept as is",
        f"- **K6 guard:** {k6}",
        f"- **split.json ids:** `id` = row index i as a string · `sha256` = sha256 of the UTF-8 `instruction` "
        f"after trimming", "",
        "## Rows per category", "",
        "| category | train | val | total |", "|---|---:|---:|---:|",
    ]
    for c in cats:
        lines.append(f"| `{c}` | {ct[c]} | {cv[c]} | {ct[c] + cv[c]} |")
    lines += [f"| **total** | **{len(train_rows)}** | **{len(val_rows)}** | **{len(train_rows) + len(val_rows)}** |",
              "", "## Rows per intent", "", "| category | intent | train | val |", "|---|---|---:|---:|"]
    for c in cats:
        for i in P.CATEGORIES[c]:
            lines.append(f"| `{c}` | `{i}` | {it[i]} | {iv[i]} |")
    lines += ["", "## Text lengths (code points, trimmed)", "",
              "| split | min | mean | max |", "|---|---:|---:|---:|"]
    for name, rows in (("train", train_rows), ("val", val_rows)):
        ls = [len(r["instruction"].strip()) for r in rows]
        lines.append(f"| {name} | {min(ls)} | {sum(ls) / len(ls):.1f} | {max(ls)} |")
    return "\n".join(lines) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--results-dir", default=str(hw.RESULTS / "train"))
    ap.add_argument("--data-dir", default=str(hw.DATA_DIR))
    ap.add_argument("--hidden-dir", default=str(hw.HIDDEN_DIR))
    ap.add_argument("--revision", default=None, help="dataset git revision (default: main)")
    ap.add_argument("--allow-size-mismatch", action="store_true")
    a = ap.parse_args(argv)

    from datasets import load_dataset   # heavy import only on the GPU box
    token = os.environ.get("HF_TOKEN") or None
    ds = load_dataset(DATASET, split="train", revision=a.revision, token=token)
    n = len(ds)
    if n != N_ROWS and not a.allow_size_mismatch:
        raise SystemExit(f"dataset has {n} rows, problem says {N_ROWS}: stop (or --allow-size-mismatch)")
    meta = {"n_rows": n, "revision": a.revision, "license": None}
    try:
        from huggingface_hub import HfApi
        info = HfApi().dataset_info(DATASET, revision=a.revision, token=token)
        meta["revision"] = info.sha
        card = info.card_data.to_dict() if info.card_data is not None else {}
        meta["license"] = card.get("license")
    except Exception as e:                                        # metadata only, never fatal
        print(f"warning: dataset_info failed: {e}", flush=True)

    train_idx, val_idx = make_split(n)
    cols = ds.select_columns(["instruction", "category", "intent", "response"])

    def rows(idx):
        out = []
        for i in idx:
            r = cols[i]
            reply = P.target_reply(r["response"])
            out.append({"id": str(i), "row": i, "instruction": r["instruction"], "category": r["category"],
                        "intent": r["intent"], "reply": reply,
                        "target": P.target_json(r["category"], r["intent"], reply)})
        return out

    train_rows, val_rows = rows(train_idx), rows(val_idx)
    bad = [r for r in train_rows + val_rows if r["category"] not in P.CATEGORY_SET or r["intent"] not in P.INTENTS]
    if bad:
        raise SystemExit(f"{len(bad)} rows have a category/intent outside the prompt list, e.g. {bad[0]}")
    assert all(int(r["id"]) % 10 != 9 for r in train_rows + val_rows)

    hidden_texts, hidden_sha = load_hidden_for_k6(Path(a.hidden_dir).expanduser())
    if hidden_texts is None:
        k6 = f"hidden_eval not found at {a.hidden_dir}: guard NOT run (run setup again after unzipping)"
        print("WARNING: " + k6, flush=True)
    else:
        split_texts = {f"{s}:{r['id']}": r["instruction"] for s, rs in (("train", train_rows), ("val", val_rows))
                       for r in rs}
        exact, warn = k6_check(split_texts, hidden_texts, hidden_sha)
        if exact:
            for sid, hid in exact[:20]:
                print(f"K6 EXACT MATCH split {sid} == hidden {hid}", flush=True)
            print(f"REFUSING: {len(exact)} train/val texts equal hidden_eval texts (K6). Nothing written.",
                  flush=True)
            return 3
        k6 = (f"PASS: 0 exact matches between {len(split_texts)} train/val texts and {len(hidden_texts)} "
              f"hidden_eval texts (whitespace-normalised whole text and sha256); case-only matches: {len(warn)}")
        for sid, hid in warn[:20]:
            print(f"K6 warning (case-only match) split {sid} ~ hidden {hid}", flush=True)
        print(k6, flush=True)

    res = Path(a.results_dir).expanduser()
    res.mkdir(parents=True, exist_ok=True)
    tp, vp, fb = pools(n)
    hw.write_json(res / "split.json", {
        "tag": hw.TAG, "seed": hw.SEED, "dataset": DATASET, "revision": meta["revision"], "n_rows": n,
        "rule": "train=sorted(Random(SEED).sample([i for i if i%10<=7], 8000)); "
                "val=sorted(Random(SEED).sample([i for i if i%10==8], 800)); i%10==9 never used",
        "train_indices": train_idx, "val_indices": val_idx,
        "train": [{"id": r["id"], "sha256": hw.sha256_text(r["instruction"])} for r in train_rows],
        "val": [{"id": r["id"], "sha256": hw.sha256_text(r["instruction"])} for r in val_rows],
    })
    (res / "DATA-CARD.md").write_text(data_card(meta, train_rows, val_rows, (len(tp), len(vp), len(fb)), k6),
                                      encoding="utf-8")
    (res / "prompt.md").write_text(prompt_md(), encoding="utf-8")
    data = Path(a.data_dir).expanduser()
    write_jsonl(data / "train.jsonl", train_rows)
    write_jsonl(data / "val.jsonl", val_rows)
    print(f"split.json: train={len(train_rows)} val={len(val_rows)} · data in {data} · prompt sha256 "
          f"{P.PROMPT_SHA256[:16]}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
