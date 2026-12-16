import { NextResponse } from "next/server";
import { requireApi } from "@/lib/auth";
import { bus } from "@/lib/bus";
import { draftOf } from "@/lib/dispatcher";
import { getItem, itemExists } from "@/lib/items";

export const dynamic = "force-dynamic";
export const runtime = "nodejs";

const FINAL = ["OK", "WARN", "ALERT", "INVALID", "ERROR"];

/**
 * SSE (web -> browser): first a snapshot of the item, then one "draft" event per growing reply
 * chunk coming from the Dispatcher's stream, then "done" with the final status.
 */
export async function GET(req: Request, ctx: { params: Promise<{ id: string }> }) {
  const user = await requireApi(["staff", "reviewer"]);
  if (user instanceof NextResponse) return user;
  const { id } = await ctx.params;
  const item = await getItem(user, id);
  if (!item) {
    const forbidden = await itemExists(id);
    return NextResponse.json({ error: forbidden ? "ไม่มีสิทธิ์ดูรายการนี้" : "ไม่พบรายการ" }, { status: forbidden ? 403 : 404 });
  }

  const enc = new TextEncoder();
  let cleanup = () => {};
  const stream = new ReadableStream<Uint8Array>({
    async start(controller) {
      let closed = false;
      const send = (event: string, data: unknown) => {
        if (closed) return;
        try {
          controller.enqueue(enc.encode(`event: ${event}\ndata: ${JSON.stringify(data)}\n\n`));
        } catch {
          closed = true;
        }
      };
      const close = () => {
        if (closed) return;
        closed = true;
        cleanup();
        try {
          controller.close();
        } catch {
          /* already closed */
        }
      };
      const onEvent = (e: { type: string; reply?: string | null; ttftMs?: number | null; status?: string; attempt?: number }) => {
        if (e.type === "draft") send("draft", { reply: e.reply, ttftMs: e.ttftMs });
        else if (e.type === "attempt") send("attempt", { attempt: e.attempt });
        else if (e.type === "done") {
          send("done", { status: e.status, reply: e.reply, ttftMs: e.ttftMs });
          close();
        }
      };
      const ping = setInterval(() => send("ping", {}), 15000);
      cleanup = () => {
        clearInterval(ping);
        bus().off(`item:${id}`, onEvent);
      };
      bus().on(`item:${id}`, onEvent);
      req.signal.addEventListener("abort", close);

      // read again after subscribing so a result stored in between is not missed
      const now = (await getItem(user, id)) ?? item;
      const live = draftOf(id);
      send("snapshot", {
        status: now.status,
        reply: live?.reply ?? now.reply ?? "",
        ttftMs: live?.ttftMs ?? now.ttftMs,
      });
      if (FINAL.includes(now.status)) {
        send("done", { status: now.status, reply: now.reply, ttftMs: now.ttftMs });
        close();
      }
    },
    cancel() {
      cleanup();
    },
  });

  return new Response(stream, {
    headers: {
      "Content-Type": "text/event-stream; charset=utf-8",
      "Cache-Control": "no-cache, no-transform",
      Connection: "keep-alive",
      "X-Accel-Buffering": "no",
    },
  });
}
