#!/usr/bin/env python3
"""summary.json from loadgen_raw.jsonl only, with the definitions hw_checker uses (README §การวัด Serving).

per level (config, n, first run only):
  counted  = requests with t_start in [level_start + 10 s, level_start + 70 s)  (may finish later)
  error    = status != 200 · timeout · stream broken before [DONE] · completion_tokens < 2
  ttft_ms  = t_first - t_start ; speed_tps = (completion_tokens - 1) / max(t_end - t_first, 0.001 s)
  p(q)     = xs[ceil(q * len(xs)) - 1] over counted successes (nearest rank)
  pass     = ttft_p95 <= 2000 ms and speed_p5 >= 15 tok/s and error_rate < 1 %
  throughput_rps = successes / 60 ; tokens_per_s = sum completion_tokens of successes / 60
  capacity = largest n that ran and passed (0 if none)
failover (config `failover`, first run): errors by t_start in [0,30) [30,40) [40,90) s after t0; a request
  started before 30 s that was still open when the upstream stopped belongs to [30,40); stream_broken apart.
All times are the millisecond ISO strings of the file, so the numbers match a re-computation exactly.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

AI_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(AI_DIR))
from common import hw  # noqa: E402

SLO = {"ttft_p95_ms": 2000, "speed_p5_tps": 15.0, "error_rate_pct": 1.0}


def nearest_rank(xs: list, q: float):
    if not xs:
        return None
    s = sorted(xs)
    return s[max(1, math.ceil(q * len(s))) - 1]


def is_error(r: dict) -> bool:
    return (r.get("error") is not None or r.get("status") != 200 or bool(r.get("stream_broken"))
            or (r.get("completion_tokens") or 0) < 2 or r.get("t_first") is None or r.get("t_end") is None)


def ttft_ms(r: dict) -> int:
    return hw.parse_utc_ms(r["t_first"]) - hw.parse_utc_ms(r["t_start"])


def speed_tps(r: dict) -> float:
    dt = (hw.parse_utc_ms(r["t_end"]) - hw.parse_utc_ms(r["t_first"])) / 1000.0
    return (r["completion_tokens"] - 1) / max(dt, 0.001)


def level_stats(rows: list[dict], warmup_s: float = 10, measure_s: float = 60, slo: dict = SLO) -> dict:
    """rows of ONE level (same config, n, run)."""
    ls = hw.parse_utc_ms(rows[0]["level_start"])
    lo, hi = ls + int(warmup_s * 1000), ls + int((warmup_s + measure_s) * 1000)
    counted = [r for r in rows if lo <= hw.parse_utc_ms(r["t_start"]) < hi]
    ok = [r for r in counted if not is_error(r)]
    errors = len(counted) - len(ok)
    p95 = nearest_rank([ttft_ms(r) for r in ok], 0.95)
    p5 = nearest_rank([speed_tps(r) for r in ok], 0.05)
    err_ok = errors * 100 < slo["error_rate_pct"] * len(counted) if counted else False
    passed = bool(ok) and p95 <= slo["ttft_p95_ms"] and p5 >= slo["speed_p5_tps"] and err_ok
    return {
        "n": rows[0]["n"], "run": rows[0]["run"], "level_start": rows[0]["level_start"],
        "requests": len(counted), "errors": errors,
        "error_rate_pct": round(errors * 100 / len(counted), 4) if counted else 100.0,
        "throughput_rps": round(len(ok) / measure_s, 4),
        "ttft_p95_ms": float(p95) if p95 is not None else None,
        "speed_p5_tps": round(p5, 2) if p5 is not None else None,
        "tokens_per_s": round(sum(r["completion_tokens"] for r in ok) / measure_s, 2),
        "pass": passed,
    }


def group_levels(rows: list[dict], config: str) -> dict[tuple, list[dict]]:
    g: dict[tuple, list[dict]] = {}
    for r in rows:
        if r.get("config") == config:
            g.setdefault((r["n"], r["run"]), []).append(r)
    return g


def config_summary(rows: list[dict], config: str, warmup_s=10, measure_s=60, slo=SLO) -> dict | None:
    g = group_levels(rows, config)
    if not g:
        return None
    first = {}
    for (n, run) in g:
        first[n] = min(run, first.get(n, run))
    levels = [level_stats(g[(n, first[n])], warmup_s, measure_s, slo) for n in sorted(first)]
    extra = sorted(k for k in g if k[1] != first[k[0]])
    out = {"capacity": max([lv["n"] for lv in levels if lv["pass"]], default=0), "levels": levels}
    if extra:
        out["later_runs_ignored"] = [{"n": n, "run": run} for n, run in extra]
    return out


def failover_windows(rows: list[dict], t0_utc: str, stop_utc: str, stop_s=30, settle_s=40, end_s=90) -> dict:
    t0, stop = hw.parse_utc_ms(t0_utc), hw.parse_utc_ms(stop_utc)
    names = [f"0_{stop_s}", f"{stop_s}_{settle_s}", f"{settle_s}_{end_s}"]
    err = {k: 0 for k in names}
    brk = {k: 0 for k in names}
    total = {k: 0 for k in names}
    for r in rows:
        rel = hw.parse_utc_ms(r["t_start"]) - t0
        if rel < 0 or rel >= end_s * 1000:
            continue
        t_end = hw.parse_utc_ms(r.get("t_end"))
        if rel < stop_s * 1000:
            k = names[1] if (t_end is None or t_end > stop) else names[0]
        elif rel < settle_s * 1000:
            k = names[1]
        else:
            k = names[2]
        total[k] += 1
        if is_error(r):
            err[k] += 1
        if r.get("stream_broken"):
            brk[k] += 1
    return {"names": names, "errors": err, "stream_broken": brk, "requests": total}


def failover_summary(rows: list[dict], timeline: dict, stop_s=30, settle_s=40, end_s=90) -> dict | None:
    fo = [r for r in rows if r.get("config") == "failover"]
    if not fo or not timeline:
        return None
    run = min(r["run"] for r in fo)
    fo = [r for r in fo if r["run"] == run]
    w = failover_windows(fo, timeline["t0_utc"], timeline["stop_utc"], stop_s, settle_s, end_s)
    a, b, c = w["names"]
    out = {"n_users": timeline.get("n_users", fo[0]["n"]), "run": run,
           f"errors_{a}": w["errors"][a], f"errors_{b}": w["errors"][b], f"errors_{c}": w["errors"][c],
           f"stream_broken_{a}": w["stream_broken"][a], f"stream_broken_{b}": w["stream_broken"][b],
           f"stream_broken_{c}": w["stream_broken"][c],
           f"requests_{a}": w["requests"][a], f"requests_{b}": w["requests"][b], f"requests_{c}": w["requests"][c]}
    out["pass"] = w["errors"][c] == 0
    return out


def build(rows: list[dict], timeline: dict | None, warmup_s=10, measure_s=60, slo=SLO,
          fo=(30, 40, 90)) -> dict:
    out = {"tag": hw.TAG, "slo": dict(slo)}
    for cfg in ("c1", "c2", "c3"):
        s = config_summary(rows, cfg, warmup_s, measure_s, slo)
        if s is not None:
            out[cfg] = s
    f = failover_summary(rows, timeline, *fo)
    if f is not None:
        out["failover"] = f
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--raw", default=str(hw.RESULTS / "serving" / "loadgen_raw.jsonl"))
    ap.add_argument("--timeline", default=str(hw.RESULTS / "serving" / "failover_timeline.json"))
    ap.add_argument("--out", default=str(hw.RESULTS / "serving" / "summary.json"))
    ap.add_argument("--warmup-s", type=float, default=10)
    ap.add_argument("--measure-s", type=float, default=60)
    ap.add_argument("--slo-ttft-ms", type=float, default=SLO["ttft_p95_ms"])
    ap.add_argument("--slo-speed-tps", type=float, default=SLO["speed_p5_tps"])
    ap.add_argument("--slo-error-pct", type=float, default=SLO["error_rate_pct"])
    ap.add_argument("--fo-windows", default="30,40,90", help="stop,settle,end seconds")
    a = ap.parse_args(argv)
    rows = hw.read_jsonl(a.raw)
    tl = json.loads(Path(a.timeline).read_text(encoding="utf-8")) if Path(a.timeline).exists() else None
    slo = {"ttft_p95_ms": a.slo_ttft_ms, "speed_p5_tps": a.slo_speed_tps, "error_rate_pct": a.slo_error_pct}
    fo = tuple(int(x) for x in a.fo_windows.split(","))
    s = build(rows, tl, a.warmup_s, a.measure_s, slo, fo)
    hw.write_json(a.out, s)
    for cfg in ("c1", "c2", "c3"):
        if cfg in s:
            print(f"{cfg}: capacity {s[cfg]['capacity']} · " + " · ".join(
                f"n={lv['n']} {'PASS' if lv['pass'] else 'fail'} ttft95={lv['ttft_p95_ms']} "
                f"spd5={lv['speed_p5_tps']} err={lv['error_rate_pct']}%" for lv in s[cfg]["levels"]))
    if "failover" in s:
        print("failover:", json.dumps(s["failover"]))
    print(f"written {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
