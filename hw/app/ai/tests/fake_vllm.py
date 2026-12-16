#!/usr/bin/env python3
"""Fake "NGINX + 2 vLLM replicas" for offline rehearsal of eval/loadgen/failover (no GPU).

One aiohttp process listens on --port and behaves like NGINX on :8080 in front of 127.0.0.1:8001/8002:
API key check (401), least_conn over upstreams that are not down, passive failover (a request that picks
a killed upstream is logged in the error log and retried on the other one -> X-Upstream "a, b"),
X-Request-Id (32 hex) + X-Upstream headers, access log in the exact `hw` log_format.
Each upstream has --slots concurrent sequences (more requests queue -> TTFT grows) and emits one token
every --token-ms. Output = one JSON object; the category value is 2 tokens whose logprobs sum to
ln((conf + 0.5) / 100). Text controls: `[[CAT:conf:len]] ` prefix (else derived from a hash),
HTTP500 -> 500, BADJSON -> truncated JSON, SLOW -> sleeps --slow-s before answering.
Control: POST /_ctl/kill?up=8002 (in-flight streams on it are cut, new ones fail over), /_ctl/revive?up=8002.
"""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import math
import time
import uuid
from datetime import datetime, timezone

from aiohttp import web

CATS = {"ACCOUNT": "create_account", "ORDER": "cancel_order", "REFUND": "check_refund_policy",
        "CONTACT": "contact_customer_service", "INVOICE": "check_invoice", "PAYMENT": "check_payment_methods",
        "FEEDBACK": "complaint", "DELIVERY": "delivery_options", "SHIPPING": "change_shipping_address",
        "SUBSCRIPTION": "newsletter_subscription", "CANCEL": "check_cancellation_fee"}
TAG = "hw-7b-rt7t0a"


class Upstream:
    def __init__(self, addr: str, slots: int):
        self.addr = addr
        self.sem = asyncio.Semaphore(slots)
        self.active = 0
        self.dead = False
        self.down_until = 0.0
        self.killed = asyncio.Event()


def plan_output(text: str, model: str):
    """-> (category, intent, reply, conf)"""
    import re
    m = re.match(r"^\s*\[\[([^\[\]:]+):(\d+):(\d+)\]\] ", text)
    if m:
        cat, conf, rlen = m.group(1).upper(), int(m.group(2)), int(m.group(3))
    else:
        h = int(hashlib.sha256((model + "|" + text).encode()).hexdigest(), 16)
        cat = list(CATS)[h % 11]
        conf = 40 + (h >> 8) % 60
        rlen = 20 + (h >> 16) % 60
    return cat, CATS.get(cat, "unknown_intent"), "x" * rlen, conf


def tokens_for(cat: str, intent: str, reply: str, conf: int):
    half = 0.5 * math.log((conf + 0.5) / 100)
    k = len(cat) // 2
    value = [(cat[:k], half), (cat[k:], half)] if k else [(cat, 2 * half)]
    toks = [('{"', -0.001), ("category", -0.0001), ('":', 0.0), (' "', -0.002), *value,
            ('",', -0.001), (' "', 0.0), ("intent", 0.0), ('":', 0.0), (' "', 0.0), (intent, -0.05), ('",', 0.0),
            (' "', 0.0), ("reply", 0.0), ('":', 0.0), (' "', 0.0)]
    for i in range(0, len(reply), 4):
        toks.append((reply[i:i + 4], -0.01))
    toks.append(('"}', -0.001))
    text = "".join(t for t, _ in toks)
    assert json.loads(text) == {"category": cat, "intent": intent, "reply": reply}
    return toks, text


def lp_entry(tok: str, lp: float) -> dict:
    return {"token": tok, "logprob": lp, "bytes": list(tok.encode()), "top_logprobs": [{"token": tok, "logprob": lp}]}


