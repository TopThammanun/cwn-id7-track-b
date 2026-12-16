# TEST-REPORT · SupportTriage (แทร็ก B ข้อ 5)

ผลรันชุดทดสอบ Playwright ทุก Test Case ใน [TEST-PLAN.md](TEST-PLAN.md) กับเว็บโหมดจำลอง (`AI_MODE=mock` · `BUG_MODE=0`)

| เรื่อง | ค่า |
|---|---|
| วันเวลา (UTC) | 2026-12-16T15:24:27.305Z |
| โค้ดที่ทดสอบ | commit `ac21eff` (stack สร้างจากโค้ดนี้ · `build-stamp` ใน GIF แสดง commit ของ repository ขณะรัน) |
| สภาพแวดล้อม | Windows 11 · Docker Desktop 28.4 · Node 22.16 · `@playwright/test` 1.65.1 (Chromium) · `hw/app` ด้วย `cp .env.example .env && docker compose up -d --build` |
| คำสั่ง | `cd hw/test/e2e && npm ci && npx playwright install chromium && npx playwright test` · GIF: `node scripts/make-gifs.mjs` · unit test: `cd hw/app/web && npm run test:unit` |
| ผลดิบ | [evidence/run-mock/results.json](evidence/run-mock/results.json) (Playwright JSON reporter) · [evidence/run-mock/summary.md](evidence/run-mock/summary.md) |
| ใช้เวลา | 316 วินาที · รันทีละข้อ (workers 1) · ทุกข้อที่ใช้ข้อมูลรายการเริ่มด้วย `POST /api/test/reset` |

## สรุป

**รวม 48 ข้อ · ผ่าน 48 · ไม่ผ่าน 0 · เริ่มรัน 2026-12-16T15:24:27.305Z · ใช้เวลา 316 วินาที**

- Test Case ทั้งหมด 48 ข้อ ผ่าน 48 ข้อ · Test Case ขั้นต่ำของไฟล์โจทย์ (หัวข้อ 9) 18 ข้อ ผ่านครบ
- **ผ่านทุกข้อ** จึงไม่มีข้อที่ต้องจัดสาเหตุเป็น เว็บผิด / แผนผิด / สคริปต์ผิด ในรอบนี้ (ข้อที่ไม่ผ่านระหว่างพัฒนาอยู่ในหัวข้อ "ประวัติ")
- GIF ครบทุก Test Case: 48 ไฟล์ใน [`hw/evidence/gif/`](../evidence/gif/) · 10 fps · กว้าง 960 px · ยาวไม่เกิน 20 วินาที (ข้อที่ยาวกว่าถูกเร่งให้พอดี 20 วินาที) · ใหญ่สุด 2.50 MB (TC-FO-1) (เพดาน 3 MB) · รวม 43.8 MB (เพดาน 90 MB รวม GIF ฉาก GPU 3 ไฟล์ของระยะ C · เหลือ 46.2 MB)
- ทุก GIF มีป้ายสีเหลืองมุมขวาล่างบอกรหัส Test Case และ `build-stamp` ท้ายหน้า

## ผลรายข้อ

