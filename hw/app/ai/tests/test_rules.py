import pytest

from common import rules

CASES = [
    # problem §5 boundary table + §9 minimum test cases
    ("[[REFUND:74:120]] refund please", "WARN"),      # TC-R1-1
    ("[[REFUND:75:120]] refund please", "ALERT"),     # TC-R1-2
    ("[[REFUND:76:120]] refund please", "ALERT"),     # TC-R1-3
    ("[[CANCEL:75:120]] cancel fee?", "ALERT"),       # TC-R1-4
    ("[[PAYMENT:75:120]] card declined", "ALERT"),    # TC-R1-5
    ("[[ORDER:59:120]] where is it", "WARN"),         # TC-R2-1
    ("[[ORDER:60:120]] where is it", "OK"),           # TC-R2-2
    ("[[ORDER:61:120]] where is it", "OK"),           # TC-R2-3
    ("[[ORDER:90:19]] where is it", "WARN"),          # TC-R3-1
    ("[[ORDER:90:20]] where is it", "OK"),            # TC-R3-2
    ("[[ORDER:90:21]] where is it", "OK"),            # TC-R3-3
    ("help", "INVALID"),                               # TC-R4-1 (L 4)
    ("helps", "OK"),                                   # TC-R4-2 (L 5)
    ("help!!", "OK"),                                  # TC-R4-3 (L 6)
    ("[[BILLING:90:120]] refund please", "INVALID"),  # TC-R4-4
    ("[[PAYMENT:90:10]] card declined", "ALERT"),     # TC-PRI-1 (R1 + R3 -> ALERT)
    ("[[REFUND:90:120]] hi", "INVALID"),              # TC-PRI-2 (L 2)
]


@pytest.mark.parametrize("text,expected", CASES)
def test_boundaries(text, expected):
    assert rules.status(rules.mock_answer(text), text) == expected


def test_length_rules():
    assert rules.text_len("  [[REFUND:90:120]] hi  ") == 2
    assert rules.text_len("  helps  ") == 5
    assert rules.text_len("[[REFUND:90:120]]hi") == len("[[REFUND:90:120]]hi")   # prefix needs the space
    assert rules.text_len("สวัสดีครับ") == 10                                    # code points


def test_more_priority_combinations():
    a = {"category": "REFUND", "intent": "get_refund", "conf_pct": 50, "reply_len": 5}
    assert rules.status(a, "refund please") == "WARN"           # R1 low + R3
    a = {"category": "ORDER", "intent": "track_order", "conf_pct": 10, "reply_len": 5}
    assert rules.status(a, "hi") == "INVALID"                    # R4 beats everything
    assert rules.status(None, "anything") == "ERROR"
    a = {"category": "order", "intent": "x", "conf_pct": 90, "reply_len": 50}
    assert rules.status(a, "where is it") == "INVALID"           # answers are upper-cased before rules


def test_mock_default_and_intent():
    assert rules.mock_answer("where is my parcel") == {"category": "ORDER", "intent": "cancel_order",
                                                      "conf_pct": 90, "reply_len": 120}
    assert rules.mock_answer("[[SUBSCRIPTION:80:40]] x")["intent"] == "newsletter_subscription"
