#!/usr/bin/env python3
"""Phase `load` (C3): closed-loop streaming load through NGINX for one serving config.

    python loadgen/loadgen.py --config c1        # after `serve/cluster.sh c1`
    python loadgen/loadgen.py --config c2        # after `serve/cluster.sh c2`
    python loadgen/loadgen.py --config c3        # after `serve/cluster.sh c3`
    python loadgen/summary.py                    # -> summary.json

Levels N = 1,2,4,8,16,32,64,128,256,512 in order; each level = warm-up 10 s + measure 60 s; stop after
2 levels in a row miss the SLO. User u sends request j with ORDER[(u + j) % len(ORDER)] as soon as the
previous answer ended (think time 0). Body = the real system prompt + the hidden text, stream true,
temperature 0, max_tokens 256, stream_options.include_usage, logprobs top 1 (same as the Dispatcher).
Requests stop being sent at level_start + 70 s; the ones still open are read to the end (60 s timeout to
the last chunk), so counted requests that finish after the window keep their real result.
Every request (warm-up and errors included) is appended to ~/hw/results/serving/loadgen_raw.jsonl as it ends.
Users are spread over several processes so that the load generator is not the bottleneck.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import math
import multiprocessing as mp
import os
import queue as queue_mod
import sys
import threading
import time
from pathlib import Path

AI_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(AI_DIR))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import hw, prompt as P  # noqa: E402
import summary as S  # noqa: E402

LEVELS = [1, 2, 4, 8, 16, 32, 64, 128, 256, 512]


def row_of(r: dict, cfg: dict, user: int, item_id: str) -> dict:
    return {"tag": hw.TAG, "config": cfg["config"], "n": cfg["n"], "run": cfg["run"], "user": user,
            "item_id": item_id, "level_start": cfg["level_start"], "request_id": r["request_id"],
            "x_upstream": r["x_upstream"], "status": r["status"], "t_start": hw.utc_ms(r["t_start"]),
            "t_first": hw.utc_ms(r["t_first"]) if r["t_first"] is not None else None,
            "t_end": hw.utc_ms(r["t_end"]) if r["t_end"] is not None else None,
            "completion_tokens": r["completion_tokens"], "stream_broken": r["stream_broken"], "error": r["error"]}


async def _worker_async(cfg: dict, users: list[int], out_q) -> None:
    import aiohttp
    from common.chat import auth_headers, chat_stream

    order, texts = cfg["order"], cfg["texts"]
    headers = auth_headers(cfg["key"])
    url = cfg["url"]

    async def user_loop(u: int, session):
        delay = cfg["t_begin"] + (u / max(1, cfg["n"])) * cfg["ramp_s"] - time.time()
        if delay > 0:
            await asyncio.sleep(delay)
        j = 0
        while time.time() < cfg["t_stop"]:
            item = order[(u + j) % len(order)]
            body = P.request_body(cfg["model"], texts[item], stream=True, max_tokens=cfg["max_tokens"])
            if not cfg["logprobs"]:
                body.pop("logprobs"), body.pop("top_logprobs")
            r = await chat_stream(session, url, headers, body, cfg["timeout_s"])
            out_q.put(row_of(r, cfg, u, item))
            j += 1
            if r["error"] and r["status"] == 0 and not r["request_id"]:
                await asyncio.sleep(0.05)              # connection refused: do not spin

    conn = aiohttp.TCPConnector(limit=0, keepalive_timeout=30)
    async with aiohttp.ClientSession(connector=conn, timeout=aiohttp.ClientTimeout(total=None)) as session:
        await asyncio.gather(*(user_loop(u, session) for u in users))


def worker_entry(idx: int, cfg: dict, users: list[int], ready_q, go_ev, start_val, out_q) -> None:
    try:
        import aiohttp  # noqa: F401   (import before the start signal)
        ready_q.put(idx)
        go_ev.wait()
        cfg = dict(cfg, t_begin=start_val.value, t_stop=start_val.value + cfg["duration_s"])
        asyncio.run(_worker_async(cfg, users, out_q))
    except Exception as e:                              # report, never hang the master
        out_q.put({"__error__": f"worker {idx}: {type(e).__name__}: {e}"})
    finally:
        out_q.put({"__done__": idx})


class RawWriter:
    """Single writer thread in the master: append every finished request at once (flushed)."""

    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.f = open(path, "a", encoding="utf-8")

    def write(self, row: dict):
        self.f.write(json.dumps(row, ensure_ascii=False) + "\n")
        self.f.flush()

    def close(self):
        self.f.close()


def next_run(raw: Path, config: str, n: int) -> int:
    if not raw.exists():
        return 1
    runs = [r["run"] for r in hw.read_jsonl(raw) if r.get("config") == config and r.get("n") == n]
    return max(runs) + 1 if runs else 1


def run_level(base: dict, n: int, run: int, duration_s: float, writer: RawWriter, procs_max: int,
              users_per_proc: int, actions: list | None = None, on_start=None) -> list[dict]:
    """Start n users at level_start, stop sending at level_start + duration_s, wait for open requests.
    actions: [(seconds after level_start, fn)] run on timer threads (failover); on_start(level_start_utc)."""
    ctx = mp.get_context("spawn")
    nproc = max(1, min(procs_max, math.ceil(n / users_per_proc)))
    groups = [list(range(n))[i::nproc] for i in range(nproc)]
    ready_q, out_q, go_ev = ctx.Queue(), ctx.Queue(), ctx.Event()
    start_val = ctx.Value("d", 0.0)
    cfg = dict(base, n=n, run=run, duration_s=duration_s, level_start=None)
    procs = []
    for i, g in enumerate(groups):
        p = ctx.Process(target=worker_entry, args=(i, cfg, g, ready_q, go_ev, start_val, out_q), daemon=True)
        p.start()
        procs.append(p)
    for _ in procs:
        ready_q.get(timeout=120)
    t0 = time.time()
    level_start = hw.utc_ms(t0)
    t0 = hw.parse_utc_ms(level_start) / 1000.0           # the recorded ms value is the reference
    start_val.value = t0
    # level_start travels in each row; workers got cfg before t0 was known -> rows are patched here
    go_ev.set()
    if on_start:
        on_start(level_start)
    timers = []
    for off, fn in actions or []:
        tm = threading.Timer(max(0.0, t0 + off - time.time()), fn)
        tm.daemon = True
        tm.start()
        timers.append(tm)
    rows, done, deadline = [], 0, t0 + duration_s + base["timeout_s"] + 60
    while done < len(procs):
        try:
            m = out_q.get(timeout=1.0)
        except queue_mod.Empty:
            if time.time() > deadline:
                print("WARNING: workers did not finish in time", flush=True)
                break
            continue
        if "__done__" in m:
            done += 1
            continue
        if "__error__" in m:
            print("ERROR", m["__error__"], flush=True)
            continue
        m["level_start"] = level_start
        writer.write(m)
        rows.append(m)
    for p in procs:
        p.join(timeout=10)
    for tm in timers:
        tm.join(timeout=120)
    return rows


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", required=True, choices=["c1", "c2", "c3"])
    ap.add_argument("--levels", default=",".join(map(str, LEVELS)))
    ap.add_argument("--model", default=hw.LORA_NAME, help="served model name (default: the trained LoRA)")
    ap.add_argument("--hidden-dir", default=str(hw.HIDDEN_DIR))
    ap.add_argument("--url", default=hw.NGINX_URL + "/v1/chat/completions")
    ap.add_argument("--key-file", default=str(hw.KEY_FILE))
    ap.add_argument("--raw", default=str(hw.RESULTS / "serving" / "loadgen_raw.jsonl"))
    ap.add_argument("--warmup-s", type=float, default=10)
    ap.add_argument("--measure-s", type=float, default=60)
    ap.add_argument("--timeout-s", type=float, default=60)
    ap.add_argument("--ramp-s", type=float, default=1.0, help="users start spread over this many seconds")
    ap.add_argument("--pause-s", type=float, default=3.0, help="idle gap between levels")
    ap.add_argument("--max-tokens", type=int, default=hw.MAX_TOKENS)
    ap.add_argument("--no-logprobs", dest="logprobs", action="store_false")
    ap.add_argument("--procs", type=int, default=min(8, max(1, (os.cpu_count() or 2) - 2)))
    ap.add_argument("--users-per-proc", type=int, default=32)
    ap.add_argument("--slo-ttft-ms", type=float, default=S.SLO["ttft_p95_ms"])
    ap.add_argument("--slo-speed-tps", type=float, default=S.SLO["speed_p5_tps"])
    ap.add_argument("--slo-error-pct", type=float, default=S.SLO["error_rate_pct"])
    ap.add_argument("--stop-after-fails", type=int, default=2)
    a = ap.parse_args(argv)

    order, texts = hw.load_hidden(Path(a.hidden_dir).expanduser())
    missing = [i for i in order if texts[i] is None]
    if missing:
        raise SystemExit(f"{len(missing)} hidden inputs missing, e.g. {missing[0]}")
    slo = {"ttft_p95_ms": a.slo_ttft_ms, "speed_p5_tps": a.slo_speed_tps, "error_rate_pct": a.slo_error_pct}
    base = {"config": a.config, "url": a.url, "key": hw.read_api_key(Path(a.key_file)), "model": a.model,
            "order": order, "texts": texts, "timeout_s": a.timeout_s, "ramp_s": a.ramp_s,
            "max_tokens": a.max_tokens, "logprobs": a.logprobs}
    raw = Path(a.raw).expanduser()
    writer = RawWriter(raw)
    fails, results = 0, []
    print(f"{a.config}: model {a.model}, {len(order)} items, levels {a.levels}, "
          f"{a.warmup_s:g}+{a.measure_s:g}s per level -> {raw}", flush=True)
    try:
        for n in [int(x) for x in a.levels.split(",")]:
            run = next_run(raw, a.config, n)
            rows = run_level(base, n, run, a.warmup_s + a.measure_s, writer, a.procs, a.users_per_proc)
            st = S.level_stats(rows, a.warmup_s, a.measure_s, slo) if rows else {"pass": False, "n": n}
            results.append(st)
            fails = 0 if st["pass"] else fails + 1
            print(f"{a.config} n={n} run={run} {'PASS' if st['pass'] else 'FAIL'} "
                  + json.dumps({k: st.get(k) for k in ("requests", "errors", "error_rate_pct", "ttft_p95_ms",
                                                         "speed_p5_tps", "throughput_rps", "tokens_per_s")}),
                  flush=True)
            if fails >= a.stop_after_fails:
                print(f"{a.config}: {fails} levels in a row missed the SLO -> stop", flush=True)
                break
            time.sleep(a.pause_s)
    finally:
        writer.close()
    cap = max([r["n"] for r in results if r["pass"]], default=0)
    print(f"{a.config}: capacity = {cap}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