| TC | ชื่อ | ผล | วินาที | GIF | ข้อความเมื่อไม่ผ่าน |
|---|---|---|---|---|---|
| TC-ENV-1 | /api/health ตอบ ok และ build-stamp ครบ | ผ่าน | 2.7 | [TC-ENV-1.gif](../evidence/gif/TC-ENV-1.gif) |  |
| TC-AUTH-1 | เข้าสู่ระบบได้ครบ 4 บัญชีและไปหน้าตามบทบาท | ผ่าน | 4.0 | [TC-AUTH-1.gif](../evidence/gif/TC-AUTH-1.gif) |  |
| TC-AUTH-2 | รหัสผ่านผิดเข้าไม่ได้ | ผ่าน | 1.8 | [TC-AUTH-2.gif](../evidence/gif/TC-AUTH-2.gif) |  |
| TC-G1-1 | ชุด 30 ข้อความรับ และได้สถานะสุดท้ายครบใน 60 วินาที | ผ่าน | 5.4 | [TC-G1-1.gif](../evidence/gif/TC-G1-1.gif) |  |
| TC-G1-2 | ชุด 31 ข้อความถูกปฏิเสธทั้งชุด | ผ่าน | 4.3 | [TC-G1-2.gif](../evidence/gif/TC-G1-2.gif) |  |
| TC-G1-3 | ชุดว่าง (0 ข้อความ) ถูกปฏิเสธ | ผ่าน | 3.6 | [TC-G1-3.gif](../evidence/gif/TC-G1-3.gif) |  |
| TC-G2-1 | ข้อความยาว 500 ตัวอักษรพอดี (มีภาษาไทย) รับ | ผ่าน | 5.0 | [TC-G2-1.gif](../evidence/gif/TC-G2-1.gif) |  |
| TC-G2-2 | มีข้อความ 501 ตัวอักษร 1 บรรทัด ปฏิเสธทั้งชุด | ผ่าน | 3.5 | [TC-G2-2.gif](../evidence/gif/TC-G2-2.gif) |  |
| TC-G2-3 | มีบรรทัดว่างแทรก ปฏิเสธทั้งชุด | ผ่าน | 3.5 | [TC-G2-3.gif](../evidence/gif/TC-G2-3.gif) |  |
| TC-G3-1 | ชุดด่วน 5 ข้อความรับ และ data-urgent=true | ผ่าน | 5.1 | [TC-G3-1.gif](../evidence/gif/TC-G3-1.gif) |  |
| TC-G3-2 | ชุดด่วน 6 ข้อความถูกปฏิเสธทั้งชุด | ผ่าน | 3.6 | [TC-G3-2.gif](../evidence/gif/TC-G3-2.gif) |  |
| TC-G4-1 | ลำดับ 4:1 ด่วนติดกันไม่เกิน 4 ขณะมีงานปกติรอ | ผ่าน | 5.5 | [TC-G4-1.gif](../evidence/gif/TC-G4-1.gif) |  |
| TC-G5-1 | fail1 ล้ม 1 ครั้ง · fail2 ล้ม 2 ครั้ง แล้วสำเร็จ data-attempts=2 และ 3 | ผ่าน | 6.0 | [TC-G5-1.gif](../evidence/gif/TC-G5-1.gif) |  |
| TC-G5-2 | poison ล้มครบ 3 ครั้งเป็น ERROR รายการอื่นได้ผลครบ | ผ่าน | 4.9 | [TC-G5-2.gif](../evidence/gif/TC-G5-2.gif) |  |
| TC-G6-1 | งานปกติค้าง 199/200 รับ · 201 ได้ 429 Retry-After 60 · ชุดด่วนยังรับ | ผ่าน | 3.6 | [TC-G6-1.gif](../evidence/gif/TC-G6-1.gif) |  |
| TC-G6-2 | P นับทั้งระบบ (2 ทีม + PROCESSING) · P + n = 208/209/216/217 ได้ Retry-After 60/120/120/180 | ผ่าน | 4.5 | [TC-G6-2.gif](../evidence/gif/TC-G6-2.gif) |  |
| TC-G8-1 | เหตุผล 9 ตัวอักษรถูกปฏิเสธ ป้ายไม่เปลี่ยน | ผ่าน | 6.2 | [TC-G8-1.gif](../evidence/gif/TC-G8-1.gif) |  |
| TC-G8-2 | เหตุผล 10 และ 11 ตัวอักษรรับ ป้ายเดิมยังอยู่ · แก้ซ้ำได้ประวัติครบ 2 แถว | ผ่าน | 6.9 | [TC-G8-2.gif](../evidence/gif/TC-G8-2.gif) |  |
| TC-G8-3 | staff ไม่เห็นปุ่มแก้ป้าย และ staff/admin เรียก API แก้ป้ายได้ 403 | ผ่าน | 5.4 | [TC-G8-3.gif](../evidence/gif/TC-G8-3.gif) |  |
| TC-G9-1 | อัตราปกติไม่นับ INVALID/ERROR · NA เมื่อไม่มีข้อมูล · เปลี่ยนตามการแก้ป้าย | ผ่าน | 6.8 | [TC-G9-1.gif](../evidence/gif/TC-G9-1.gif) |  |
| TC-G10-1 | สีแดงที่ 59.9 · ไม่แดงที่ 60.0 และ 60.1 | ผ่าน | 18.6 | [TC-G10-1.gif](../evidence/gif/TC-G10-1.gif) |  |
| TC-G11-1 | ปุ่มดาวน์โหลด CSV คอลัมน์และตัวเลขตรงกับ report-row | ผ่าน | 8.8 | [TC-G11-1.gif](../evidence/gif/TC-G11-1.gif) |  |
| TC-G12-1 | staff2 ไม่เห็นข้อความของ U1 | ผ่าน | 8.2 | [TC-G12-1.gif](../evidence/gif/TC-G12-1.gif) |  |
| TC-G12-2 | admin1 ส่งงาน ดูผล ดูรายงาน ดูรายละเอียดและสตรีมของข้อความลูกค้าไม่ได้ | ผ่าน | 7.4 | [TC-G12-2.gif](../evidence/gif/TC-G12-2.gif) |  |
| TC-G12-3 | staff1 เปิด /telemetry และ /report ไม่ได้ | ผ่าน | 3.0 | [TC-G12-3.gif](../evidence/gif/TC-G12-3.gif) |  |
| TC-TEL-1 | ส่ง 30 ข้อความ upstream 2 กลุ่ม GPU ได้งานทั้งคู่ และ request id อยู่ใน nginx_access.log | ผ่าน | 5.3 | [TC-TEL-1.gif](../evidence/gif/TC-TEL-1.gif) |  |
| TC-FO-1 | หยุด mock-ai-1 แล้วส่ง 20 ข้อความ ได้ผลครบไม่มี ERROR | ผ่าน | 16.3 | [TC-FO-1.gif](../evidence/gif/TC-FO-1.gif) |  |
| TC-UI-1 | ตัวกรองสถานะบน /results · ปุ่มคัดลอกคำตอบร่าง · staff ทีมอื่นเปิดหน้ารายละเอียดไม่ได้ | ผ่าน | 7.8 | [TC-UI-1.gif](../evidence/gif/TC-UI-1.gif) |  |
| TC-AI-1 | ซ้อมสคริปต์ฝั่ง GPU แบบออฟไลน์ (เตรียมข้อมูล · prompt · parse · วัดผล · loadgen สตรีม · failover) ผ่านทุกข้อ | ผ่าน | 53.5 | [TC-AI-1.gif](../evidence/gif/TC-AI-1.gif) |  |
| TC-DASH-1 | Live Training Dashboard โหมด demo มี 4 ช่องและมุมจอครบ | ผ่าน | 6.9 | [TC-DASH-1.gif](../evidence/gif/TC-DASH-1.gif) |  |
| TC-R1-1 | "[[REFUND:74:120]] refund please" → WARN | ผ่าน | 5.0 | [TC-R1-1.gif](../evidence/gif/TC-R1-1.gif) |  |
| TC-R1-2 | "[[REFUND:75:120]] refund please" → ALERT | ผ่าน | 5.0 | [TC-R1-2.gif](../evidence/gif/TC-R1-2.gif) |  |
| TC-R1-3 | "[[REFUND:76:120]] refund please" → ALERT | ผ่าน | 5.1 | [TC-R1-3.gif](../evidence/gif/TC-R1-3.gif) |  |
| TC-R1-4 | "[[CANCEL:75:120]] what is the cancellation fee" → ALERT | ผ่าน | 5.0 | [TC-R1-4.gif](../evidence/gif/TC-R1-4.gif) |  |
| TC-R1-5 | "[[PAYMENT:75:120]] my payment failed" → ALERT | ผ่าน | 5.0 | [TC-R1-5.gif](../evidence/gif/TC-R1-5.gif) |  |
| TC-R2-1 | "[[ORDER:59:120]] where is it" → WARN | ผ่าน | 4.9 | [TC-R2-1.gif](../evidence/gif/TC-R2-1.gif) |  |
| TC-R2-2 | "[[ORDER:60:120]] where is it" → OK | ผ่าน | 5.0 | [TC-R2-2.gif](../evidence/gif/TC-R2-2.gif) |  |
| TC-R2-3 | "[[ORDER:61:120]] where is it" → OK | ผ่าน | 4.9 | [TC-R2-3.gif](../evidence/gif/TC-R2-3.gif) |  |
| TC-R3-1 | "[[ORDER:90:19]] where is it" → WARN | ผ่าน | 4.0 | [TC-R3-1.gif](../evidence/gif/TC-R3-1.gif) |  |
| TC-R3-2 | "[[ORDER:90:20]] where is it" → OK | ผ่าน | 4.0 | [TC-R3-2.gif](../evidence/gif/TC-R3-2.gif) |  |
| TC-R3-3 | "[[ORDER:90:21]] where is it" → OK | ผ่าน | 4.1 | [TC-R3-3.gif](../evidence/gif/TC-R3-3.gif) |  |
| TC-R4-1 | "help" → INVALID | ผ่าน | 5.0 | [TC-R4-1.gif](../evidence/gif/TC-R4-1.gif) |  |
| TC-R4-2 | "helps" → OK | ผ่าน | 5.0 | [TC-R4-2.gif](../evidence/gif/TC-R4-2.gif) |  |
| TC-R4-3 | "help!!" → OK | ผ่าน | 5.0 | [TC-R4-3.gif](../evidence/gif/TC-R4-3.gif) |  |
| TC-R4-4 | "[[BILLING:90:120]] refund please" → INVALID | ผ่าน | 4.9 | [TC-R4-4.gif](../evidence/gif/TC-R4-4.gif) |  |
| TC-PRI-1 | "[[PAYMENT:90:10]] card declined" → ALERT | ผ่าน | 4.0 | [TC-PRI-1.gif](../evidence/gif/TC-PRI-1.gif) |  |
| TC-PRI-2 | "[[REFUND:90:120]] hi" → INVALID | ผ่าน | 5.2 | [TC-PRI-2.gif](../evidence/gif/TC-PRI-2.gif) |  |
| TC-SSE-1 | คำตอบร่างใน reply-draft ยาวขึ้นอย่างน้อย 3 ครั้งก่อนสถานะสุดท้าย · data-ttft-ms เป็นจำนวนเต็ม > 0 | ผ่าน | 4.6 | [TC-SSE-1.gif](../evidence/gif/TC-SSE-1.gif) |  |

