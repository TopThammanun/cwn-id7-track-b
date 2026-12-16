# BUGS-SECRET · 3 บั๊กของโหมด `BUG_MODE=1` · ข้อ 5 SupportTriage (แทร็ก B)

> [!CAUTION]
> **เอกสารลับสำหรับระยะ D5 (Bug Hunt) และ V17** · ผู้รันชุดทดสอบในระยะ D5 ต้องรันกับเว็บที่เปิด `BUG_MODE=1` **ก่อน** เปิดอ่านไฟล์นี้ · ห้ามมีคำใบ้ของบั๊กในหน้าเว็บ ล็อก หรือข้อความตอบกลับของ API

**กติกาที่เลือก:** 3 ข้อจากกลุ่มที่โจทย์อนุญาต (R1–R4 · G3–G6) คือ **R1** · **R2** · **G6** · ทุกข้อผิดเฉพาะ **จุดเท่ากับเส้น** (`>=` กลายเป็น `>` · `<` กลายเป็น `<=` · `<=` กลายเป็น `<`) · จุดต่ำกว่าเส้นและสูงกว่าเส้นยังถูก ระบบจึงดูปกติในการใช้งานทั่วไป (V1 ยังผ่าน)

**การเปิดบั๊ก:** ตั้ง `BUG_MODE=1` ใน `hw/app/.env` แล้ว `docker compose up -d` (container `web` อ่านค่าครั้งเดียวตอนเริ่ม) · `BUG_MODE=0` หรือไม่ตั้ง = ทำงานถูกทุกกติกา · ค่าคงที่และตัวเลือกบั๊กอยู่ใน `hw/app/web/lib/rules.ts` ไฟล์เดียว

---

## สรุป 3 บั๊ก

| รหัส | กติกา | ตำแหน่งในโค้ด (`hw/app/web/`) | ถูก (`BUG_MODE=0`) | ผิด (`BUG_MODE=1`) | ค่าขอบที่เปิดโปง | Test Case / ชุดตรวจที่จับได้ |
|---|---|---|---|---|---|---|
| **BUG-01** | **R1** เรื่องเงิน | `lib/rules.ts` · ฟังก์ชัน `evaluate()` สาขาหมวดเงิน | หมวด `CANCEL` · `REFUND` · `PAYMENT` และ `conf_pct >= 75` → `ALERT` · `< 75` → `WARN` | `conf_pct > 75` → `ALERT` · `<= 75` → `WARN` | **`conf_pct` = 75** ได้ `WARN` แทน `ALERT` · `[[REFUND:75:120]] refund please` · `[[CANCEL:75:120]] what is the cancellation fee` · `[[PAYMENT:75:120]] card declined` (74 → `WARN` และ 76 → `ALERT` ยังถูก) | TC-R1-2 · TC-R1-4 · TC-R1-5 (ข้อมูล TD-R1-2 · TD-R1-4 · TD-R1-5) · ชุดตรวจผู้สอน **V2** |
| **BUG-02** | **R2** ไม่มั่นใจ | `lib/rules.ts` · ฟังก์ชัน `evaluate()` สาขาหมวดอื่น 8 หมวด | หมวดอื่นและ `conf_pct < 60` → `WARN` · `>= 60` → `OK` | `conf_pct <= 60` → `WARN` · `> 60` → `OK` | **`conf_pct` = 60** ได้ `WARN` แทน `OK` · `[[ORDER:60:120]] where is it` · `[[DELIVERY:60:120]] when will it arrive` (59 → `WARN` และ 61 → `OK` ยังถูก) | TC-R2-2 (ข้อมูล TD-R2-2 · TD-R2-5) · ชุดตรวจผู้สอน **V3** |
| **BUG-03** | **G6** เพดาน 429 | `lib/rules.ts` · ฟังก์ชัน `overPendingLimit()` ที่ `app/api/batches/route.ts` เรียกในธุรกรรมที่ถือ `pg_advisory_xact_lock(42)` | ชุดปกติรับเมื่อ `P + n <= 200` · เกิน → `429` | รับเมื่อ `P + n < 200` เท่านั้น | **`P + n` = 200** ได้ `429` + `Retry-After: 60` แทน `201` (= max(60, ⌈0 ÷ 8⌉ × 60)) · ส่ง `queue fill 200` ตอน P = 199 ถูกปฏิเสธ (199 → `201` และ 201 → `429` ยังถูก · ชุดด่วนยังรับ) | TC-G6-1 ขั้น ③ (ข้อมูล TD-G6-2) · ชุดตรวจผู้สอน **V11** ("ค้าง 200 รับ") |

---

## รูปแบบในโค้ด

```ts
// hw/app/web/lib/rules.ts
export function bugMode(): boolean {
  return process.env.BUG_MODE === "1";
}

// evaluate(a, text, bug = bugMode()) · BUG-01 · R1 เส้น 75: ถูก >= 75 · BUG_MODE=1 > 75
if (money) {
  const sure = bug ? a.conf_pct > 75 : a.conf_pct >= 75;
  hits.push([sure ? "ALERT" : "WARN", `R1 ${a.category} conf=${a.conf_pct}`]);
} else if (known) {
  // BUG-02 · R2 เส้น 60: ถูก < 60 · BUG_MODE=1 <= 60
  const unsure = bug ? a.conf_pct <= 60 : a.conf_pct < 60;
  hits.push([unsure ? "WARN" : "OK", `R2 ${a.category} conf=${a.conf_pct}`]);
}

// BUG-03 · G6 เพดาน 200: ถูกปฏิเสธเมื่อ P + n > 200 · BUG_MODE=1 ปฏิเสธเมื่อ P + n >= 200
export function overPendingLimit(pending: number, n: number, bug = bugMode()): boolean {
  return bug ? pending + n >= PENDING_LIMIT : pending + n > PENDING_LIMIT;
}
```

