#!/usr/bin/env python3
"""Phase `eval` (M3): the 800 validation rows through NGINX for Baseline and the trained adapter.

    python eval/eval_val.py            # -> ~/hw/results/train/val_predictions.jsonl (both models, with truth)
    python eval/score_val.py           # metrics for COMPARE.md

Same request as eval_hidden.py (prompt, temperature 0, max_tokens 256, logprobs); id = dataset row index
as in split.json; truth = the dataset label in answer format. Validation rows only (never i%10 == 9).
"""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

AI_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(AI_DIR))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import hw  # noqa: E402
from eval_hidden import prepare_out, run_items, summarize  # noqa: E402


def truth_of(row: dict) -> dict:
    return {"category": row["category"], "intent": row["intent"], "conf_pct": 100,
            "reply_len": len(row["reply"].strip())}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--val", default=str(hw.DATA_DIR / "val.jsonl"))
    ap.add_argument("--models", default="baseline,trained")
    ap.add_argument("--out", default=str(hw.RESULTS / "train" / "val_predictions.jsonl"))
    ap.add_argument("--url", default=hw.NGINX_URL + "/v1/chat/completions")
    ap.add_argument("--key-file", default=str(hw.KEY_FILE))
    ap.add_argument("--concurrency", type=int, default=16)
    ap.add_argument("--timeout-s", type=float, default=60.0)
    ap.add_argument("--limit", type=int, default=0, help="first N rows only (rehearsal)")
    ap.add_argument("--overwrite", action="store_true")
    a = ap.parse_args(argv)

    rows = hw.read_jsonl(Path(a.val).expanduser())
    if a.limit:
        rows = rows[:a.limit]
    assert all(int(r["id"]) % 10 == 8 for r in rows), "validation rows must come from the i%10==8 pool"
    out = Path(a.out).expanduser()
    prepare_out(out, a.overwrite)
    key = hw.read_api_key(Path(a.key_file))
    by_id = {r["id"]: r for r in rows}
    items = [{"id": r["id"], "text": r["instruction"].strip()} for r in rows]
    for model in [m.strip() for m in a.models.split(",") if m.strip()]:
        print(f"validation {model}: {len(items)} rows -> {out}", flush=True)
        done = asyncio.run(run_items(items, model, a.url, key, out, a.concurrency, a.timeout_s,
                                     extra=lambda it: {"truth": truth_of(by_id[it["id"]])}, label="val "))
        print(json.dumps({"model": model, **summarize(done)}, ensure_ascii=False), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
