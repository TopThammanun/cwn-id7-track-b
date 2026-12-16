"""HTTP calls to NGINX (OpenAI chat-completions served by vLLM): one non-stream call for eval,
one SSE stream call for loadgen. Neither retries; the caller records every attempt once."""
from __future__ import annotations

import asyncio
import json
import time

import aiohttp

from . import parse, prompt
from .hw import utc_ms


def auth_headers(key: str) -> dict:
    return {"Authorization": f"Bearer {key}", "Content-Type": "application/json"}


def _hdr(r, name):
    v = r.headers.get(name)
    return v if v else None


async def chat_nonstream(session: aiohttp.ClientSession, url: str, key: str, model: str, text: str,
                         timeout_s: float = 60.0, max_tokens: int = 256) -> dict:
    """-> dict(request_id, x_upstream, t_send, t_recv, status, raw, answer, error, latency_ms)."""
    rec = {"request_id": None, "x_upstream": None, "t_send": None, "t_recv": None, "status": 0,
           "raw": {"text": "", "logprobs": [], "completion_tokens": 0}, "answer": None, "error": None}
    body = prompt.request_body(model, text, stream=False, max_tokens=max_tokens)
    st: dict = {}

    async def go():
        async with session.post(url, json=body, headers=auth_headers(key)) as r:
            st["status"] = r.status
            st["rid"], st["up"] = _hdr(r, "X-Request-Id"), _hdr(r, "X-Upstream")
            st["body"] = await r.read()

    t0 = time.time()
    rec["t_send"] = utc_ms(t0)
    try:
        await asyncio.wait_for(go(), timeout_s)
    except asyncio.TimeoutError:
        rec["error"] = f"timeout_{int(timeout_s)}s"
    except (aiohttp.ClientError, OSError) as e:
        rec["error"] = f"connect: {type(e).__name__}: {e}"[:300]
    t1 = time.time()
    rec["t_recv"] = utc_ms(t1)
    rec["latency_ms"] = round((t1 - t0) * 1000, 1)
    rec["request_id"], rec["x_upstream"] = st.get("rid"), st.get("up")
    if rec["error"] is not None:
        return rec                                   # status 0: no complete HTTP response
    rec["status"] = st["status"]
    if st["status"] != 200:
        rec["error"] = f"http_{st['status']}: {st['body'][:200].decode('utf-8', 'replace')}"
        return rec
    try:
        d = json.loads(st["body"])
        choice = d["choices"][0]
        text = choice["message"].get("content") or ""
        tokens = parse.tokens_from_logprobs((choice.get("logprobs") or {}).get("content"))
        ct = int((d.get("usage") or {}).get("completion_tokens") or len(tokens))
    except (ValueError, KeyError, IndexError, TypeError) as e:
        rec["error"] = f"bad_response: {type(e).__name__}: {e}"[:300]
        return rec
    answer, lps, err = parse.parse_answer(text, tokens)
    rec["raw"] = {"text": text, "logprobs": lps, "completion_tokens": ct}
    rec["answer"], rec["error"] = answer, err
    return rec


async def chat_stream(session: aiohttp.ClientSession, url: str, headers: dict, body: dict,
                      timeout_s: float = 60.0, keep_text: bool = False) -> dict:
    """Read one SSE stream to [DONE]. Times are epoch seconds (float).

    error: http_<code> | timeout_60s | connect: ... | stream_broken: ... | stream_error | no_content |
           completion_tokens<2 ; stream_broken = 200 received, then the stream ended before [DONE].
    """
    st = {"status": 0, "request_id": None, "x_upstream": None, "t_first": None, "done": False,
          "usage_ct": None, "n_tok": 0, "stream_broken": False, "error": None, "headers": False}
    text, tokens = [], []

    async def go():
        async with session.post(url, json=body, headers=headers) as r:
            st["status"], st["headers"] = r.status, True
            st["request_id"], st["x_upstream"] = _hdr(r, "X-Request-Id"), _hdr(r, "X-Upstream")
            if r.status != 200:
                await r.read()
                st["error"] = f"http_{r.status}"
                return
            try:
                async for line in r.content:
                    if not line.startswith(b"data:"):
                        continue
                    data = line[5:].strip()
                    if data == b"[DONE]":
                        st["done"] = True
                        break
                    try:
                        ev = json.loads(data)
                    except ValueError:
                        st["error"] = st["error"] or "stream_error: bad json"
                        continue
                    if ev.get("error") and not ev.get("choices"):
                        st["error"] = st["error"] or "stream_error"
                        continue
                    ch = ev.get("choices") or []
                    if ch:
                        c0 = ch[0]
                        piece = (c0.get("delta") or {}).get("content")
                        lp = (c0.get("logprobs") or {}).get("content") or []
                        st["n_tok"] += len(lp) if lp else (1 if piece else 0)
                        if piece and st["t_first"] is None:
                            st["t_first"] = time.time()
                        if keep_text:
                            if piece:
                                text.append(piece)
                            tokens.extend(parse.tokens_from_logprobs(lp))
                    u = ev.get("usage")
                    if u and u.get("completion_tokens") is not None:
                        st["usage_ct"] = int(u["completion_tokens"])
            except (aiohttp.ClientError, OSError, asyncio.IncompleteReadError) as e:
                st["stream_broken"] = True
                st["error"] = f"stream_broken: {type(e).__name__}"
                return
            if not st["done"] and st["error"] is None:
                st["stream_broken"] = True
                st["error"] = "stream_broken: no [DONE]"

    t_start = time.time()
    try:
        await asyncio.wait_for(go(), timeout_s)
    except asyncio.TimeoutError:
        st["error"], st["status"], st["stream_broken"] = f"timeout_{int(timeout_s)}s", 0, False
    except (aiohttp.ClientError, OSError) as e:
        if not st["headers"]:
            st["status"] = 0
        st["error"] = st["error"] or f"connect: {type(e).__name__}"
    t_end = time.time()
    ct = st["usage_ct"] if st["usage_ct"] is not None else st["n_tok"]
    if st["error"] is None:
        if st["t_first"] is None:
            st["error"] = "no_content"
        elif ct < 2:
            st["error"] = "completion_tokens<2"
    out = {"status": st["status"], "request_id": st["request_id"], "x_upstream": st["x_upstream"],
           "t_start": t_start, "t_first": st["t_first"], "t_end": t_end, "completion_tokens": ct,
           "stream_broken": st["stream_broken"], "error": st["error"]}
    if keep_text:
        out["text"], out["tokens"] = "".join(text), tokens
    return out
