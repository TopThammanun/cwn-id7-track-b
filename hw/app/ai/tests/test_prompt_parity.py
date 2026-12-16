"""The web Dispatcher (web/lib/prompt.ts) must send exactly the prompt used for training and eval."""
import json
import re
from pathlib import Path

from common.prompt import SYSTEM_PROMPT

WEB_PROMPT = Path(__file__).resolve().parents[2] / "web" / "lib" / "prompt.ts"


def test_web_prompt_matches_python_prompt():
    src = WEB_PROMPT.read_text(encoding="utf-8")
    m = re.search(r'export const SYSTEM_PROMPT = (".*?");\n', src, re.S)
    assert m, "SYSTEM_PROMPT literal not found in web/lib/prompt.ts"
    assert json.loads(m.group(1)) == SYSTEM_PROMPT
