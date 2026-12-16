# SMOKE · บล็อก B13 รวมระบบและทดสอบ (แทร็ก B · SupportTriage)

บันทึกการรวมระบบโหมดจำลองบนเครื่องเรา (Windows 11 · Docker Desktop 28.4 · Node 22.16 · Python 3.13) วันที่ 16 ธันวาคม 2569 · เวลาเป็น UTC

## 1. เปิดระบบจาก clone ใหม่

```bash
git clone https://github.com/TopThammanun/cwn-id7-track-b.git && cd cwn-id7-track-b/hw/app
cp .env.example .env
docker compose build --no-cache && docker compose up -d     # ทดสอบด้วย -p fresh-b และ WEB_PORT=3451 เพื่อไม่ชนกับ stack หลัก
```

| ตรวจ | ผล |
|---|---|
| `GET /api/health` หลังเริ่มคำสั่ง build (clone ใหม่ · build ไม่ใช้ cache) | `{"status":"ok"}` ภายใน **98 วินาที** (เกณฑ์ ≤ 600 วินาที) |
| `GET /api/stamp` | `{"tag":"hw-7b-rt7t0a","mode":"mock","commit":"52569a2",…}` |
| service | `web` · `db` · `nginx` · `mock-ai-0` · `mock-ai-1` ครบ 5 ชื่อ |

## 2. Smoke ผ่าน API (curl)

| สิ่งที่ส่ง | ผลที่ได้ |
|---|---|
| 14 ข้อความค่าขอบ (`[[REFUND:74/75:120]]` · `[[ORDER:59/60:120]]` · `[[ORDER:90:19/20]]` · `help` · `helps` · `[[BILLING:90:120]]` · `[[PAYMENT:90:10]]` · `[[REFUND:90:120]] hi` · ข้อความไม่มีส่วนนำ · `fail2` · `poison`) | `WARN` · `ALERT` · `WARN` · `OK` · `WARN` · `OK` · `INVALID` · `OK` · `INVALID` · `ALERT` · `INVALID` · `OK` · `OK` (ส่ง 3 ครั้ง) · `ERROR` (ส่ง 3 ครั้ง) · TTFT 202–227 ms |
| หยุด Dispatcher → ส่ง `[[ORDER:90:120]] where is it` → เปิด `GET /api/items/<id>/stream` → เปิด Dispatcher | SSE: `snapshot` → `attempt` → `draft` 12 ครั้ง (ยาวขึ้นครั้งละ 10 ตัวอักษร) → `done` `OK` · `ttftMs` 207 |
| ชุด 30 ข้อความ (TC-G1-1 รอบสุดท้าย · 32 worker) | ทั้งเทสต์รวมล็อกอินและส่งผ่านหน้าเว็บใช้ 4.9 วินาที (เกณฑ์ สถานะสุดท้ายครบ ≤ 60 วินาที) |

## 3. ปัญหาที่พบระหว่างรวมระบบและการแก้

| # | อาการ | สาเหตุ | แก้ |
|---|---|---|---|
| 1 | คำขอพร้อมกันไปที่ upstream เดียว | NGINX หลาย worker นับ `least_conn` แยกกันเมื่อไม่มี shared zone | `zone ai_backend 64k;` ทุก upstream |
| 2 | `POST /api/test/reset` deadlock เป็นครั้งคราว | ลำดับ lock สวนทางกับ picker | lock `dispatcher_state` ก่อน แล้ว TRUNCATE `items` ก่อน `overrides` |
| 3 | prompt ของเว็บต้องตรงกับที่ใช้เทรน/วัดผล | เขียนแยกสองภาษา (TS / Python) | สร้าง `web/lib/prompt.ts` จาก `ai/common/prompt.py` และเพิ่มทดสอบ `ai/tests/test_prompt_parity.py` |
| 4 | รีวิวไขว้โดย Codex 2 รอบ 18 ข้อ (เช่น ทศนิยม conf_pct · JSON ที่มีข้อความนำหน้า · worker ไม่พอสำหรับคำตอบยาว) | ดู `hw/plan/REPORT.md` | รับแก้ 17 ข้อ · ชี้แจงเหตุผล 1 ข้อ |

## 4. ผลทดสอบอัตโนมัติ

| ชุด | ผล |
|---|---|
| Playwright โหมดจำลอง `hw/test/e2e` | **47/47 ผ่าน** (4.7 นาที) · GIF 47 ไฟล์ใน `hw/evidence/gif/` · รายละเอียด [TEST-REPORT](../test/TEST-REPORT.md) |
| Playwright กับ `BUG_MODE=1` | ไม่ผ่าน 5 ข้อ · จับบั๊กได้ 3 จาก 3 · รายละเอียด [BUG-HUNT](../test/BUG-HUNT.md) |
| unit test `web/tests/rules.test.ts` (`npm run test:unit`) | 100/100 ผ่าน |
| ซ้อมสคริปต์ฝั่ง GPU `ai/tests` (`python -m pytest`) | 65/65 ผ่าน (vLLM ปลอม · ไม่มี GPU) |
