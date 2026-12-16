// SupportTriage rules · single source of truth for mock mode and GPU mode.
// R1–R4 come from problems/05_supporttriage.md §5, G1–G12 from the central README.
// BUG_MODE=1 plants 3 boundary bugs (see docs/BUGS-SECRET.md); everything else is identical.

export type FinalStatus = "OK" | "WARN" | "ALERT" | "INVALID";
export type Status = "QUEUED" | "PROCESSING" | FinalStatus | "ERROR";
export const FINAL_STATUSES: FinalStatus[] = ["OK", "WARN", "ALERT", "INVALID"];

const SEVERITY: Record<FinalStatus, number> = { OK: 0, WARN: 1, ALERT: 2, INVALID: 3 };

export const CATEGORIES = [
  "ACCOUNT", "ORDER", "REFUND", "CONTACT", "INVOICE", "PAYMENT",
  "FEEDBACK", "DELIVERY", "SHIPPING", "SUBSCRIPTION", "CANCEL",
] as const;
export const MONEY_CATEGORIES = ["CANCEL", "REFUND", "PAYMENT"];

export const MAX_ITEMS = 30; // G1
export const MAX_TEXT_CHARS = 500; // G2
export const PENDING_LIMIT = 200; // G6
export const MAX_URGENT_STREAK = 4; // G4
export const MAX_ATTEMPTS = 3; // G5
export const MIN_REASON_CHARS = 10; // G8
export const RED_BELOW_TENTHS = 600; // G10: ok rate < 60.0 -> red

export function bugMode(): boolean {
  return process.env.BUG_MODE === "1";
}

export function codePoints(s: string): number {
  return [...s.trim()].length;
}

const MOCK_PREFIX = /^\[\[[^\]]*\]\] ?/;

/** Customer text without the mock-mode prefix "[[CAT:conf:len]] " (not counted in L nor in the 500 limit). */
export function customerText(line: string): string {
  return line.trim().replace(MOCK_PREFIX, "").trim();
}

export interface Answer {
  category: string;
  intent: string;
  conf_pct: number;
  reply_len: number;
}

/** R1–R4 + G7 (INVALID > ALERT > WARN > OK). L = code points of the customer text after trimming. */
export function evaluate(a: Answer, text: string, bug = bugMode()): { status: FinalStatus; reasons: string[] } {
  const L = codePoints(customerText(text));
  const known = (CATEGORIES as readonly string[]).includes(a.category);
  const money = MONEY_CATEGORIES.includes(a.category);
  const hits: Array<[FinalStatus, string]> = [];

  if (L < 5) hits.push(["INVALID", `R4 L=${L}`]);
  if (!known) hits.push(["INVALID", `R4 category ${a.category || "(none)"}`]);

  if (money) {
    const sure = bug ? a.conf_pct > 75 : a.conf_pct >= 75;
    hits.push([sure ? "ALERT" : "WARN", `R1 ${a.category} conf=${a.conf_pct}`]);
  } else if (known) {
    const unsure = bug ? a.conf_pct <= 60 : a.conf_pct < 60;
    hits.push([unsure ? "WARN" : "OK", `R2 ${a.category} conf=${a.conf_pct}`]);
  }
  if (a.reply_len < 20) hits.push(["WARN", `R3 reply_len=${a.reply_len}`]);

  let status: FinalStatus = "OK";
  for (const [s] of hits) if (SEVERITY[s] > SEVERITY[status]) status = s;
  const reasons = hits.filter(([s]) => s === status).map(([, r]) => r);
  return { status, reasons };
}

/** G1 + G2 for one submission: 1–30 lines, each 1–500 code points (prefix excluded), no blank line. */
export function splitLines(text: string): { lines: string[] } | { error: string } {
  // one trailing line break (Enter after the last message) is not a blank line; any other empty line is
  const normalized = text.replace(/\r\n?/g, "\n").replace(/\n$/, "");
  if (normalized.trim() === "") return { error: "ต้องมีข้อความอย่างน้อย 1 บรรทัด (G1)" };
  const lines = normalized.split("\n");
  if (lines.length > MAX_ITEMS) {
    return { error: `ส่งได้ไม่เกิน ${MAX_ITEMS} ข้อความต่อชุด แต่ชุดนี้มี ${lines.length} ข้อความ (G1)` };
  }
  for (let i = 0; i < lines.length; i += 1) {
    const n = codePoints(customerText(lines[i]));
    if (n === 0) return { error: `บรรทัดที่ ${i + 1} ว่าง — ปฏิเสธทั้งชุด (G2)` };
    if (n > MAX_TEXT_CHARS) return { error: `บรรทัดที่ ${i + 1} ยาว ${n} ตัวอักษร เกิน 500 — ปฏิเสธทั้งชุด (G2)` };
  }
  return { lines: lines.map((l) => l.trim()) };
}

/** G3: an urgent batch may hold at most 5 items. */
export function maxUrgentItems(): number {
  return 5;
}

/** G6: a normal batch of n is accepted when P + n <= 200. */
export function overPendingLimit(pending: number, n: number, bug = bugMode()): boolean {
  return bug ? pending + n >= PENDING_LIMIT : pending + n > PENDING_LIMIT;
}

export function retryAfterSeconds(pending: number, n: number): number {
  return Math.max(60, Math.ceil((pending + n - PENDING_LIMIT) / 8) * 60);
}

/** G8: reason must be at least 10 Unicode code points after trimming. */
export function reasonOk(reason: string): boolean {
  return codePoints(reason) >= MIN_REASON_CHARS;
}

/** G9: OK / (OK + WARN + ALERT) × 100 rounded half up to 1 decimal, as integer tenths (null = NA). */
export function okRateTenths(ok: number, warn: number, alert: number): number | null {
  const d = ok + warn + alert;
  if (d === 0) return null;
  return Math.floor((2 * 1000 * ok + d) / (2 * d));
}

export function formatRate(tenths: number | null): string {
  if (tenths === null) return "NA";
  return `${Math.floor(tenths / 10)}.${tenths % 10}`;
}

/** G10: red when the rate is below 60.0 (compared in integer tenths). */
export function isRed(tenths: number | null): boolean {
  return tenths !== null && tenths < RED_BELOW_TENTHS;
}