## Exit Criteria

| รหัส | เงื่อนไข | ผล | ผ่าน |
|---|---|---|---|
| EC-1 | Test Case ขั้นต่ำของโจทย์ผ่าน 100% | 18/18 | ✅ |
| EC-2 | ผ่าน ≥ 95% ของทั้งหมด · ทุกข้อ P1 ผ่าน · ไม่มีข้อ "เว็บผิด" | 48/48 = 100% (เกณฑ์ ≥ 46) · ไม่มีข้อไม่ผ่าน | ✅ |
| EC-3 | ทุก FR และ BR มี Test Case ≥ 1 ข้อ | 35/35 ตามตาราง 6.1 – 6.2 ใน [TEST-PLAN.md](TEST-PLAN.md) (ข้อที่ครอบบางส่วนระบุในคอลัมน์ "การครอบ") | ✅ |
| EC-4 | `BUG_MODE=1` จับได้ ≥ 3 กติกาที่ต่างกัน (TEST-PLAN หัวข้อ 6.6) | 3 กติกา: R1 (TC-R1-2 · TC-R1-4 · TC-R1-5) · R2 (TC-R2-2) · G6 (TC-G6-1 · TC-G6-2) · ไม่ผ่านรวม 6 ข้อ ([BUG-HUNT.md](BUG-HUNT.md)) | ✅ |
| EC-5 | ชุด 30 รายการได้สถานะสุดท้าย ≤ 60 วินาที · `/api/health` ≤ 600 วินาทีจาก clone ใหม่ | TC-G1-1 ผ่าน · clone ใหม่ + build ไม่ใช้ cache ได้ health ใน 98 วินาที ([SMOKE.md](../app/SMOKE.md)) | ✅ |
| EC-6 | unit test ของเว็บผ่านทั้งหมด | 113/113 (เดิม 100 ข้อของ B07 + G5 13 ข้อหลังรีวิว D3) | ✅ |

