"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";

const FINAL = ["OK", "WARN", "ALERT", "INVALID", "ERROR"];

/** Live reply draft over SSE: the text grows chunk by chunk while the model is still answering. */
export default function ReplyDraft({
  itemId, initialStatus, initialReply, initialTtft,
}: { itemId: string; initialStatus: string; initialReply: string; initialTtft: number | null }) {
  const router = useRouter();
  const [status, setStatus] = useState(initialStatus);
  const [reply, setReply] = useState(initialReply);
  const [ttft, setTtft] = useState<number | null>(initialTtft);
  const [chunks, setChunks] = useState(0);
  const [copied, setCopied] = useState(false);
  const [stream, setStream] = useState("idle"); // idle → open (first snapshot received) → closed

  useEffect(() => {
    if (FINAL.includes(initialStatus)) return;
    const es = new EventSource(`/api/items/${itemId}/stream`);
    const take = (e: MessageEvent) => JSON.parse(e.data) as { status?: string; reply?: string | null; ttftMs?: number | null };
    es.addEventListener("snapshot", (e) => {
      const d = take(e as MessageEvent);
      setStream("open");
      if (d.status) setStatus(d.status);
      if (d.reply) setReply(d.reply);
      if (d.ttftMs) setTtft(d.ttftMs);
    });
    es.addEventListener("attempt", () => {
      setStatus("PROCESSING");
      setReply("");
    });
    es.addEventListener("draft", (e) => {
      const d = take(e as MessageEvent);
      setStatus("PROCESSING");
      setReply(d.reply ?? "");
      if (d.ttftMs) setTtft(d.ttftMs);
      setChunks((n) => n + 1);
    });
    es.addEventListener("done", (e) => {
      const d = take(e as MessageEvent);
      es.close();
      setStream("closed");
      if (d.reply != null) setReply(d.reply);
      if (d.ttftMs) setTtft(d.ttftMs);
      if (d.status) setStatus(d.status);
      router.refresh();
    });
    return () => es.close();
  }, [itemId, initialStatus, router]);

  return (
    <div>
      <p data-testid="item-status" data-status={status}>
        สถานะ <span className={`badge b-${status}`}>{status}</span>
        {!FINAL.includes(status) && <span className="hint"> · กำลังสตรีมคำตอบร่าง ({chunks} chunk)</span>}
      </p>
      <h3 style={{ margin: "14px 0 6px" }}>คำตอบร่าง</h3>
      <pre data-testid="reply-draft" data-ttft-ms={ttft ?? ""} data-stream={stream} className="draft">{reply}</pre>
      <div className="row">
        <button className="small" data-testid="reply-copy" disabled={!FINAL.includes(status) || !reply}
          onClick={async () => {
            await navigator.clipboard.writeText(reply);
            setCopied(true);
          }}>
          คัดลอกคำตอบร่าง
        </button>
        {copied && <span className="hint" data-testid="reply-copied">คัดลอกแล้ว</span>}
        <span className="hint">เวลาถึง chunk แรก (TTFT): {ttft ?? "-"} ms</span>
      </div>
    </div>
  );
}