def make_app(a) -> web.Application:
    ups = [Upstream("127.0.0.1:8001", a.slots), Upstream("127.0.0.1:8002", a.slots)]
    by_port = {u.addr.split(":")[1]: u for u in ups}
    access = open(a.access_log, "a", encoding="utf-8")
    error = open(a.error_log, "a", encoding="utf-8")

    def log_access(rid, tried, t0, status, method, uri):
        now = time.time()
        rt = f"{now - t0:.3f}"
        urt = ", ".join(rt for _ in tried) if tried else "-"
        access.write(f"{rid}|{now:.3f}|{', '.join(tried) if tried else '-'}|{urt}|{rt}|{status}|{method}|{uri}|{TAG}\n")
        access.flush()

    def log_error(msg):
        error.write(datetime.now(timezone.utc).strftime("%Y/%m/%d %H:%M:%S") + f" [error] 1#1: {msg}\n")
        error.flush()

    def choose(tried):
        now = time.time()
        cand = [u for u in ups if u.addr not in tried and now >= u.down_until]
        if not cand:
            return None
        return min(cand, key=lambda u: (u.active, ups.index(u)))

    async def models(request):
        rid = uuid.uuid4().hex
        t0 = time.time()
        if request.headers.get("Authorization") != f"Bearer {a.key}":
            log_access(rid, [], t0, 401, "GET", "/v1/models")
            return web.Response(status=401, headers={"X-Request-Id": rid, "X-Upstream": ""})
        log_access(rid, ["127.0.0.1:8001"], t0, 200, "GET", "/v1/models")
        return web.json_response({"data": [{"id": "Qwen/Qwen3-4B-Instruct-2507"}, {"id": "triage"}]},
                                 headers={"X-Request-Id": rid, "X-Upstream": "127.0.0.1:8001"})

    async def chat(request):
        rid = uuid.uuid4().hex
        t0 = time.time()
        uri = "/v1/chat/completions"
        if request.headers.get("Authorization") != f"Bearer {a.key}":
            log_access(rid, [], t0, 401, "POST", uri)
            return web.Response(status=401, headers={"X-Request-Id": rid, "X-Upstream": ""})
        body = await request.json()
        text = body["messages"][-1]["content"]
        model = body.get("model", "")
        cat, intent, reply, conf = plan_output(text, model)
        toks, full = tokens_for(cat, intent, reply, conf)
        if "BADJSON" in text:
            toks = toks[:9]
            full = "".join(t for t, _ in toks)
        tried = []

        def refused(u):
            u.down_until = time.time() + a.fail_timeout
            log_error(f"*1 connect() failed (111: Connection refused) while connecting to upstream, client: "
                      f"127.0.0.1, server: , request: \"POST {uri} HTTP/1.1\", upstream: \"http://{u.addr}{uri}\"")

        while True:
            up = choose(tried)
            hdrs = {"X-Request-Id": rid, "X-Upstream": ", ".join(tried + ([up.addr] if up else []))}
            if up is None:
                log_access(rid, tried, t0, 502, "POST", uri)
                return web.Response(status=502, headers=hdrs)
            tried.append(up.addr)
            if up.dead:
                refused(up)
                continue
            if "HTTP500" in text:
                log_access(rid, tried, t0, 500, "POST", uri)
                return web.json_response({"error": "fake 500"}, status=500, headers=hdrs)
            up.active += 1
            await up.sem.acquire()
            if up.dead:                      # died while this request waited for a slot: next upstream
                up.sem.release()
                up.active -= 1
                refused(up)
                continue
            break
        try:
            if "SLOW" in text:
                await asyncio.sleep(a.slow_s)
            if not body.get("stream"):
                await asyncio.sleep(len(toks) * a.token_ms / 1000)
                log_access(rid, tried, t0, 200, "POST", uri)
                return web.json_response({
                    "id": "chatcmpl-" + rid, "object": "chat.completion", "model": model,
                    "choices": [{"index": 0, "message": {"role": "assistant", "content": full},
                                 "logprobs": {"content": [lp_entry(t, lp) for t, lp in toks]},
                                 "finish_reason": "stop"}],
                    "usage": {"prompt_tokens": 300, "completion_tokens": len(toks), "total_tokens": 300 + len(toks)}},
                    headers=hdrs)
            resp = web.StreamResponse(status=200, headers={**hdrs, "Content-Type": "text/event-stream"})
            await resp.prepare(request)

            async def send(obj):
                await resp.write(b"data: " + json.dumps(obj).encode() + b"\n\n")

            base = {"id": "chatcmpl-" + rid, "object": "chat.completion.chunk", "model": model}
            await send({**base, "choices": [{"index": 0, "delta": {"role": "assistant", "content": ""},
                                             "logprobs": None, "finish_reason": None}], "usage": None})
            for t, lp in toks:
                await asyncio.sleep(a.token_ms / 1000)
                if up.dead:
                    log_error(f"*2 upstream prematurely closed connection while reading upstream, client: "
                              f"127.0.0.1, upstream: \"http://{up.addr}{uri}\"")
                    log_access(rid, tried, t0, 200, "POST", uri)
                    request.transport.close()
                    return resp
                await send({**base, "choices": [{"index": 0, "delta": {"content": t},
                                                 "logprobs": {"content": [lp_entry(t, lp)]},
                                                 "finish_reason": None}], "usage": None})
            await send({**base, "choices": [{"index": 0, "delta": {}, "logprobs": None,
                                             "finish_reason": "stop"}], "usage": None})
            if (body.get("stream_options") or {}).get("include_usage"):
                await send({**base, "choices": [], "usage": {"prompt_tokens": 300,
                                                             "completion_tokens": len(toks),
                                                             "total_tokens": 300 + len(toks)}})
            await resp.write(b"data: [DONE]\n\n")
            await resp.write_eof()
            log_access(rid, tried, t0, 200, "POST", uri)
            return resp
        finally:
            up.sem.release()
            up.active -= 1

    async def ctl(request):
        u = by_port[request.query["up"]]
        if request.match_info["op"] == "kill":
            u.dead = True
        else:
            u.dead, u.down_until = False, 0.0
        return web.json_response({"addr": u.addr, "dead": u.dead, "t": time.time()})

    app = web.Application()
    app.router.add_get("/v1/models", models)
    app.router.add_post("/v1/chat/completions", chat)
    app.router.add_post("/_ctl/{op}", ctl)
    return app


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=18080)
    ap.add_argument("--key", default="test-key")
    ap.add_argument("--slots", type=int, default=2)
    ap.add_argument("--token-ms", type=float, default=5)
    ap.add_argument("--slow-s", type=float, default=3)
    ap.add_argument("--fail-timeout", type=float, default=30)
    ap.add_argument("--access-log", required=True)
    ap.add_argument("--error-log", required=True)
    a = ap.parse_args()
    web.run_app(make_app(a), host="127.0.0.1", port=a.port, print=None, access_log=None)


if __name__ == "__main__":
    main()
