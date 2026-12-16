#!/usr/bin/env python3
"""Rehearsal check of one server: a few public example texts (problem §2, never hidden_eval) sent
non-stream AND stream; prints the parsed answer, conf_pct, status and the token count of each.

    python eval/smoke.py --url http://127.0.0.1:8001 --models Qwen/Qwen3-4B-Instruct-2507,triage   # replica
    python eval/smoke.py --url http://127.0.0.1:8080                                               # via NGINX
Exit 1 if any request fails or a stream has no logprobs.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

AI_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(AI_DIR))
from common import hw, parse, prompt as P, rules  # noqa: E402

EXAMPLES = [
    "question about cancelling order {{Order Number}}",
    "how can I check your payment methods?",
    "is it possdible to talk with someone",
    "can you help me getting bill #85632?",
    "where do i track the refund",
]


async def run(url: str, key: str, models: list[str], texts: list[str]) -> int:
    import aiohttp
    from common.chat import auth_headers, chat_nonstream, chat_stream
    bad = 0
    async with aiohttp.ClientSession() as s:
        for m in models:
            for t in texts:
                r = await chat_nonstream(s, url + "/v1/chat/completions", key, m, t, 60)
                st = await chat_stream(s, url + "/v1/chat/completions", auth_headers(key),
                                       P.request_body(m, t, stream=True), 60, keep_text=True)
                ans_s, lps_s, err_s = parse.parse_answer(st.get("text"), st.get("tokens"))
                ok = r["error"] is None and st["error"] is None and err_s is None and lps_s
                bad += 0 if ok else 1
                print(json.dumps({"model": m, "text": t, "status": r["status"], "x_upstream": r["x_upstream"],
                                  "answer": r["answer"], "rule": rules.status(r["answer"], t),
                                  "value_logprobs": r["raw"]["logprobs"], "error": r["error"],
                                  "stream": {"answer": ans_s, "ttft_ms": round((st["t_first"] - st["t_start"]) * 1000)
                                             if st["t_first"] else None, "tokens": st["completion_tokens"],
                                             "error": st["error"] or err_s},
                                  "reply_text": (r["raw"]["text"] or "")[:160]}, ensure_ascii=False), flush=True)
    return 1 if bad else 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--url", default="http://127.0.0.1:8001")
    ap.add_argument("--models", default=f"{hw.BASE_MODEL},{hw.LORA_NAME}")
    ap.add_argument("--key-file", default=str(hw.KEY_FILE))
    ap.add_argument("--n", type=int, default=3)
    a = ap.parse_args(argv)
    try:
        key = hw.read_api_key(Path(a.key_file))
    except SystemExit:
        key = "none"
    rc = asyncio.run(run(a.url.rstrip("/"), key, [m for m in a.models.split(",") if m], EXAMPLES[:a.n]))
    print("SMOKE OK" if rc == 0 else "SMOKE FAILED", flush=True)
    return rc


if __name__ == "__main__":
    sys.exit(main())
