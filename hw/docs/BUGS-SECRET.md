# BUGS-SECRET · 3 บั๊กของโหมด `BUG_MODE=1` · ข้อ 5 SupportTriage (แทร็ก B)

> [!CAUTION]
> **เอกสารลับสำหรับระยะ D5 (Bug Hunt) และ V17** · ผู้รันชุดทดสอบในระยะ D5 ต้องรันกับเว็บที่เปิด `BUG_MODE=1` **ก่อน** เปิดอ่านไฟล์นี้ · ห้ามมีคำใบ้ของบั๊กในหน้าเว็บ ล็อก หรือข้อความตอบกลับของ API

**กติกาที่เลือก:** 3 ข้อจากกลุ่มที่โจทย์อนุญาต (R1–R4 · G3–G6) คือ **R1** · **R2** · **G6** · ทุกข้อผิดเฉพาะ **จุดเท่ากับเส้น** (`>=` กลายเป็น `>` · `<` กลายเป็น `<=` · `<=` กลายเป็น `<`) · จุดต่ำกว่าเส้นและสูงกว่าเส้นยังถูก ระบบจึงดูปกติในการใช้งานทั่วไป (V1 ยังผ่าน)

**การเปิดบั๊ก:** ตั้ง `BUG_MODE=1` ใน `hw/app/.env` แล้ว `docker compose up -d` (container `web` อ่านค่าครั้งเดียวตอนเริ่ม) · `BUG_MODE=0` หรือไม่ตั้ง = ทำงานถูกทุกกติกา · ค่าคงที่และตัวเลือกบั๊กอยู่ใน `hw/app/web/lib/rules.ts` ไฟล์เดียว

---

## สรุป 3 บั๊ก

| รหัส | กติกา | ตำแหน่งในโค้ด (`hw/app/web/`) | ถูก (`BUG_MODE=0`) | ผิด (`BUG_MODE=1`) | ค่าขอบที่เปิดโปง | Test Case / ชุดตรวจที่จับได้ |
|---|---|---|---|---|---|---|
| **BUG-01** | **R1** เรื่องเงิน | `lib/rules.ts` · ฟังก์ชัน `rules()` สาขาหมวดเงิน | หมวด `CANCEL` · `REFUND` · `PAYMENT` และ `conf_pct >= 75` → `ALERT` · `< 75` → `WARN` | `conf_pct > 75` → `ALERT` · `<= 75` → `WARN` | **`conf_pct` = 75** ได้ `WARN` แทน `ALERT` · `[[REFUND:75:120]] refund please` · `[[CANCEL:75:120]] what is the cancellation fee` · `[[PAYMENT:75:120]] card declined` (74 → `WARN` และ 76 → `ALERT` ยังถูก) | TC-R1-2 · TC-R1-4 · TC-R1-5 · ชุดตรวจผู้สอน **V2** |
| **BUG-02** | **R2** ไม่มั่นใจ | `lib/rules.ts` · ฟังก์ชัน `rules()` สาขาหมวดอื่น 8 หมวด | หมวดอื่นและ `conf_pct < 60` → `WARN` · `>= 60` → `OK` | `conf_pct <= 60` → `WARN` · `> 60` → `OK` | **`conf_pct` = 60** ได้ `WARN` แทน `OK` · `[[ORDER:60:120]] where is it` · `[[DELIVERY:60:120]] when will it arrive` (59 → `WARN` และ 61 → `OK` ยังถูก) | TC-R2-2 · TC-R2-5 · ชุดตรวจผู้สอน **V3** |
| **BUG-03** | **G6** เพดาน 429 | `app/api/batches/route.ts` · การตรวจ G6 ในธุรกรรมที่ถือ `pg_advisory_xact_lock(42)` (ใช้ฟังก์ชันตัดสินจาก `lib/rules.ts`) | ชุดปกติรับเมื่อ `P + n <= 200` · เกิน → `429` | รับเมื่อ `P + n < 200` เท่านั้น | **`P + n` = 200** ได้ `429` + `Retry-After: 60` แทน `201` (= max(60, ⌈0 ÷ 8⌉ × 60)) · ส่ง `queue fill 200` ตอน P = 199 ถูกปฏิเสธ (199 → `201` และ 201 → `429` ยังถูก · ชุดด่วนยังรับ) | TC-G6-2 · ชุดตรวจผู้สอน **V11** ("ค้าง 200 รับ") |

