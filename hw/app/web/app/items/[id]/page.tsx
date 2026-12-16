import { notFound, redirect } from "next/navigation";
import ReplyDraft from "@/components/ReplyDraft";
import { requirePage } from "@/lib/auth";
import { q } from "@/lib/db";
import { getItem, itemExists } from "@/lib/items";

export const dynamic = "force-dynamic";

export default async function ItemPage({ params }: { params: Promise<{ id: string }> }) {
  const user = await requirePage(["staff", "reviewer"]);
  const { id } = await params;
  const item = await getItem(user, id);
  if (!item) {
    if (await itemExists(id)) redirect("/login?denied=1"); // G12: another unit's item
    notFound();
  }
  const history = await q<{ from: string; to: string; reason: string; username: string; at: string }>(
    `SELECT from_status AS "from", to_status AS "to", reason, username,
            to_char(created_at AT TIME ZONE 'Asia/Bangkok', 'YYYY-MM-DD HH24:MI:SS') AS at
       FROM overrides WHERE item_id = $1 ORDER BY id`,
    [id],
  );

  return (
    <>
      <h1>ข้อความ #{item.id} · ลำดับ {item.item} ในชุด</h1>
      <div className="detail">
        <div className="card">
          <h3 style={{ marginTop: 0 }}>ข้อความลูกค้า</h3>
          <pre className="draft">{item.text}</pre>
          <ReplyDraft itemId={item.id} initialStatus={item.status} initialReply={item.reply ?? ""} initialTtft={item.ttftMs} />
        </div>
        <div className="card">
          {item.overridden && (
            <p>ป้ายเดิมของระบบ <span className={`badge b-${item.originalStatus}`}>{item.originalStatus}</span></p>
          )}
          {item.answer && (
            <p className="counts">
              <span>หมวด <b>{item.answer.category}</b></span>
              <span>เจตนา <b>{item.answer.intent}</b></span>
              <span>ความมั่นใจ <b>{item.answer.conf_pct}</b></span>
              <span>ยาวคำตอบ <b>{item.answer.reply_len}</b></span>
            </p>
          )}
          <p className="hint">{item.reasons ?? item.error ?? ""}</p>
          <p className="mono">
            {item.urgent ? "ด่วน · " : ""}seq {item.seq ?? "-"} · ส่ง {item.attempts} ครั้ง · {item.upstream ?? "-"}
            <br />request {item.requestId ?? "-"}
          </p>
          {history.length > 0 && (
            <>
              <h3>ประวัติการแก้ป้าย</h3>
              <ul data-testid="override-history">
                {history.map((h, i) => (
                  <li key={i} data-testid="override-entry" data-from={h.from} data-to={h.to} data-user={h.username}
                    data-at={h.at} data-reason={h.reason}>
                    {h.at} · {h.username}: {h.from} → {h.to} · “{h.reason}”
                  </li>
                ))}
              </ul>
            </>
          )}
          <p><a href="/results">กลับไปหน้าผล</a></p>
        </div>
      </div>
    </>
  );
}