## การทดสอบอื่นที่รันประกอบ

| ชุด | คำสั่ง | ผล |
|---|---|---|
| unit test ของเว็บ: `web/lib/rules.ts` (Codex เขียน · บล็อก B07) + G5 `web/lib/attempts.ts` (หลังรีวิว D3) | `cd hw/app/web && npm run test:unit` | 113/113 ผ่าน |
| ซ้อมสคริปต์ฝั่ง GPU แบบออฟไลน์ | `cd hw/app/ai && python -m pytest -q` | 65/65 ผ่าน (รันซ้ำใน TC-AI-1) |
| สำรวจเว็บตาม Charter (D1) | agent-browser | ดู [EXPLORATION.md](EXPLORATION.md) |

## ประวัติ (ข้อที่ไม่ผ่านระหว่างพัฒนาและการจัดสาเหตุ)

| เมื่อ | Test Case | อาการ | สาเหตุ | การแก้ |
|---|---|---|---|---|
| รอบแรก | TC-G4-1 | `POST /api/test/reset` ตอบ 500 (PostgreSQL deadlock `40P01`) | **เว็บผิด** (High) · reset TRUNCATE `items` ก่อน lock แถว `dispatcher_state` สวนทางกับ Dispatcher | reset lock `dispatcher_state` ก่อน และ TRUNCATE `items` ก่อน `overrides` · ตรวจซ้ำ reset 60/60 ครั้ง |
| ระหว่างเขียน (ก่อนรัน) | TC-G8-2 | เหตุผลภาษาไทยที่ตั้งใจให้ยาว 10 ตัวอักษร นับ code point แล้วได้ 11 ตัว | สคริปต์ผิด | เปลี่ยนเป็น `หมวดไม่ตรง` (10 ตัว) · เทสต์ตรวจความยาวด้วย `expect([...reason].length)` ก่อนใช้ |
| หลังรีวิวไขว้ | ทุกข้อ | รันซ้ำทั้งชุดหลังแก้ตามรีวิวของ Codex 2 รอบ | — | ผ่านทั้งหมดก่อนรอบสุดท้ายนี้ |
| หลังรีวิว D3 (Test Plan) | ทุกข้อ | Codex ตรวจ Test Plan แล้วพบข้อรุนแรงสูง · เพิ่ม/ขยาย Test Case และ unit test ตาม [PLAN-REVIEW.md](PLAN-REVIEW.md) (47 → 48 ข้อ) | — (แผนครอบไม่พอ ไม่ใช่เว็บผิด) | รันใหม่ทั้งชุด 48/48 ผ่าน (รอบในรายงานนี้) · ล่าบั๊กซ้ำ · unit test 113/113 |
