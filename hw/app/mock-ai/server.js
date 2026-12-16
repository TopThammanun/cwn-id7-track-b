// mock-ai · SupportTriage · same API as vLLM (POST /v1/chat/completions, OpenAI-compatible SSE)
// The result comes from a prefix in the customer text: "[[CATEGORY:conf_pct:reply_len]] text".
// No prefix = ORDER:90:120 · intent = first intent of the category · reply = "x" × reply_len streamed
// 10 characters per chunk every 100 ms · logprob of the category token = ln((conf_pct + 0.5) / 100).
// "poison" in the text -> HTTP 500 every time · "fail1" / "fail2" -> HTTP 500 while X-Attempt <= 1 / 2
// "hold<seconds>" (e.g. hold50) -> start answering that many seconds later (keeps the item PROCESSING, < 60 s).
const http = require("node:http");
const crypto = require("node:crypto");

const PORT = Number(process.env.PORT || 8001);
const NAME = process.env.MOCK_NAME || `mock-${PORT}`;
const DELAY_MS = Number(process.env.MOCK_DELAY_MS || 200);
const CHUNK_MS = 100;

const FIRST_INTENT = {
  ACCOUNT: "create_account",
  ORDER: "cancel_order",
  REFUND: "check_refund_policy",
  CONTACT: "contact_customer_service",
  INVOICE: "check_invoice",
  PAYMENT: "check_payment_methods",
  FEEDBACK: "complaint",
  DELIVERY: "delivery_options",
  SHIPPING: "change_shipping_address",
  SUBSCRIPTION: "newsletter_subscription",
  CANCEL: "check_cancellation_fee",
};

function parsePrefix(text) {
  const m = String(text).trim().match(/^\[\[([^:\]]+):(\d+):(\d+)\]\]/);
  if (!m) return { category: "ORDER", conf: 90, replyLen: 120 };
  return { category: m[1], conf: Math.min(100, Number(m[2])), replyLen: Number(m[3]) };
}

function lp(conf) {
  if (conf >= 100) return 0;
  return Math.log((conf + 0.5) / 100);
}

function plan(text) {
  const { category, conf, replyLen } = parsePrefix(text);
  const intent = FIRST_INTENT[category.toUpperCase()] || "unknown";
  const pieces = [
    { content: '{"category": "', logprob: -0.0001 },
    { content: category, logprob: lp(conf) },
    { content: `", "intent": "${intent}", "reply": "`, logprob: -0.0002 },
  ];
  const reply = "x".repeat(replyLen);
  for (let i = 0; i < reply.length; i += 10) pieces.push({ content: reply.slice(i, i + 10), logprob: -0.01, slow: true });
  pieces.push({ content: '"}', logprob: -0.0001 });
  return pieces;
}

function chunk(id, model, delta, logprobs, finish) {
  return {
    id,
    object: "chat.completion.chunk",
    created: Math.floor(Date.now() / 1000),
    model,
    choices: [{ index: 0, delta, logprobs, finish_reason: finish }],
  };
}

function lpBlock(p) {
  return { content: [{ token: p.content, logprob: p.logprob, top_logprobs: [{ token: p.content, logprob: p.logprob }] }] };
}

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

const server = http.createServer((req, res) => {
  if (req.method === "GET" && (req.url === "/health" || req.url === "/v1/models")) {
    res.writeHead(200, { "Content-Type": "application/json" });
    return res.end(JSON.stringify({ status: "ok", name: NAME, data: [{ id: "triage" }] }));
  }
  if (req.method !== "POST" || req.url !== "/v1/chat/completions") {
    res.writeHead(404, { "Content-Type": "application/json" });
    return res.end(JSON.stringify({ error: "not found" }));
  }
  const chunks = [];
  req.on("data", (c) => chunks.push(c));
  req.on("end", async () => {
    let body;
    try {
      body = JSON.parse(Buffer.concat(chunks).toString("utf8"));
    } catch {
      res.writeHead(400, { "Content-Type": "application/json" });
      return res.end(JSON.stringify({ error: "invalid json" }));
    }
    const user = [...(body.messages || [])].reverse().find((m) => m.role === "user");
    const text = String(user?.content ?? "");
    const attempt = Number(req.headers["x-attempt"] || 1);
    const model = String(body.model || "triage");
    const id = "chatcmpl-" + crypto.randomBytes(8).toString("hex");
    const lower = text.toLowerCase();
    const hold = /hold(\d{1,2})/.exec(lower);
    await sleep(DELAY_MS + (hold ? Number(hold[1]) * 1000 : 0));
    if (lower.includes("poison") || (lower.includes("fail1") && attempt <= 1) || (lower.includes("fail2") && attempt <= 2)) {
      res.writeHead(500, { "Content-Type": "application/json" });
      return res.end(JSON.stringify({ error: `mock failure (attempt ${attempt})` }));
    }
    const pieces = plan(text);
    const completionTokens = pieces.length;

    if (!body.stream) {
      const content = pieces.map((p) => p.content).join("");
      res.writeHead(200, { "Content-Type": "application/json" });
      return res.end(JSON.stringify({
        id, object: "chat.completion", model,
        choices: [{ index: 0, message: { role: "assistant", content },
          logprobs: { content: pieces.map((p) => lpBlock(p).content[0]) }, finish_reason: "stop" }],
        usage: { prompt_tokens: 300, completion_tokens: completionTokens, total_tokens: 300 + completionTokens },
      }));
    }

    res.writeHead(200, { "Content-Type": "text/event-stream", "Cache-Control": "no-cache", Connection: "keep-alive" });
    let closed = false;
    res.on("close", () => { closed = true; });
    const send = (obj) => !closed && res.write(`data: ${JSON.stringify(obj)}\n\n`);
    send(chunk(id, model, { role: "assistant", content: "" }, null, null));
    for (const p of pieces) {
      if (closed) return;
      if (p.slow) await sleep(CHUNK_MS);
      send(chunk(id, model, { content: p.content }, body.logprobs ? lpBlock(p) : null, null));
    }
    send(chunk(id, model, {}, null, "stop"));
    if (body.stream_options?.include_usage) {
      send({ id, object: "chat.completion.chunk", model, choices: [],
        usage: { prompt_tokens: 300, completion_tokens: completionTokens, total_tokens: 300 + completionTokens } });
    }
    if (!closed) res.end("data: [DONE]\n\n");
  });
});

server.keepAliveTimeout = 65000;
server.listen(PORT, "127.0.0.1", () => console.log(`${NAME} listening on 127.0.0.1:${PORT} delay=${DELAY_MS}ms`));
process.on("SIGTERM", () => server.close(() => process.exit(0)));
