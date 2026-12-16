"""Quality metrics of problem §6, computed with exact fractions and rounded once (half up).

A line whose answer is null or whose category is not one of the 11 is a wrong answer:
FN of the truth category and FP of no category.
"""
from __future__ import annotations

from collections import Counter
from fractions import Fraction

from .prompt import CATEGORY_SET


def round_half_up(x: Fraction, digits: int) -> float:
    q = Fraction(10) ** digits
    return float(Fraction((Fraction(x) * q * 2 + 1) // 2) / q)


def _valid_pred(answer_or_cat) -> str | None:
    if answer_or_cat is None:
        return None
    cat = answer_or_cat["category"] if isinstance(answer_or_cat, dict) else answer_or_cat
    return cat if cat in CATEGORY_SET else None


def macro_f1_parts(truth_cats: list[str], preds: list) -> tuple[Fraction, dict]:
    """preds: answers (dict/None) or category strings/None. Average over categories present in the truth."""
    if len(truth_cats) != len(preds):
        raise ValueError("truth and predictions differ in length")
    tp, fp, fn = Counter(), Counter(), Counter()
    for t, p in zip(truth_cats, preds):
        p = _valid_pred(p)
        if p == t:
            tp[t] += 1
        else:
            fn[t] += 1
            if p is not None:
                fp[p] += 1
    classes = sorted(set(truth_cats))
    per = {}
    for c in classes:
        d = 2 * tp[c] + fp[c] + fn[c]
        per[c] = {"tp": tp[c], "fp": fp[c], "fn": fn[c], "f1": Fraction(2 * tp[c], d) if d else Fraction(0)}
    mean = sum((v["f1"] for v in per.values()), Fraction(0)) / len(classes) if classes else Fraction(0)
    return mean, per


def macro_f1_category(truth_cats: list[str], preds: list) -> float:
    return round_half_up(macro_f1_parts(truth_cats, preds)[0], 3)


def score(rows: list[dict]) -> dict:
    """rows: dicts with `truth` {category, intent} and `answer` (dict or None)."""
    m = len(rows)
    truth_c = [r["truth"]["category"] for r in rows]
    answers = [r.get("answer") for r in rows]
    mean, per = macro_f1_parts(truth_c, answers)
    intent_ok = sum(1 for r, a in zip(rows, answers) if a is not None and a.get("intent") == r["truth"]["intent"])
    valid = sum(1 for a in answers if a is not None)
    return {
        "n": m,
        "macro_f1_category": round_half_up(mean, 3),
        "macro_f1_category_unrounded": float(mean),
        "acc_intent": round_half_up(Fraction(100 * intent_ok, m), 1) if m else 0.0,
        "json_valid_pct": round_half_up(Fraction(100 * valid, m), 1) if m else 0.0,
        "intent_correct": intent_ok,
        "json_valid": valid,
        "out_of_list": sum(1 for a in answers if a is not None and a["category"] not in CATEGORY_SET),
        "per_category": {c: {"tp": v["tp"], "fp": v["fp"], "fn": v["fn"], "f1": round(float(v["f1"]), 4)}
                         for c, v in per.items()},
    }
