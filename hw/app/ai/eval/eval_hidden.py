#!/usr/bin/env python3
"""Phase `eval` (C2): every hidden_eval item once through NGINX (system c3), in ORDER, 4 at a time.

    python eval/eval_hidden.py --model baseline   # -> ~/hw/results/quality/baseline_predictions.jsonl
    python eval/eval_hidden.py --model trained    # -> ~/hw/results/quality/predictions.jsonl

temperature 0 · max_tokens 256 · logprobs top 1 · non-stream. One request per id, never retried; a
failure (non-200, 60 s timeout, unparsable JSON) is written with answer = null and its error.
Lines are appended as soon as each answer arrives (live, so the recorder hashes the growing file).
"""
from __future__ import annotations

import argparse
import asyncio
import json
import shutil
import sys
import time
from pathlib import Path

AI_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(AI_DIR))
from common import hw  # noqa: E402

DEFAULT_OUT = {"baseline": "baseline_predictions.jsonl", "trained": "predictions.jsonl"}


def prepare_out(path: Path, overwrite: bool) -> None:
    if path.exists() and path.stat().st_size > 0:
        if not overwrite:
            raise SystemExit(f"{path} exists; use --overwrite to move it to {hw.WORK}/old/ and start again")
        old = hw.WORK / "old" / time.strftime("%Y%m%dT%H%M%S")
        old.mkdir(parents=True, exist_ok=True)
        shutil.move(str(path), str(old / path.name))
    path.parent.mkdir(parents=True, exist_ok=True)


async def run_items(items: list[dict], model_key: str, url: str, key: str, out: Path, concurrency: int,
                    timeout_s: float, extra: callable = None, label: str = "") -> list[dict]:
    """items: [{"id", "text"}] in send order. Writes one JSON line per item as it completes."""
    import aiohttp
    from common.chat import chat_nonstream

    served = hw.SERVED[model_key]
    queue: asyncio.Queue = asyncio.Queue()
    for it in items:
        queue.put_nowait(it)
    done: list[dict] = []
    t0 = time.time()
    f = open(out, "a", encoding="utf-8")

    async def worker(session):
        while True:
            try:
                it = queue.get_nowait()
            except asyncio.QueueEmpty:
                return
            if it["text"] is None:
                now = hw.utc_ms()
                rec = {"request_id": None, "x_upstream": None, "t_send": now, "t_recv": now, "status": 0,
                       "raw": {"text": "", "logprobs": [], "completion_tokens": 0}, "answer": None,
                       "error": "missing_input_file"}
            else:
                rec = await chat_nonstream(session, url, key, served, it["text"], timeout_s)
            row = {"tag": hw.TAG, "id": it["id"], "model": model_key, "served_model": served,
                   "request_id": rec["request_id"], "x_upstream": rec["x_upstream"],
                   "t_send": rec["t_send"], "t_recv": rec["t_recv"], "status": rec["status"],
                   "raw": rec["raw"], "answer": rec["answer"]}
            if extra:
                row.update(extra(it))
            row["error"] = rec["error"]
            row["latency_ms"] = rec.get("latency_ms")
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
            f.flush()
            done.append(row)
            n = len(done)
            if n % 20 == 0 or n == len(items):
                errs = sum(1 for r in done if r["error"])
                print(f"{label}{model_key}: {n}/{len(items)} errors={errs} {time.time() - t0:.0f}s", flush=True)

    conn = aiohttp.TCPConnector(limit=0)
    try:
        async with aiohttp.ClientSession(connector=conn, timeout=aiohttp.ClientTimeout(total=None)) as session:
            await asyncio.gather(*(worker(session) for _ in range(concurrency)))
    finally:
        f.close()
    return done


def summarize(rows: list[dict]) -> dict:
    ups: dict = {}
    for r in rows:
        ups[r["x_upstream"]] = ups.get(r["x_upstream"], 0) + 1
    return {"n": len(rows), "errors": sum(1 for r in rows if r["error"]),
            "answer_null": sum(1 for r in rows if r["answer"] is None), "by_upstream": ups}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--model", choices=["baseline", "trained"], required=True)
    ap.add_argument("--hidden-dir", default=str(hw.HIDDEN_DIR))
    ap.add_argument("--out", default=None)
    ap.add_argument("--url", default=hw.NGINX_URL + "/v1/chat/completions")
    ap.add_argument("--key-file", default=str(hw.KEY_FILE))
    ap.add_argument("--concurrency", type=int, default=4)
    ap.add_argument("--timeout-s", type=float, default=60.0)
    ap.add_argument("--overwrite", action="store_true")
    a = ap.parse_args(argv)

    order, texts = hw.load_hidden(Path(a.hidden_dir).expanduser())
    man = {r["id"].strip(): (r.get("sha256") or "").strip().lower() for r in hw.read_manifest(Path(a.hidden_dir))}
    for i in order:
        p = Path(a.hidden_dir) / f"{i}.txt"
        if p.exists() and man.get(i) and hw.sha256_file(p) != man[i]:
            print(f"warning: sha256 of {p.name} differs from manifest.csv", flush=True)
    out = Path(a.out) if a.out else hw.RESULTS / "quality" / DEFAULT_OUT[a.model]
    prepare_out(out, a.overwrite)
    key = hw.read_api_key(Path(a.key_file))
    items = [{"id": i, "text": texts[i]} for i in order]
    print(f"{a.model} ({hw.SERVED[a.model]}): {len(items)} items in ORDER -> {out} via {a.url} "
          f"concurrency {a.concurrency}", flush=True)
    rows = asyncio.run(run_items(items, a.model, a.url, key, out, a.concurrency, a.timeout_s))
    s = summarize(rows)
    print(json.dumps(s, ensure_ascii=False), flush=True)
    assert len(rows) == len(order) and len({r["id"] for r in rows}) == len(order)
    return 0


if __name__ == "__main__":
    sys.exit(main())
