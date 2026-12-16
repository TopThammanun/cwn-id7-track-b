"""Status rules R1-R4 + G7 of SupportTriage (same table as the web's lib/rules.ts)."""
from __future__ import annotations

import re

from .prompt import CATEGORIES, CATEGORY_SET, MONEY_CATEGORIES

MOCK_PREFIX = re.compile(r"^\[\[([^\[\]:]+):(\d+):(\d+)\]\] ")
PRIORITY = {"INVALID": 3, "ALERT": 2, "WARN": 1, "OK": 0}


def strip_mock_prefix(text: str) -> str:
    s = text.strip()
    m = MOCK_PREFIX.match(s)
    return s[m.end():] if m else s


def text_len(text: str) -> int:
    """L = code points of the customer text after trimming, a leading mock prefix + 1 space excluded."""
    return len(strip_mock_prefix(text).strip())


def mock_answer(text: str) -> dict:
    """Mock-mode answer (problem §4): `[[CAT:conf:len]] ` prefix, default ORDER:90:120."""
    m = MOCK_PREFIX.match(text.strip())
    cat, conf, rlen = (m.group(1), int(m.group(2)), int(m.group(3))) if m else ("ORDER", 90, 120)
    intents = CATEGORIES.get(cat.upper(), [])
    return {"category": cat.strip().upper(), "intent": intents[0] if intents else "",
            "conf_pct": conf, "reply_len": rlen}


def status(answer: dict | None, text: str) -> str:
    if answer is None:
        return "ERROR"
    hits = ["OK"]
    if text_len(text) < 5 or answer["category"] not in CATEGORY_SET:      # R4
        hits.append("INVALID")
    elif answer["category"] in MONEY_CATEGORIES:                          # R1
        hits.append("ALERT" if answer["conf_pct"] >= 75 else "WARN")
    elif answer["conf_pct"] < 60:                                         # R2
        hits.append("WARN")
    if answer["reply_len"] < 20:                                          # R3
        hits.append("WARN")
    return max(hits, key=PRIORITY.__getitem__)                            # G7