```ts
// hw/app/web/app/api/batches/route.ts (ในธุรกรรมที่ถือ pg_advisory_xact_lock(42))
if (!urgent && overPendingLimit(pending, n)) {
  return { rejected: true, pending, retry: retryAfterSeconds(pending, n) };   // max(60, ceil((P + n − 200) / 8) × 60)
}   // → 429 · header Retry-After · ไม่มีแถวใดถูก INSERT
```

- หน้า `/submit` และ `/results` ไม่ตรวจหรือคิดสถานะซ้ำฝั่งเบราว์เซอร์ ทุกผลมาจาก `rules.ts` และ API จึงเห็นบั๊กผ่าน UI จริงเมื่อรัน Playwright
- ไม่มีบั๊กใน mock-ai · NGINX · Dispatcher · รายงาน · ตัวคิด `conf_pct` (mock ยังส่ง logprob ที่ให้ 75 และ 60 ถูกต้อง ความผิดเกิดที่กติกาของเว็บเท่านั้น)

---

## ตรวจความสอดคล้องกับ A4 · V17 · D5

1. **อยู่ในกลุ่มที่อนุญาต:** R1 · R2 อยู่ใน R1–R4 · G6 อยู่ใน G3–G6 · ครบ 3 กติกาไม่ซ้ำกัน
2. **ผิดที่ค่าขอบพอดี:** ค่าขอบที่ผิดคือ 75 (R1) · 60 (R2) · 200 (G6) ตรงกับจุด "เท่ากับเส้น" ในตารางค่าขอบของโจทย์ §5 และ README G6 · ชุดทดสอบที่ไม่ทดสอบจุดเท่ากับเส้นจะจับไม่ได้เลย
3. **ผลต่อชุดทดสอบของผู้สอน (V17 ต้องไม่ผ่าน ≥ 3 กติกา):** BUG-01 ทำให้ **V2** ผิด 1 จุด (75) · BUG-02 ทำให้ **V3** ผิด 1 จุด (60) · BUG-03 ทำให้ **V11** ไม่ผ่าน (ชุดที่ทำให้ค้างครบ 200 ถูกปฏิเสธ) → ไม่ผ่าน 3 กติกา
4. **ผลต่อชุดทดสอบของเรา (D5):** ชุดรัน 48 ข้อ (Test Plan รุ่น 1.2) ควรมี Test Case สีแดง **6 ข้อ**: TC-R1-2 · TC-R1-4 · TC-R1-5 · TC-R2-2 · TC-G6-1 · TC-G6-2 (ตารางข้างล่าง · TC-G6-2 เพิ่มหลังรีวิว D3 และใช้เพดาน 200 เดียวกับ TC-G6-1) · อีก 42 ข้อผ่านเหมือน `BUG_MODE=0` (ข้อที่ใช้ `conf_pct` 75 หรือ 60 มีเฉพาะ 4 ข้อแรก · TC-AI-1 ไม่อ่าน `BUG_MODE`) · ก่อน D3 ชุดมี 47 ข้อและแดง 5 ข้อ
5. **ปิดบั๊ก:** ตั้ง `BUG_MODE=0` แล้วเริ่ม `web` ใหม่ · ทุกจุดกลับเป็นค่าในคอลัมน์ "ถูก"

---

## ผลที่คาดของชุดทดสอบเมื่อเปิด `BUG_MODE=1`

ย้ายมาจาก TEST-DATA.md (ไฟล์ข้อมูลทดสอบไม่บอกใบ้ว่ากติกาใดมีบั๊ก) · รหัส `TC-…` = Test Case ที่รันได้ใน `hw/test/TEST-PLAN.md` · รหัส `TD-…` = แถวข้อมูลใน TEST-DATA.md

| Test Case ที่รันได้ · ข้อมูล | `BUG_MODE=0` | `BUG_MODE=1` | จับบั๊กใด |
|---|---|---|---|
| TC-R1-2 · TC-R1-4 · TC-R1-5 (TD-R1-2 · TD-R1-4 · TD-R1-5 · `conf_pct` 75 ของ 3 หมวดเงิน) | `ALERT` | `WARN` | R1 |
| TC-R1-1 · TC-R1-3 (74 · 76) · ข้อมูลเสริม TD-R1-6 ถึง TD-R1-9 | `WARN` · `ALERT` | เหมือนเดิม (ไม่จับ) | — |
| TC-R2-2 (TD-R2-2 · `conf_pct` 60) · ข้อมูลเสริม TD-R2-5 (`DELIVERY` 60) | `OK` | `WARN` | R2 |
| TC-R2-1 · TC-R2-3 (59 · 61) · ข้อมูลเสริม TD-R2-4 | `WARN` · `OK` | เหมือนเดิม (ไม่จับ) | — |
| TC-G6-1 ขั้น ③ (TD-G6-2 · P + n = 200) | `201` | `429` · `Retry-After: 60` → TC-G6-1 ไม่ผ่าน | G6 |
| TC-G6-1 ขั้น ② ④ ⑤ (TD-G6-1 · TD-G6-3 · TD-G6-7 · 199 · 201 · ด่วน) | `201` · `429` · `201` | เหมือนเดิม (ไม่จับ) | — |

บั๊กทั้ง 3 ข้อจับได้เฉพาะจุด "เท่ากับเส้น" · ชุดทดสอบที่ทดสอบแค่ต่ำกว่า/สูงกว่าเส้นจะไม่เห็นบั๊กเลย
