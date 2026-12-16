"""Model text + token logprobs -> `answer` (CONTRACT §Track B, problem §4).

answer = {"category": upper(trim), "intent": lower(trim),
          "conf_pct": floor(exp(sum logprob of the tokens overlapping the category VALUE)) * 100,
          "reply_len": code points of trim(reply)}
The text must be ONE JSON object (json.loads after the usual whitespace) whose category, intent and
reply are strings; anything else -> answer = None (item ERROR on the web, a wrong answer in metrics).
"""
from __future__ import annotations

import json
import math
import re

_CATEGORY_KEY = re.compile(r'"category"\s*:\s*"')


def category_value_span(s: str) -> tuple[int, int] | None:
    """Character span of the raw characters between the quotes after the first `"category":`."""
    m = _CATEGORY_KEY.search(s)
    if not m:
        return None
    start = i = m.end()
    while i < len(s):
        c = s[i]
        if c == "\\":
            i += 2
            continue
        if c == '"':
            return start, i
        i += 1
    return None


def value_token_logprobs(tokens: list[dict] | None) -> list[dict] | None:
    """Tokens (in order) whose character span overlaps the category value span of their concatenation."""
    if not tokens:
        return None
    joined = "".join(t["token"] for t in tokens)
    span = category_value_span(joined)
    if span is None:
        return None
    s, e = span
    out, pos = [], 0
    for t in tokens:
        a, b = pos, pos + len(t["token"])
        pos = b
        if a < e and b > s:
            out.append({"token": t["token"], "logprob": t["logprob"]})
    return out


def conf_pct(value_logprobs: list[dict]) -> int:
    total = sum(t["logprob"] for t in value_logprobs)
    return max(0, min(100, math.floor(math.exp(total) * 100)))


def parse_answer(text: str | None, tokens: list[dict] | None):
    """-> (answer | None, value_logprobs list, error | None)."""
    lps = value_token_logprobs(tokens) or []
    if text is None:
        return None, lps, "no_text"
    try:
        obj = json.loads(text)
    except ValueError as e:
        return None, lps, f"json_invalid: {e}"
    if not isinstance(obj, dict):
        return None, lps, "json_not_object"
    cat, intent, reply = obj.get("category"), obj.get("intent"), obj.get("reply")
    if not (isinstance(cat, str) and isinstance(intent, str) and isinstance(reply, str)):
        return None, lps, "json_missing_keys"
    if not tokens:
        return None, lps, "no_logprobs"
    if value_token_logprobs(tokens) is None:
        return None, lps, "category_span_not_found"
    answer = {"category": cat.strip().upper(), "intent": intent.strip().lower(),
              "conf_pct": conf_pct(lps), "reply_len": len(reply.strip())}
    return answer, lps, None


def tokens_from_logprobs(content: list | None) -> list[dict]:
    """vLLM `choices[0].logprobs.content` -> [{"token", "logprob"}] (top-1 = the sampled token)."""
    return [{"token": c.get("token", ""), "logprob": c.get("logprob")} for c in (content or [])]


def category_from_prefix(text: str) -> str | None:
    """Category from a (possibly truncated) generation, used for the in-training val metric only."""
    span = category_value_span(text)
    return None if span is None else text[span[0]:span[1]].strip().upper()
