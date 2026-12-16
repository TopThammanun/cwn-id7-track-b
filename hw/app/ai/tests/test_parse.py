import json
import math

from common import parse, prompt


def toks(pieces):
    return [{"token": t, "logprob": lp} for t, lp in pieces]


def test_single_token_conf_075():
    t = toks([('{"', 0.0), ("category", 0.0), ('":', 0.0), (' "', -0.3), ("REFUND", math.log(0.755)),
              ('",', -0.2), (' "intent": "get_refund", "reply": "We will help you."}', -0.1)])
    text = "".join(x["token"] for x in t)
    ans, lps, err = parse.parse_answer(text, t)
    assert err is None
    assert lps == [{"token": "REFUND", "logprob": math.log(0.755)}]
    assert ans == {"category": "REFUND", "intent": "get_refund", "conf_pct": 75, "reply_len": 17}


def test_multi_token_value_and_overlapping_quote_token():
    # value spread over 3 tokens; the first carries the opening quote, the last the closing one
    t = toks([('{"category": "', -0.5), ('S', math.log(0.95)), ('UBSCRI', math.log(0.9)),
              ('PTION"', math.log(0.99)), (', "intent": "newsletter_subscription", "reply": " hi there friend "}', -1.0)])
    text = "".join(x["token"] for x in t)
    ans, lps, err = parse.parse_answer(text, t)
    assert err is None
    assert [x["token"] for x in lps] == ["S", "UBSCRI", 'PTION"']
    assert ans["conf_pct"] == math.floor(0.95 * 0.9 * 0.99 * 100) == 84
    assert ans["reply_len"] == len("hi there friend")


def test_opening_quote_token_overlap_included():
    t = toks([('{"category":', 0.0), (' "ORD', math.log(0.9)), ('ER"', math.log(0.95)),
              (', "intent": "track_order", "reply": "ok"}', 0.0)])
    ans, lps, err = parse.parse_answer("".join(x["token"] for x in t), t)
    assert [x["token"] for x in lps] == [' "ORD', 'ER"'] and ans["conf_pct"] == 85


def test_normalisation_and_codepoints():
    reply = "  สวัสดีครับ ยินดีช่วย  "
    text = json.dumps({"category": " refund ", "intent": " Get_Refund ", "reply": reply}, ensure_ascii=False)
    t = [{"token": ch, "logprob": 0.0} for ch in text]
    ans, lps, err = parse.parse_answer(text, t)
    assert ans["category"] == "REFUND" and ans["intent"] == "get_refund"
    assert ans["reply_len"] == len(reply.strip()) == 20
    assert ans["conf_pct"] == 100 and len(lps) == len(" refund ")


def test_malformed_json_is_null():
    for bad in ['{"category": "ORDER", "intent": "track_order", "reply": "trunc',   # max_tokens cut
                '```json\n{"category": "ORDER"}\n```', "ORDER", "", "[1, 2]",
                '{"category": "ORDER", "intent": "track_order"}',                   # missing reply
                '{"category": 3, "intent": "x", "reply": "y"}']:
        t = [{"token": bad, "logprob": -0.1}] if bad else []
        ans, lps, err = parse.parse_answer(bad, t)
        assert ans is None and err, bad


def test_valid_json_without_logprobs_is_null():
    text = '{"category": "ORDER", "intent": "track_order", "reply": "ok"}'
    ans, lps, err = parse.parse_answer(text, [])
    assert ans is None and err == "no_logprobs"


def test_conf_clamped_and_floor():
    assert parse.conf_pct([{"token": "A", "logprob": 0.0}]) == 100
    assert parse.conf_pct([{"token": "A", "logprob": -9999.0}]) == 0
    assert parse.conf_pct([{"token": "A", "logprob": math.log(0.595)}]) == 59


def test_category_from_prefix():
    assert parse.category_from_prefix('{"category": "delivery", "intent": "deliv') == "DELIVERY"
    assert parse.category_from_prefix('{"category": "DELIV') is None
    assert parse.category_from_prefix("Sure! Here") is None


def test_prompt_lists_everything():
    assert len(prompt.CATEGORIES) == 11 and len(prompt.INTENTS) == 27
    for c, ints in prompt.CATEGORIES.items():
        assert c in prompt.SYSTEM_PROMPT
        for i in ints:
            assert i in prompt.SYSTEM_PROMPT
    body = prompt.request_body("triage", "hello", stream=True)
    assert body["stream_options"] == {"include_usage": True} and body["logprobs"] is True
    assert body["top_logprobs"] == 1 and body["temperature"] == 0 and body["max_tokens"] == 256
    assert prompt.target_json("ORDER", "track_order", "x") == '{"category": "ORDER", "intent": "track_order", "reply": "x"}'
    assert len(prompt.target_reply("y" * 500)) == 300
