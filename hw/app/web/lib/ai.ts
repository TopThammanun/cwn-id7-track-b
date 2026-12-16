import { buildMessages } from "./prompt";

export interface TokenLogprob {
  token: string;
  logprob: number;
}

export interface ChatRaw {
  text: string;
  logprobs: TokenLogprob[]; // top-1 logprobs of the tokens that make up the category value
  completion_tokens: number;
}

export interface ParsedAnswer {
  category: string;
  intent: string;
  conf_pct: number;
  reply_len: number;
}

export interface AiResult {
  ok: boolean;
  httpStatus: number; // 0 = no HTTP response (connection error / timeout / broken stream)
  upstream: string | null;
  requestId: string | null;
  raw: ChatRaw | null;
  answer: ParsedAnswer | null;
  reply: string | null;
  ttftMs: number | null;
  error: string | null;
}

const TIMEOUT_MS = 60_000; // G5: more than 60 s (to the last chunk) counts as a failed attempt

/** The reply value seen so far in a partial JSON text such as {"category": "X", "intent": "y", "reply": "abc */
export function partialReply(text: string): string {
  const m = text.match(/"reply"\s*:\s*"((?:[^"\\]|\\.)*)/);
  if (!m) return "";
  return m[1].replace(/\\(["\\/bfnrt]|u[0-9a-fA-F]{4})/g, (_, e: string) => {
    if (e.startsWith("u")) return String.fromCharCode(parseInt(e.slice(1), 16));
    return ({ b: "\b", f: "\f", n: "\n", r: "\r", t: "\t" } as Record<string, string>)[e] ?? e;
  });
}

/**
 * answer from the model text + per-token logprobs (README: conf = exp(sum of logprobs of the
 * tokens of the main answer field) · conf_pct = floor(conf × 100)). null when the JSON is unusable.
 */
export function parseAnswer(text: string, tokens: TokenLogprob[]): { answer: ParsedAnswer; spanTokens: TokenLogprob[] } | null {
  // the whole answer must be ONE JSON object (same rule as hw/app/ai/common/parse.py)
  let obj: { category?: unknown; intent?: unknown; reply?: unknown };
  try {
    obj = JSON.parse(text.trim());
  } catch {
    return null;
  }
  if (!obj || typeof obj !== "object" || Array.isArray(obj)) return null;
  if (typeof obj.category !== "string" || typeof obj.intent !== "string" || typeof obj.reply !== "string") return null;

  const m = text.match(/"category"\s*:\s*"/);
  let spanTokens: TokenLogprob[] = [];
  if (m && m.index !== undefined) {
    const vStart = m.index + m[0].length;
    const close = text.indexOf('"', vStart);
    const vEnd = close < 0 ? vStart : close;
    let pos = 0;
    for (const t of tokens) {
      const tStart = pos;
      const tEnd = pos + t.token.length;
      pos = tEnd;
      if (tEnd > vStart && tStart < vEnd) spanTokens.push(t);
    }
    if (vEnd === vStart) spanTokens = [];
  }
  if (spanTokens.length === 0) return null; // no logprobs for the category value -> failed attempt
  const sum = spanTokens.reduce((s, t) => s + t.logprob, 0);
  const conf = Math.exp(sum);
  const confPct = Math.max(0, Math.min(100, Math.floor(conf * 100))); // README: conf_pct = floor(conf × 100)
  return {
    answer: {
      category: obj.category.trim().toUpperCase(),
      intent: obj.intent.trim().toLowerCase(),
      conf_pct: confPct,
      reply_len: [...obj.reply.trim()].length,
    },
    spanTokens,
  };
}

/**
 * One attempt: Dispatcher -> NGINX -> vLLM (OpenAI-compatible, stream: true). onDelta gets the
 * growing reply draft for the SSE view. Success = HTTP 200, stream ends with [DONE], JSON parses.
 */
export async function chat(
  text: string,
  attempt: number,
  onDelta: (reply: string, ttftMs: number) => void,
): Promise<AiResult> {
  const base = (process.env.AI_BASE_URL || "http://nginx:8080").replace(/\/$/, "");
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), TIMEOUT_MS);
  const sent = Date.now();
  let upstream: string | null = null;
  let requestId: string | null = null;
  let ttftMs: number | null = null;
  const fail = (httpStatus: number, error: string): AiResult => ({
    ok: false, httpStatus, upstream, requestId, raw: null, answer: null, reply: null, ttftMs, error,
  });
  try {
    const res = await fetch(`${base}/v1/chat/completions`, {
      method: "POST",
      signal: ctrl.signal,
      headers: {
        Authorization: `Bearer ${process.env.AI_API_KEY || ""}`,
        "Content-Type": "application/json",
        Accept: "text/event-stream",
        "X-Attempt": String(attempt),
      },
      body: JSON.stringify({
        model: process.env.AI_MODEL || "triage",
        messages: buildMessages(text),
        stream: true,
        temperature: 0,
        max_tokens: 256,
        logprobs: true,
        top_logprobs: 1,
        stream_options: { include_usage: true },
      }),
    });
    upstream = res.headers.get("x-upstream");
    requestId = res.headers.get("x-request-id");
    if (res.status !== 200 || !res.body) {
      await res.text().catch(() => "");
      return fail(res.status, `HTTP ${res.status}`);
    }

    const decoder = new TextDecoder();
    const reader = res.body.getReader();
    let buf = "";
    let content = "";
    let done = false;
    let completionTokens = 0;
    const tokens: TokenLogprob[] = [];
    let lastReply = "";
    while (!done) {
      const { value, done: eof } = await reader.read();
      if (eof) break;
      buf += decoder.decode(value, { stream: true });
      let nl: number;
      while ((nl = buf.indexOf("\n")) >= 0) {
        const line = buf.slice(0, nl).trim();
        buf = buf.slice(nl + 1);
        if (!line.startsWith("data:")) continue;
        const data = line.slice(5).trim();
        if (data === "[DONE]") {
          done = true;
          break;
        }
        let evt: {
          choices?: Array<{ delta?: { content?: string }; logprobs?: { content?: TokenLogprob[] } | null }>;
          usage?: { completion_tokens?: number };
        };
        try {
          evt = JSON.parse(data);
        } catch {
          continue;
        }
        if (evt.usage?.completion_tokens) completionTokens = evt.usage.completion_tokens;
        const ch = evt.choices?.[0];
        const piece = ch?.delta?.content ?? "";
        if (ch?.logprobs?.content) {
          for (const t of ch.logprobs.content) tokens.push({ token: t.token, logprob: t.logprob });
        }
        if (piece) {
          if (ttftMs === null) ttftMs = Math.max(1, Date.now() - sent);
          content += piece;
          const reply = partialReply(content);
          if (reply !== lastReply) {
            lastReply = reply;
            onDelta(reply, ttftMs);
          }
        }
      }
    }
    if (!done) return fail(0, "stream ended before [DONE]");
    const parsed = parseAnswer(content, tokens);
    if (!parsed) return fail(200, "model output is not the expected JSON");
    return {
      ok: true,
      httpStatus: 200,
      upstream,
      requestId,
      raw: { text: content, logprobs: parsed.spanTokens, completion_tokens: completionTokens || tokens.length },
      answer: parsed.answer,
      reply: partialReply(content),
      ttftMs,
      error: null,
    };
  } catch (err) {
    return fail(0, ctrl.signal.aborted ? "timeout > 60 s" : `connect: ${(err as Error).message}`);
  } finally {
    clearTimeout(timer);
  }
}
