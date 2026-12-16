import { NextResponse } from "next/server";
import { tx } from "@/lib/db";
import { requireApi } from "@/lib/auth";
import { wakeDispatcher } from "@/lib/dispatcher";
import { maxUrgentItems, overPendingLimit, retryAfterSeconds, splitLines } from "@/lib/rules";

export const dynamic = "force-dynamic";

const reject = (status: number, error: string, headers?: Record<string, string>) =>
  NextResponse.json({ error }, { status, headers });

/** Submit one batch of customer messages ({"text": "...", "urgent": bool}, 1 line = 1 message). */
export async function POST(req: Request) {
  const user = await requireApi(["staff"]);
  if (user instanceof NextResponse) return user;

  let body: { text?: unknown; urgent?: unknown };
  try {
    const ct = req.headers.get("content-type") || "";
    if (ct.includes("application/json")) body = await req.json();
    else {
      const f = await req.formData();
      body = { text: f.get("text") ?? "", urgent: f.get("urgent") };
    }
  } catch {
    return reject(400, "ข้อมูลไม่ถูกต้อง");
  }
  if (!body || typeof body !== "object" || typeof body.text !== "string") return reject(400, "text ต้องเป็นข้อความ (1 บรรทัด = 1 ข้อความ)");
  const urgent = body.urgent === true || ["true", "on", "1", "yes"].includes(String(body.urgent ?? "").toLowerCase());

  // G1 · 1–30 lines, G2 · 1–500 code points per line, no blank line — any problem rejects the whole batch
  const split = splitLines(body.text);
  if ("error" in split) return reject(400, split.error);
  const lines = split.lines;
  const n = lines.length;
  // G3 · urgent batch at most 5
  if (urgent && n > maxUrgentItems()) return reject(400, `ชุดด่วนส่งได้ไม่เกิน 5 ข้อความ แต่ชุดนี้มี ${n} ข้อความ (G3)`);

  const result = await tx(async (c) => {
    await c.query("SELECT pg_advisory_xact_lock(42)");
    if (!urgent) {
      // G6 · P = normal items QUEUED + PROCESSING in the whole system
      const p = await c.query<{ n: string }>(
        "SELECT count(*) AS n FROM items WHERE NOT urgent AND status IN ('QUEUED', 'PROCESSING')",
      );
      const pending = Number(p.rows[0].n);
      if (overPendingLimit(pending, n)) return { rejected: true as const, pending, retry: retryAfterSeconds(pending, n) };
    }
    const b = await c.query<{ id: string }>(
      "INSERT INTO batches (user_id, unit, urgent, item_count) VALUES ($1, $2, $3, $4) RETURNING id",
      [user.id, user.unit, urgent, n],
    );
    const batchId = b.rows[0].id;
    const ins = await c.query<{ id: string }>(
      `INSERT INTO items (batch_id, unit, urgent, item_name, position, content_text)
       SELECT $1, $2, $3, (t.ord)::text, t.ord, t.line
         FROM unnest($4::text[]) WITH ORDINALITY AS t(line, ord)
        ORDER BY t.ord
       RETURNING id`,
      [batchId, user.unit, urgent, lines],
    );
    return { rejected: false as const, batchId, count: ins.rowCount ?? n };
  });

  if (result.rejected) {
    return reject(
      429,
      `คิวงานปกติเต็ม: ค้างอยู่ ${result.pending} ข้อความ + ชุดนี้ ${n} ข้อความ เกิน 200 · ลองใหม่ใน ${result.retry} วินาที (G6)`,
      { "Retry-After": String(result.retry) },
    );
  }
  wakeDispatcher();
  return NextResponse.json({ batchId: result.batchId, items: result.count, urgent }, { status: 201 });
}
