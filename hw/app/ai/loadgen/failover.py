#!/usr/bin/env python3
"""Phase `failover` (C4) on system c3: N_f users for 90 s (no warm-up), GPU 1 replica killed at second 30,
started again only after second 90.

    python loadgen/failover.py                  # N_f = max(1, floor(capacity_c3 * 0.5)) from loadgen_raw.jsonl
    python loadgen/summary.py                   # adds the failover block to summary.json

Rows go to loadgen_raw.jsonl with config `failover`; failover_timeline.json holds t0/stop/restart times.
"""
from __future__ import annotations

import argparse
import json
import math
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
AI_DIR = HERE.parent
sys.path.insert(0, str(AI_DIR))
sys.path.insert(0, str(HERE))
from common import hw  # noqa: E402
import loadgen as L  # noqa: E402
import summary as S  # noqa: E402

CLUSTER = AI_DIR / "serve" / "cluster.sh"


def n_users_from_raw(raw: Path) -> tuple[int, int]:
    s = S.config_summary(hw.read_jsonl(raw), "c3") if raw.exists() else None
    if s is None:
        raise SystemExit("no c3 rows in loadgen_raw.jsonl: run loadgen.py --config c3 first (or --n-users)")
    return max(1, math.floor(s["capacity"] * 0.5)), s["capacity"]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--n-users", type=int, default=0, help="0 = from the c3 capacity")
    ap.add_argument("--duration-s", type=float, default=90)
    ap.add_argument("--stop-at-s", type=float, default=30)
    ap.add_argument("--stop-cmd", default=f"bash {CLUSTER} stop-gpu1")
    ap.add_argument("--restart-cmd", default=f"bash {CLUSTER} start-gpu1", help="'' = do not restart")
    ap.add_argument("--stopped-upstream", default=hw.UPSTREAMS["gpu1"])
    ap.add_argument("--model", default=hw.LORA_NAME)
    ap.add_argument("--hidden-dir", default=str(hw.HIDDEN_DIR))
    ap.add_argument("--url", default=hw.NGINX_URL + "/v1/chat/completions")
    ap.add_argument("--key-file", default=str(hw.KEY_FILE))
    ap.add_argument("--raw", default=str(hw.RESULTS / "serving" / "loadgen_raw.jsonl"))
    ap.add_argument("--timeline", default=str(hw.RESULTS / "serving" / "failover_timeline.json"))
    ap.add_argument("--timeout-s", type=float, default=60)
    ap.add_argument("--ramp-s", type=float, default=1.0)
    ap.add_argument("--procs", type=int, default=8)
    ap.add_argument("--users-per-proc", type=int, default=32)
    ap.add_argument("--fo-windows", default="30,40,90")
    a = ap.parse_args(argv)

    raw = Path(a.raw).expanduser()
    if a.n_users > 0:
        n, cap = a.n_users, None
    else:
        n, cap = n_users_from_raw(raw)
    order, texts = hw.load_hidden(Path(a.hidden_dir).expanduser())
    base = {"config": "failover", "url": a.url, "key": hw.read_api_key(Path(a.key_file)), "model": a.model,
            "order": order, "texts": texts, "timeout_s": a.timeout_s, "ramp_s": a.ramp_s,
            "max_tokens": hw.MAX_TOKENS, "logprobs": True}
    tl = {"tag": hw.TAG, "t0_utc": None, "stop_utc": None, "restart_utc": None,
          "stopped_upstreams": [a.stopped_upstream], "n_users": n, "c3_capacity": cap,
          "stop_at_s": a.stop_at_s, "duration_s": a.duration_s, "stop_cmd": a.stop_cmd,
          "restart_cmd": a.restart_cmd or None}
    tl_path = Path(a.timeline).expanduser()

    def on_start(level_start):
        tl["t0_utc"] = level_start
        hw.write_json(tl_path, tl)

    def stop():
        tl["stop_utc"] = hw.utc_ms()
        p = subprocess.run(a.stop_cmd, shell=True, capture_output=True, text=True)
        tl["stop_rc"] = p.returncode
        tl["stop_output"] = (p.stdout + p.stderr).strip()[-400:]
        hw.write_json(tl_path, tl)
        print(f"[{hw.utc_ms()}] stop at {tl['stop_utc']} rc={p.returncode} {tl['stop_output']}", flush=True)

    def restart():
        if not a.restart_cmd:
            return
        tl["restart_utc"] = hw.utc_ms()
        subprocess.Popen(a.restart_cmd, shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         start_new_session=True)
        hw.write_json(tl_path, tl)
        print(f"[{hw.utc_ms()}] restart issued at {tl['restart_utc']}", flush=True)

    run = L.next_run(raw, "failover", n)
    print(f"failover: {n} users (c3 capacity {cap}), {a.duration_s:g}s, stop {a.stopped_upstream} at "
          f"{a.stop_at_s:g}s, run {run}", flush=True)
    writer = L.RawWriter(raw)
    try:
        rows = L.run_level(base, n, run, a.duration_s, writer, a.procs, a.users_per_proc,
                           actions=[(a.stop_at_s, stop), (a.duration_s, restart)], on_start=on_start)
    finally:
        writer.close()
    hw.write_json(tl_path, tl)
    w = tuple(int(x) for x in a.fo_windows.split(","))
    s = S.failover_summary(rows, tl, *w)
    print("failover:", json.dumps(s), flush=True)
    stop_rel = (hw.parse_utc_ms(tl["stop_utc"]) - hw.parse_utc_ms(tl["t0_utc"])) / 1000 if tl["stop_utc"] else None
    print(f"stop happened at +{stop_rel}s (allowed {w[0]} ± 2 s)", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
