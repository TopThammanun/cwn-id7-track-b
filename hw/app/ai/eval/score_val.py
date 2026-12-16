#!/usr/bin/env python3
"""Metrics of problem §6 for COMPARE.md, recomputed from the raw files only.

    python eval/score_val.py                       # val_predictions.jsonl -> table + val-summary.json
    python eval/score_val.py --hidden              # also describe the hidden-eval prediction files

macro_f1_category (3 dp) · acc_intent (1 dp) · json_valid_pct (1 dp); averages of unrounded values,
rounded once (half up). null answers and categories outside the 11 are wrong (FN of the truth, no FP).
The answer of every line is also re-derived from raw (text + logprobs) to prove raw and answer agree.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from fractions import Fraction
from pathlib import Path

AI_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(AI_DIR))
from common import hw, metrics, parse  # noqa: E402


def recheck(row: dict) -> bool:
    """answer == the answer recomputed from raw (category/intent/reply_len from text, conf from logprobs)."""
    a = row.get("answer")
    raw = row.get("raw") or {}
    if a is None:
        try:
            obj = json.loads(raw.get("text") or "")
        except ValueError:
            return True
        return not (isinstance(obj, dict) and all(isinstance(obj.get(k), str) for k in ("category", "intent", "reply"))
                    and raw.get("logprobs"))
    obj = json.loads(raw["text"])
    return (a["category"] == obj["category"].strip().upper() and a["intent"] == obj["intent"].strip().lower()
            and a["reply_len"] == len(obj["reply"].strip()) and a["conf_pct"] == parse.conf_pct(raw["logprobs"]))


def by_model(rows: list[dict]) -> dict[str, list[dict]]:
    out, seen = {}, set()
    for r in rows:
        k = (r["model"], r["id"])
        if k in seen:
            print(f"warning: duplicate line for {k}, first one kept", flush=True)
            continue
        seen.add(k)
        out.setdefault(r["model"], []).append(r)
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--val-predictions", default=str(hw.RESULTS / "train" / "val_predictions.jsonl"))
    ap.add_argument("--out", default=str(hw.RESULTS / "train" / "val-summary.json"))
    ap.add_argument("--hidden", action="store_true")
    ap.add_argument("--quality-dir", default=str(hw.RESULTS / "quality"))
    a = ap.parse_args(argv)

    summary = {"tag": hw.TAG, "source": Path(a.val_predictions).name, "rounding": "exact fractions, half up",
               "models": {}}
    groups = by_model(hw.read_jsonl(a.val_predictions))
    print("| model | M | macro_f1_category | acc_intent | json_valid_pct | answer==raw |")
    print("|---|---:|---:|---:|---:|---|")
    for model in ("baseline", "trained"):
        rows = groups.get(model)
        if not rows:
            continue
        s = metrics.score(rows)
        s["raw_answer_consistent"] = all(recheck(r) for r in rows)
        s["errors"] = dict(Counter((r["error"] or "").split(":")[0] for r in rows if r["error"]))
        summary["models"][model] = s
        print(f"| {model} | {s['n']} | {s['macro_f1_category']:.3f} | {s['acc_intent']:.1f} | "
              f"{s['json_valid_pct']:.1f} | {s['raw_answer_consistent']} |")
    if {"baseline", "trained"} <= set(summary["models"]):
        b, t = summary["models"]["baseline"], summary["models"]["trained"]
        summary["delta_macro_f1_category"] = round(t["macro_f1_category"] - b["macro_f1_category"], 3)
        print(f"\ndelta macro_f1_category (trained - baseline) = {summary['delta_macro_f1_category']:+.3f}")

    if a.hidden:
        summary["hidden"] = {}
        for name in ("baseline_predictions.jsonl", "predictions.jsonl"):
            p = Path(a.quality_dir) / name
            if not p.exists():
                continue
            rows = hw.read_jsonl(p)
            valid = sum(1 for r in rows if r["answer"] is not None)
            h = {"n": len(rows), "unique_ids": len({r["id"] for r in rows}), "json_valid": valid,
                 "json_valid_pct": metrics.round_half_up(Fraction(100 * valid, len(rows)), 1) if rows else 0,
                 "errors": sum(1 for r in rows if r["error"]),
                 "raw_answer_consistent": all(recheck(r) for r in rows),
                 "by_upstream": dict(Counter(r["x_upstream"] for r in rows)),
                 "categories": dict(Counter(r["answer"]["category"] for r in rows if r["answer"])),
                 "conf_pct_distinct": len({r["answer"]["conf_pct"] for r in rows if r["answer"]})}
            summary["hidden"][name] = h
            print(f"\n{name}: {json.dumps(h, ensure_ascii=False)}")
    hw.write_json(a.out, summary)
    print(f"\nwritten {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
