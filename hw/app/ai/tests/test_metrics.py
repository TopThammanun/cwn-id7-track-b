from fractions import Fraction

from common import metrics


def _rows(truth, pred, intents_ok=None):
    rows = []
    for k, (t, p) in enumerate(zip(truth, pred)):
        ans = None if p is None else {"category": p, "intent": "i_ok" if (intents_ok and k in intents_ok) else "i_bad",
                                      "conf_pct": 90, "reply_len": 50}
        rows.append({"truth": {"category": t, "intent": "i_ok"}, "answer": ans})
    return rows


def test_problem_section6_worked_example():
    truth = ["ORDER", "ORDER", "REFUND", "REFUND", "PAYMENT", "PAYMENT"]
    pred = ["ORDER", "REFUND", "REFUND", "REFUND", "PAYMENT", "ORDER"]
    mean, per = metrics.macro_f1_parts(truth, pred)
    assert (per["ORDER"]["tp"], per["ORDER"]["fp"], per["ORDER"]["fn"]) == (1, 1, 1)
    assert (per["REFUND"]["tp"], per["REFUND"]["fp"], per["REFUND"]["fn"]) == (2, 1, 0)
    assert (per["PAYMENT"]["tp"], per["PAYMENT"]["fp"], per["PAYMENT"]["fn"]) == (1, 0, 1)
    assert per["ORDER"]["f1"] == Fraction(1, 2) and per["REFUND"]["f1"] == Fraction(4, 5)
    assert per["PAYMENT"]["f1"] == Fraction(2, 3)
    assert mean == Fraction(59, 90)
    assert metrics.macro_f1_category(truth, pred) == 0.656
    s = metrics.score(_rows(truth, pred, intents_ok={0, 2, 4}))
    assert s["macro_f1_category"] == 0.656
    assert s["acc_intent"] == 50.0
    assert s["json_valid_pct"] == 100.0


def test_null_and_out_of_list_are_fn_not_fp():
    truth = ["ORDER", "ORDER", "REFUND"]
    pred = ["ORDER", None, "BILLING"]
    mean, per = metrics.macro_f1_parts(truth, pred)
    assert per["ORDER"] == {"tp": 1, "fp": 0, "fn": 1, "f1": Fraction(2, 3)}
    assert per["REFUND"] == {"tp": 0, "fp": 0, "fn": 1, "f1": Fraction(0)}
    assert "BILLING" not in per
    s = metrics.score(_rows(truth, pred))
    assert s["json_valid_pct"] == 66.7          # BILLING is valid JSON, only None is invalid
    assert s["out_of_list"] == 1


def test_fp_counted_for_valid_wrong_category_outside_truth_set():
    truth = ["ORDER", "ORDER"]
    pred = ["ORDER", "PAYMENT"]                 # PAYMENT gets an FP but is not averaged (not in truth)
    mean, per = metrics.macro_f1_parts(truth, pred)
    assert list(per) == ["ORDER"] and mean == Fraction(2, 3)


def test_round_half_up_and_single_rounding():
    assert metrics.round_half_up(Fraction(1, 16), 3) == 0.063     # python round() would give 0.062
    assert metrics.round_half_up(Fraction(49, 4), 1) == 12.3      # 12.25 -> 12.3
    assert metrics.round_half_up(Fraction(2, 3), 3) == 0.667
    # average of unrounded F1 then round once: (1/3 + 1/3 + 1/3 + 1)/4 = 0.5 exactly
    assert metrics.round_half_up(sum([Fraction(1, 3)] * 3 + [Fraction(1)]) / 4, 3) == 0.5