---

## รูปแบบในโค้ด

```ts
// hw/app/web/lib/rules.ts
const BUG = process.env.BUG_MODE?.trim() === '1';

// BUG-01 · R1 เส้น 75: ถูก >= 75 · BUG_MODE=1 > 75
export const isMoneyAlert = (conf: number) => (BUG ? conf > 75 : conf >= 75);

// BUG-02 · R2 เส้น 60: ถูก < 60 · BUG_MODE=1 <= 60
export const isLowConfidence = (conf: number) => (BUG ? conf <= 60 : conf < 60);

// BUG-03 · G6 เพดาน 200: ถูก P + n <= 200 · BUG_MODE=1 P + n < 200
export const QUEUE_CAP = 200;
export const fitsQueueCap = (p: number, n: number) => (BUG ? p + n < QUEUE_CAP : p + n <= QUEUE_CAP);
```

```ts
// hw/app/web/app/api/batches/route.ts (ในธุรกรรมที่ถือ pg_advisory_xact_lock(42))
if (!urgent && !fitsQueueCap(P, n)) {
  const retryAfter = Math.max(60, Math.ceil((P + n - QUEUE_CAP) / 8) * 60);
  // ROLLBACK · 429 · header Retry-After
}
```

- หน้า `/submit` และ `/results` ไม่ตรวจหรือคิดสถานะซ้ำฝั่งเบราว์เซอร์ ทุกผลมาจาก `rules.ts` และ API จึงเห็นบั๊กผ่าน UI จริงเมื่อรัน Playwright
- ไม่มีบั๊กใน mock-ai · NGINX · Dispatcher · รายงาน · ตัวคิด `conf_pct` (mock ยังส่ง logprob ที่ให้ 75 และ 60 ถูกต้อง ความผิดเกิดที่กติกาของเว็บเท่านั้น)

---

## ตรวจความสอดคล้องกับ A4 · V17 · D5

1. **อยู่ในกลุ่มที่อนุญาต:** R1 · R2 อยู่ใน R1–R4 · G6 อยู่ใน G3–G6 · ครบ 3 กติกาไม่ซ้ำกัน
2. **ผิดที่ค่าขอบพอดี:** ค่าขอบที่ผิดคือ 75 (R1) · 60 (R2) · 200 (G6) ตรงกับจุด "เท่ากับเส้น" ในตารางค่าขอบของโจทย์ §5 และ README G6 · ชุดทดสอบที่ไม่ทดสอบจุดเท่ากับเส้นจะจับไม่ได้เลย
3. **ผลต่อชุดทดสอบของผู้สอน (V17 ต้องไม่ผ่าน ≥ 3 กติกา):** BUG-01 ทำให้ **V2** ผิด 1 จุด (75) · BUG-02 ทำให้ **V3** ผิด 1 จุด (60) · BUG-03 ทำให้ **V11** ไม่ผ่าน (ชุดที่ทำให้ค้างครบ 200 ถูกปฏิเสธ) → ไม่ผ่าน 3 กติกา
4. **ผลต่อชุดทดสอบของเรา (D5):** ควรมี Test Case สีแดง 6 ข้อ: TC-R1-2 · TC-R1-4 · TC-R1-5 · TC-R2-2 · TC-R2-5 · TC-G6-2 (ตาราง [TEST-DATA.md หัวข้อ 5](TEST-DATA.md)) · Test Case อื่นทั้งหมดผ่านเหมือน `BUG_MODE=0`
5. **ปิดบั๊ก:** ตั้ง `BUG_MODE=0` แล้วเริ่ม `web` ใหม่ · ทุกจุดกลับเป็นค่าในคอลัมน์ "ถูก"
