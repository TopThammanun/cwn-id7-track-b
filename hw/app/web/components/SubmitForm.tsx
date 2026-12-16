"use client";

import { useState, type FormEvent } from "react";

export default function SubmitForm() {
  const [text, setText] = useState("");
  const [urgent, setUrgent] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setSuccess(null);
    setBusy(true);
    try {
      const r = await fetch("/api/batches", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text, urgent }),
      });
      const body = await r.json().catch(() => ({}));
      if (!r.ok) {
        const retry = r.headers.get("Retry-After");
        setError((body.error || `ส่งไม่สำเร็จ (HTTP ${r.status})`) + (retry ? ` · Retry-After: ${retry}` : ""));
        return;
      }
      setSuccess(`รับชุดที่ ${body.batchId} แล้ว ${body.items} ข้อความ${body.urgent ? " (ด่วน)" : ""} · ดูผลที่หน้า "ผลการจัดหมวด"`);
    } catch {
      setError("เชื่อมต่อเซิร์ฟเวอร์ไม่ได้");
    } finally {
      setBusy(false);
    }
  }

  const lines = text.replace(/\r\n?/g, "\n").replace(/\n$/, "");
  const count = lines.trim() === "" ? 0 : lines.split("\n").length;

  return (
    <form onSubmit={onSubmit}>
      <label htmlFor="submit-text">ข้อความลูกค้า (1 บรรทัด = 1 ข้อความ)</label>
      <textarea id="submit-text" data-testid="submit-text" value={text} onChange={(e) => setText(e.target.value)}
        placeholder={"where is my order {{Order Number}}?\nI want a refund for my last purchase"} />
      <div className="row" style={{ marginTop: 10 }}>
        <span className="hint">{count} ข้อความ</span>
        <label className="row" style={{ gap: 6, fontWeight: 400 }}>
          <input type="checkbox" data-testid="submit-urgent" checked={urgent} onChange={(e) => setUrgent(e.target.checked)} />
          ด่วน (ลูกค้ารอสายในแชต)
        </label>
        <button className="primary" type="submit" data-testid="submit-send" disabled={busy}>
          {busy ? "กำลังส่ง…" : "ส่งชุดนี้"}
        </button>
      </div>
      {error && <div className="error" data-testid="submit-error">{error}</div>}
      {success && <div className="success" data-testid="submit-success">{success}</div>}
    </form>
  );
}
