# Test Plan · SupportTriage (โจทย์ 5 · แทร็ก B) · รุ่น 1.2

- ที่มา: `hw/docs/REQUIREMENTS.md` (FR-01 – FR-19 · BR-G1 – BR-G12 · BR-R1 – BR-R4 · NFR-01 – NFR-10) · `hw/docs/USER-STORIES.md` (US-01 – US-24) · `hw/docs/TEST-DATA.md` หัวข้อ 1 – 4 · `hw/docs/DESIGN.md` หัวข้อ 6 – 10 · ไฟล์โจทย์ `problems/05_supporttriage.md` หัวข้อ 4 · 5 · 9 · ข้อกำหนดของเว็บเพื่อการตรวจ V1 – V17 ใน README กลาง · ผลสำรวจ `hw/test/CHARTERS.md` + `hw/test/EXPLORATION.md`
- ผู้เขียน: สมาชิก QA ของทีม AI (บล็อก D1 · D2) · วันที่ 16 ธ.ค. 2569 · ผู้ตรวจไขว้ (D3) คือ Codex CLI บัญชี `cyolo1` (ค่าย OpenAI) · ผลและการแก้อยู่ใน `hw/test/PLAN-REVIEW.md` · รุ่น 1.2 = แผนหลังแก้ตามรีวิว
- หลักที่ใช้ทั้งแผน: **ผลที่คาดหวังคิดจาก Requirement และไฟล์โจทย์เท่านั้น** ไม่ใช้สิ่งที่เห็นบนเว็บตอนสำรวจเป็นเฉลย · รหัส Test Case ในแผนนี้ตรงกับชื่อ test ใน `hw/test/e2e/tests/*.spec.ts` ทุกข้อ (ชื่อ test ขึ้นต้นด้วยรหัส) และทุกข้อมี GIF `hw/evidence/gif/<รหัส>.gif`

---

## 1. ภาพรวม

| เรื่อง | รายละเอียด |
|---|---|
| ระบบที่ทดสอบ | SupportTriage: เจ้าหน้าที่วางข้อความลูกค้าเป็นชุด → Outbox ใน PostgreSQL → Dispatcher เรียก AI แบบสตรีมผ่าน NGINX (`least_conn` + Failover · `proxy_buffering off`) ไป vLLM 2 GPU → หมวด เจตนา `conf_pct` จาก logprob → สถานะตาม R1 – R4 · G7 → คำตอบร่างไหลถึงเบราว์เซอร์ด้วย SSE → หัวหน้ากะแก้ป้าย → รายงานรายวันและ CSV · ไอทีดู `/telemetry` |
| เป้าหมาย | กติกา 16 ข้อ (G1 – G12 · R1 – R4) ถูกที่เส้นแบ่ง · การนับตัวอักษรเป็น code point · คำตอบร่างไหลจริงก่อนสถานะสุดท้าย · ทุกบทบาททำได้เฉพาะที่มีสิทธิ์และข้อความลูกค้าไม่รั่ว · ระบบรับงานต่อได้เมื่อ GPU 1 ใบล่ม · ผ่านเกณฑ์หมวด V ของผู้สอน |
| สภาพแวดล้อม | เว็บโหมดจำลองบนเครื่องเรา `http://127.0.0.1:3430` (หัวข้อ 3) |
| เครื่องมือ | Playwright Test `@playwright/test` 1.65.1 (Chromium) ใน `hw/test/e2e` · unit test ของเว็บ `node --test` (`hw/app/web/tests/` · 113 ข้อ · รันคู่กันทุกรอบ ดู EC-6) · `python -m pytest` (TC-AI-1) · `node` ≥ 22 (TC-DASH-1) · การสำรวจ (D1) ใช้ `agent-browser` แทน `playwright-cli` |
| จำนวน Test Case | **48 ข้อ** = กติกากลางและระบบ 27 ข้อ (`common.spec.ts`) + Test Case ขั้นต่ำของโจทย์หัวข้อ 9 จำนวน 18 ข้อ (★ · `rules.spec.ts`) + FR ที่เหลือ 3 ข้อ (TC-UI-1 · TC-AI-1 · TC-DASH-1 · `extra.spec.ts`) · P1 = 44 · P2 = 4 |
| ผลที่ส่งมอบ | แผนนี้ · `hw/test/PLAN-REVIEW.md` (D3) · `hw/test/e2e/` + `hw/test/TEST-REPORT.md` + `hw/evidence/gif/TC-*.gif` (D4) · `hw/test/BUG-HUNT.md` + `hw/test/evidence/bughunt/` (D5) |

## 2. ขอบเขต

### 2.1 อยู่ในขอบเขต (รันตัดสินด้วย Playwright)

- FR-01 – FR-16 ทุกข้อของเว็บในโหมดจำลอง · FR-18 ส่วน NGINX (`least_conn` · Failover · สตรีมไม่ถูกบัฟเฟอร์) ที่ mock ใช้แบบเดียวกับ vLLM
- FR-18 ส่วนสคริปต์บนเครื่องที่เช่า **แบบออฟไลน์** (TC-AI-1 = `python -m pytest` ใน `hw/app/ai`: เตรียมข้อมูลและ split · helper ของการเทรน · prompt ตรงกับเว็บ · `common/parse.py` · วัดผล · loadgen แบบสตรีม · summary · failover กับ vLLM ปลอม) และ Live Training Dashboard ในโหมดสาธิต (TC-DASH-1) · ผลการรันจริงบน GPU เป็นหลักฐานของระยะ M/C ไม่ใช่ของ Test Case เหล่านี้
- FR-19 ตัวกรองสถานะ `result-filter` และปุ่มคัดลอก `reply-copy` (TC-UI-1)
- BR-G1 – BR-G12 และ BR-R1 – BR-R4 ครบ 16 ข้อ · ค่าขอบของ R1 – R4 ครบ 12 จุดของตารางค่าขอบในไฟล์โจทย์ + `CANCEL` · `PAYMENT` ที่เส้น 75 + หมวดนอกรายการ
- NFR-05 ส่วนโหมดจำลอง (TC-FO-1) · NFR-06 (TC-ENV-1 · TC-G1-1 · TC-SSE-1) · NFR-07 `admin1` ไม่เห็นข้อความลูกค้าทั้งหน้า `/items/<id>` · SSE และ `/api/items` (TC-G12-2) และทีมอื่นเปิดข้อความไม่ได้ (TC-UI-1) · NFR-09 วันเริ่มต้นของรายงาน (TC-G9-1) · NFR-10 `request_id` ในล็อก NGINX 1 : 1 (TC-TEL-1)
- `BUG_MODE=1` (FR-17): รันชุดเดียวกันทั้งชุดซ้ำในระยะ D5 · ผู้ทดสอบไม่เปิด `BUGS-SECRET.md` ก่อนสรุปผล · ตัดสินตามหัวข้อ 6.6
- Unit test ของเว็บ (`cd hw/app/web && npm run test:unit`): ค่าขอบของ R1 – R4 (รวม `CANCEL` · `PAYMENT` ที่ 74 / 75 / 76) · G2 · G3 · G6 (สูตร `Retry-After`) · G8 · G9 · G10 · ตัวแปลงคำตอบ (JSON ไม่ครบ · code fence · ไม่มี logprob) และ **G5 ด้วยนาฬิกาปลอม** (`tests/attempts.test.ts`: คำตอบที่ 59 · 59.999 วินาทีสำเร็จ · 60 · 61 วินาทีถูกตัดเป็นครั้งที่ล้ม · 500 → 200 สำเร็จครั้งที่ 2 · timeout 3 ครั้งจบที่ครั้งที่ 3 ไม่มีครั้งที่ 4 · งานที่กลับมาหลัง restart ใช้งบเดิม) · ใช้ฟังก์ชันจริงชุดเดียวกับ Dispatcher (`lib/attempts.ts` ครอบทั้งสตรีมจนถึง `[DONE]` · `lib/rules.ts`)

### 2.2 นอกขอบเขต (รับรองด้วยหลักฐานระยะอื่น)

| เรื่อง | เหตุผล / หลักฐานที่ใช้แทน |
|---|---|
| FR-18 การเทรน QLoRA · วัดผล · ยิงโหลดจริงบน GPU · Dashboard กับเครื่องจริง · NFR-01 – NFR-04 | ทำบนเครื่องที่เช่าในระยะ M และ C · `hw/results/train/` · `hw/results/quality/` · `hw/results/serving/summary.json` · `evidence/gif/gpu-*.gif` · ข้อเสนอ P-B3 (TC-AI-1 · TC-DASH-1 ซ้อมเฉพาะโค้ดและหน้า) |
| NFR-08 ความลับของ key (ไม่อยู่ใน repository · ไม่อยู่ใน HTML/JS) | ตรวจด้วย `git grep` และการค้นใน JS ตอนปิดงาน (E2) ไม่ใช่ Test Case |
| เส้นวันที่ 23:59:59 / 00:00:00 เวลาไทย (ยังไม่มี unit test · ยอมรับเป็นความเสี่ยง · ข้อเสนอ P-B13) · สตรีมขาดก่อน `[DONE]` · JSON ไม่ครบหรือไม่ใช่ object เดียว (code fence · ข้อความนอก JSON) · ไม่มี logprob ทับค่า `category` · การแปลง logprob → `conf_pct` ด้วย token หลายตัว · งบ 3 ครั้งหลัง web เริ่มใหม่ | ตั้งนาฬิกาหรือสร้างคำตอบแบบนี้จาก mock ไม่ได้ · เป็น unit test ตาม TEST-DATA 2.2 · 3.5 · 3.9 (ฝั่งสคริปต์วัดผลมีกติกาเดียวกันใน TC-AI-1) |
| timeout 60 วินาทีของ G5 ผ่านหน้าเว็บ | ใช้เวลา ≈ 3 นาทีต่อรอบ · รับรองด้วย unit test ที่รันได้ (`tests/attempts.test.ts` · หัวข้อ 2.1) และการสำรวจ C3 ข้อ 11 · "ล้ม 1 ครั้งแล้วสำเร็จ" อยู่ใน TC-G5-1 (`fail1`) แล้ว |

## 3. สภาพแวดล้อม

| เรื่อง | ค่า |
|---|---|
| วิธีเปิด | `cd hw/app && cp .env.example .env && docker compose up -d --build` (project `supporttriage`) |
| ค่าใน `.env` | `AI_MODE=mock` · `ENABLE_TEST_API=1` · `TEST_KEY=hw-test-key` · `BUG_MODE=0` (D5 = `1`) · `MOCK_DELAY_MS=200` · `STUDENT_TAG=hw-7b-rt7t0a` · `AI_MODEL=triage` · `DISPATCH_CONCURRENCY=32` · `UPSTREAMS=127.0.0.1:8001,127.0.0.1:8002` |
| service | `web` (Next.js 15 + Dispatcher 32 worker + SSE `GET /api/items/<id>/stream` · พอร์ต 3430) · `db` (`postgres:16-alpine`) · `nginx` (`nginx:1.27-alpine` + template · 8080 ใน network · `least_conn` + `zone` · `proxy_buffering off` · `max_fails=1 fail_timeout=30s`) · `mock-ai-0` (`127.0.0.1:8001` = GPU 0) · `mock-ai-1` (`127.0.0.1:8002` = GPU 1) · mock ทั้งคู่ใช้ network ของ `nginx` (restart `nginx` แล้วต้อง recreate mock) |
| mock | ส่วนนำ `[[CATEGORY:conf_pct:reply_len]] ` (ไม่มีส่วนนำ = `ORDER:90:120` · หมวดนอกรายการ → intent `unknown`) · สตรีม `x` จำนวน `reply_len` ตัว ชิ้นละ 10 ตัวทุก 100 ms หลังรอ `MOCK_DELAY_MS` 200 ms · logprob ของ token หมวด = ln((conf_pct + 0.5) ÷ 100) · token อื่น −0.0001 ถึง −0.01 · `poison` → `500` ทุกครั้ง · `fail1` / `fail2` → `500` เมื่อ `X-Attempt` ≤ 1 / 2 · `hold<วินาที>` เช่น `hold50` → เริ่มตอบช้าลงตามนั้น (รายการค้าง `PROCESSING` · ต่ำกว่า 60 วินาที) |
| เครื่องมือเสริม | Python ≥ 3.10 + `pytest` (TC-AI-1 · ไม่ต้องมี GPU · torch · vLLM) · `npm ci` ใน `hw/app/web` (unit test) · `node` ≥ 22 และ `npm ci` ใน `hw/app/dashboard` (TC-DASH-1 · พอร์ต 3555) · สิทธิ์ clipboard ของ Chromium (TC-UI-1 ขอผ่าน `grantPermissions`) |
| ล็อก | `hw/app/logs/nginx_access.log` (`log_format hw` ช่องสุดท้าย `hw-7b-rt7t0a`) |
| บัญชี | `staff1` (U1 ทีมอีเมล) · `staff2` (U2 ทีมแชต) · `reviewer1` · `admin1` · รหัสผ่าน `Hw-test-pass` |
| API ทดสอบ | `POST /api/test/reset` · `POST /api/test/dispatcher {"paused": true\|false}` · header `X-Test-Key: hw-test-key` |
| Playwright | `workers: 1` · `fullyParallel: false` · viewport และวิดีโอ 1280 × 720 · `locale: th-TH` · `timezoneId: Asia/Bangkok` · `BASE_URL` เริ่มต้น `http://127.0.0.1:3430` |

## 4. Entry Criteria (เริ่มรันได้เมื่อ)

| # | เงื่อนไข | ตรวจด้วย |
|---|---|---|
| E1 | เปิดระบบจาก clone ใหม่ตามหัวข้อ 3 แล้ว `GET /api/health` ตอบ `200 {"status":"ok"}` ภายใน 600 วินาที โดยไม่แก้ไฟล์ใด | จับเวลาจาก `docker compose up -d --build` |
| E2 | `build-stamp` แสดง `hw-7b-rt7t0a` · `AI_MODE=mock` · commit ที่จะส่ง | เปิด `/login` |
| E3 | `POST /api/test/reset` ตอบ `200` 20 ครั้งติดต่อกัน (กันปัญหา reset ชนกับ Dispatcher เป็น deadlock ที่พบในการสำรวจ · B-1) | `curl` วนซ้ำ |
| E4 | `cd hw/test/e2e && npm ci && npx playwright install chromium` สำเร็จ · มี `ffmpeg` และ `ffprobe` ใน PATH · `python -m pytest --version` ใช้ได้ · `cd hw/app/dashboard && npm ci` สำเร็จ | `npx playwright --version` · `python -m pytest --version` |
| E5 | ไม่มีชุดอื่นใช้พอร์ต 3430 และไม่มีใครรันชุดทดสอบอื่นกับฐานข้อมูลเดียวกัน · `mock-ai-1` ทำงานอยู่ และไม่ได้ถูกหยุดภายใน 30 วินาทีก่อนเริ่ม (`fail_timeout=30s`) | `docker compose ps` |
| E6 | ข้อรุนแรงสูงจากการตรวจไขว้ (D3) แก้ครบ | `hw/test/PLAN-REVIEW.md` |

## 5. Test Case

**กติกาทุกข้อ:** ข้อที่สร้างหรืออ่านรายการเริ่มด้วย `POST /api/test/reset` (ต้องได้ `200`) · ข้อที่ไม่แตะข้อมูลรายการไม่ reset (TC-ENV-1 · TC-AUTH-1 · TC-AUTH-2 · TC-G12-3 · TC-AI-1 · TC-DASH-1: อ่านเฉพาะ health · หน้า login · การพากลับของหน้าที่ไม่มีสิทธิ์ · สคริปต์นอกเว็บ) · ส่งงานผ่านหน้า `/submit` (`submit-text` 1 บรรทัด = 1 ข้อความ · `submit-urgent` · `submit-send`) เว้นแต่เขียนว่า "ผ่าน API" (= `POST /api/batches` `{"text", "urgent"}` ด้วย cookie ของบัญชีเดียวกัน ใช้เฉพาะขั้นเตรียมข้อมูลจำนวนมาก) · `many(t, n)` = `t 001` … `t n` · "สถานะสุดท้าย" = `OK` `WARN` `ALERT` `INVALID` `ERROR` · L = จำนวน code point หลังตัดส่วนนำและช่องว่างหัวท้าย · ★ = Test Case ขั้นต่ำของโจทย์หัวข้อ 9 · **ระดับ** P1 = กติกาที่หมวด V ตรวจ สิทธิ์ หรือข้อมูลหาย · P2 = ที่เหลือ

### 5.1 ระบบและการเข้าสู่ระบบ (3 ข้อ)

| รหัส | Requirement | เงื่อนไขก่อน · ข้อมูล | ขั้นตอน | ผลที่คาดหวัง | ระดับ | V |
|---|---|---|---|---|---|---|
| TC-ENV-1 | FR-15 · FR-16 · NFR-06 | ระบบเปิดตาม E1 | ① `GET /api/health` ② เปิด `/login` อ่าน `build-stamp` | ① `200` `{"status":"ok"}` ② `build-stamp` มี `hw-7b-rt7t0a` · `AI_MODE=mock` · รหัส commit แบบสั้น · เวลา UTC ของเซิร์ฟเวอร์ | P1 | V1 |
| TC-AUTH-1 | FR-01 · FR-02 · BR-G12 | 4 บัญชี รหัส `Hw-test-pass` | เข้าสู่ระบบทีละบัญชี: `staff1` · `staff2` · `reviewer1` · `admin1` | staff → `/submit` · reviewer → `/results` · admin → `/telemetry` | P1 | V1 |
| TC-AUTH-2 | FR-01 | `staff1` รหัสผิด | กรอกแล้วกด `login-submit` | เห็น `login-error` · ยังอยู่ที่ `/login` | P1 | V1 |

### 5.2 ด่านรับชุด G1 · G2 · G3 (8 ข้อ)

| รหัส | Requirement | เงื่อนไขก่อน · ข้อมูล | ขั้นตอน | ผลที่คาดหวัง | ระดับ | V |
|---|---|---|---|---|---|---|
| TC-G1-1 | BR-G1 · FR-03 · FR-04 · FR-10 · NFR-06 | `staff1` · 30 บรรทัด `many("where is my order", 30)` (ไม่มีส่วนนำ → `ORDER:90:120` → `OK`) | ส่งชุดปกติ 30 บรรทัด · รอที่ `/results` | `201` · `result-row` 30 แถว · ทุกแถวเป็นสถานะสุดท้าย `OK` ภายใน 60 วินาทีนับจากกดส่ง | P1 | V7 · V1 |
| TC-G1-2 | BR-G1 · FR-03 | `staff1` · 31 บรรทัด | ส่งชุดปกติ 31 บรรทัด | `submit-error` · ไม่มีแถวใดถูกบันทึก | P1 | V7 |
| TC-G1-3 | BR-G1 · FR-03 | `staff1` · `submit-text` ว่าง | กด `submit-send` | `submit-error` · ไม่มีแถวใดถูกบันทึก | P2 | — |
| TC-G2-1 | BR-G2 · FR-03 | `staff1` · 1 บรรทัดยาว **500 code point** พอดี: `ขอคืนเงินค่าสินค้า ` (19 code point มีภาษาไทย) + `a` × 481 | ส่ง 1 บรรทัด | รับ (`201`) · แถวได้สถานะสุดท้าย (`OK`) | P1 | V7 |
| TC-G2-2 | BR-G2 · FR-03 | `staff1` · 2 บรรทัด: `where is my order` + บรรทัดยาว **501 code point** (รูปแบบเดียวกัน) | ส่ง 2 บรรทัดในชุดเดียว | ปฏิเสธทั้งชุด (`submit-error` อ้างเพดาน 500) · 0 แถว | P1 | V7 |
| TC-G2-3 | BR-G2 · FR-03 | `staff1` · `where is my order` · (บรรทัดว่าง) · `I want a refund` | ส่ง 3 บรรทัด | ปฏิเสธทั้งชุด (`submit-error` บอกว่ามีบรรทัดว่าง) · 0 แถว | P2 | — |
| TC-G3-1 | BR-G3 · FR-03 · FR-10 | `staff1` · 5 บรรทัด · ติ๊ก `submit-urgent` | ส่งชุดด่วน 5 บรรทัด | รับ · ทุกแถว `data-urgent="true"` | P1 | V8 |
| TC-G3-2 | BR-G3 · FR-03 | `staff1` · 6 บรรทัด · ติ๊ก `submit-urgent` | ส่งชุดด่วน 6 บรรทัด | `submit-error` · 0 แถว | P1 | V8 |

### 5.3 Outbox และ Dispatcher G4 · G5 · G6 (5 ข้อ)

| รหัส | Requirement | เงื่อนไขก่อน · ข้อมูล | ขั้นตอน | ผลที่คาดหวัง | ระดับ | V |
|---|---|---|---|---|---|---|
| TC-G4-1 | BR-G4 · FR-04 · FR-16 | `staff1` · ปกติ `many("normal email message", 10)` · ด่วน `many("urgent chat message", 5)` · ด่วน `…006–010` | ① `POST /api/test/dispatcher {"paused":true}` ② ส่งปกติ 10 ③ ส่งด่วน 5 ④ ส่งด่วน 5 ⑤ `{"paused":false}` ⑥ รอครบ 20 แล้วเรียงแถวตาม `data-seq` | ไม่มีด่วนติดกันเกิน 4 ขณะมีปกติรอ · ด่วนทุกรายการถูกหยิบก่อนปกติรายการที่ 3 · รูปแบบตาม `data-seq` 1 – 20 = `U U U U N U U U U N U U N N N N N N N N` | P1 | V9 |
| TC-G5-1 | BR-G5 · FR-07 · FR-16 | `staff1` · 2 บรรทัด `fail1 please check my order` (mock ตอบ 500 เมื่อ `X-Attempt` ≤ 1) · `fail2 please check my order` (≤ 2) · ไม่มีส่วนนำ | ส่ง 2 บรรทัดในชุดเดียว · รอสถานะสุดท้าย | บรรทัด 1 → `OK` · `data-attempts="2"` (ล้ม 1 ครั้งแล้วสำเร็จ) · บรรทัด 2 → `OK` · `data-attempts="3"` | P1 | V10 |
| TC-G5-2 | BR-G5 · FR-07 · FR-16 | `staff1` · ชุดเดียว 3 บรรทัด: `poison message here` · `where is my order 1` · `where is my order 2` | ส่ง 3 บรรทัด · รอทั้ง 3 แถว | บรรทัด 1 (`data-item="1"`) → `ERROR` · `data-attempts="3"` (ไม่มีครั้งที่ 4) · อีก 2 แถว → `OK` | P1 | V10 |
| TC-G6-1 | BR-G6 · FR-03 · FR-04 | หยุด Dispatcher · `staff1` เติมงานปกติผ่าน API 6 × 30 + 19 = **199** รายการค้าง (`many("queued message b0–b6", …)`) | ① หยุด ② เติม 199 ผ่าน API ③ ส่ง `message number 200` ผ่านหน้าเว็บ (P + n = 200) ④ ส่ง `message number 201` (P + n = 201) ⑤ ส่งชุดด่วน 5 บรรทัด | ขั้นที่ ② ชุดสุดท้าย (P + n = 199) รับ · ③ 200 → รับ (`201`) · ④ 201 → HTTP `429` + header `Retry-After: 60` + `submit-error` มีข้อความ `Retry-After: 60` · ⑤ ชุดด่วนยังรับ (`201`) · ⑥ `admin1` เปิด `/telemetry` → `telemetry-pending` = `200` (ชุดด่วนไม่นับ) · เปิด Dispatcher คืนใน `finally` | P1 | V11 |
| TC-G6-2 | BR-G6 · FR-03 · FR-04 · FR-14 | `staff2` (U2) ส่ง `many("hold50 where is my order", 10)` (mock เริ่มตอบหลัง ~50 วินาที → ค้าง `PROCESSING`) · หยุด Dispatcher · U2 เติม 90 · `staff1` (U1) เติม 100 ผ่าน API → P = 10 `PROCESSING` + 190 `QUEUED` = **200** จาก 2 ทีม | ① รอจน U2 มี `PROCESSING` 10 รายการ ② หยุด ③ เติมงาน ④ ส่งปกติ 8 · 9 · 16 บรรทัดผ่าน API ⑤ ส่งปกติ 17 บรรทัดผ่านหน้าเว็บ ⑥ `staff2` นับ `PROCESSING` อีกครั้ง ⑦ `admin1` เปิด `/telemetry` | ③ ทุกชุดรับ (`201`) · ④ P + n = 208 → `429` + `Retry-After: 60` · 209 → `120` · 216 → `120` · ⑤ 217 → `429` + `Retry-After: 180` + `submit-error` มี `Retry-After: 180` · ⑥ ยังเป็น `PROCESSING` 10 (จึงถูกนับตอนตรวจ) · ⑦ `telemetry-pending` = `200` (ชุดที่ถูกปฏิเสธไม่ถูกบันทึก) · เปิด Dispatcher คืนใน `finally` | P1 | V11 |

### 5.4 การแก้ป้าย G8 (3 ข้อ)

| รหัส | Requirement | เงื่อนไขก่อน · ข้อมูล | ขั้นตอน | ผลที่คาดหวัง | ระดับ | V |
|---|---|---|---|---|---|---|
| TC-G8-1 | BR-G8 · FR-11 | `staff1` ส่ง 1 บรรทัดที่ได้สถานะสุดท้าย · เหตุผล `wrong cat` = **9** code point | `reviewer1` เปิด `/results` → `override-open` → เลือกสถานะใหม่ → กรอกเหตุผล 9 ตัว → `override-submit` | เห็น `override-error` · `data-status` ไม่เปลี่ยน | P1 | V12 |
| TC-G8-2 | BR-G8 · FR-11 · NFR-10 | `staff1` ส่ง `where is my order` (`OK`) และ `[[ORDER:59:120]] where is it` (`WARN`) · เหตุผล `หมวดไม่ตรง` = **10** code point (ภาษาไทย) · `wrong label` = **11** · `ตรวจซ้ำแล้วหมวดผิด` | ① แถว `OK` → `WARN` ด้วยเหตุผล 10 ตัว ② แถว `WARN` → `OK` ด้วยเหตุผล 11 ตัว ③ แก้แถวแรกซ้ำ `WARN` → `ALERT` ④ เปิด `/items/<id>` ของแถวนั้น | ①② บันทึกได้ · `data-status` = สถานะใหม่ · `data-original-status` = สถานะเดิมของโมเดล (`OK` · `WARN`) ③ `data-status="ALERT"` · `data-original-status` ยังเป็น `OK` ④ `item-status` = `ALERT` · `override-entry` 2 แถวตามลำดับ: `OK → WARN` · `WARN → ALERT` ทั้งคู่ `data-user="reviewer1"` · `data-reason` ตรงข้อความที่กรอก · `data-at` รูปแบบ `YYYY-MM-DD HH:MM:SS` และไม่ย้อนเวลา | P1 | V12 |
| TC-G8-3 | BR-G8 · BR-G12 · FR-11 · FR-02 | `staff1` ส่ง 1 บรรทัด | ① `staff1` เปิด `/results` ② `staff1` เรียก `POST /api/items/<id>/override` ③ `admin1` เรียก API เดียวกัน | ① ไม่มีปุ่ม `override-open` ② ③ ได้ `403` | P1 | V12 · V14 |

### 5.5 รายงานรายวัน G9 · G10 · G11 (3 ข้อ)

| รหัส | Requirement | เงื่อนไขก่อน · ข้อมูล | ขั้นตอน | ผลที่คาดหวัง | ระดับ | V |
|---|---|---|---|---|---|---|
| TC-G9-1 | BR-G9 · BR-G10 · BR-G8 · FR-12 · NFR-09 | `staff1` (U1) ส่ง 1 ชุด: `where is my order` `OK` · `[[DELIVERY:80:120]] when will it arrive` `OK` · `[[ORDER:59:120]] where is it` `WARN` · `[[REFUND:90:120]] refund please` `ALERT` · `help` `INVALID` · `poison message` `ERROR` · U2 ไม่มีรายการ | ① `reviewer1` เปิด `/report` (วันนี้ตามเวลาไทย) ② แก้แถว `WARN` เป็น `OK` (เหตุผล ≥ 10 ตัว) ③ เปิด `/report` ใหม่ | ① U1 `data-total="6"` · `data-n-ok="2"` · `data-n-warn="1"` · `data-n-alert="1"` · `data-n-invalid="1"` · `data-n-error="1"` · อัตราปกติ **ไม่นับ `INVALID`/`ERROR`** ในตัวหาร → `data-ok-rate="50.0"` (2 ÷ 4) · `data-alert="red"` · U2 ไม่มีรายการ → `NA` · `none` ③ U1 `75.0` (3 ÷ 4) · `data-n-warn="0"` · `none` | P1 | V13 |
| TC-G10-1 | BR-G10 · BR-G9 · FR-12 | U1 (`staff1` ผ่าน API): `where is my order nnn` 82 + `[[ORDER:59:120]] where is it nnn` 55 · U2 (`staff2`): `OK` 3 + `WARN` 2 | ① `reviewer1` เปิด `/report` ② `staff1` ส่ง `OK` เพิ่ม 1 ③ เปิด `/report` ใหม่ | ① U1 82 ÷ 137 = 59.85 → `59.9` `red` · U2 3 ÷ 5 → `60.0` `none` ③ U1 83 ÷ 138 = 60.14 → `60.1` `none` | P1 | V13 |
| TC-G11-1 | BR-G11 · FR-13 · NFR-07 | U1: `OK` · `WARN` · `INVALID` (`help`) · U2: `[[PAYMENT:90:120]] card declined` (`ALERT`) | `reviewer1` เปิด `/report` → กด `report-export-csv` → อ่านไฟล์ | บรรทัดแรก `date,unit,total,ok,warn,alert,invalid,error,ok_rate` · ทุกค่าในแถว U1 และ U2 ตรงกับ `data-total` `data-n-ok` `data-n-warn` `data-n-alert` `data-n-invalid` `data-n-error` `data-ok-rate` ของ `report-row` เขตเดียวกัน | P1 | V13 |

### 5.6 สิทธิ์ G12 (3 ข้อ)

| รหัส | Requirement | เงื่อนไขก่อน · ข้อมูล | ขั้นตอน | ผลที่คาดหวัง | ระดับ | V |
|---|---|---|---|---|---|---|
| TC-G12-1 | BR-G12 · FR-02 · FR-10 | `staff1` ส่ง 2 บรรทัด (U1) · `staff2` ส่ง `chat customer asks about delivery` (U2) | `staff2` เปิด `/results` | ไม่มีแถว `data-unit="U1"` (เห็นเฉพาะ U2) | P1 | V14 |
| TC-G12-2 | BR-G12 · FR-02 · FR-03 · FR-09 · NFR-07 | reset · `staff1` ส่ง `[[ORDER:90:120]] order 4455 address 99 Sukhumvit` แล้วรอสถานะสุดท้าย · `admin1` เข้าสู่ระบบ | ① เปิด `/submit` · `/results` · `/report` · `/items/<id>` ② `POST /api/batches` ③ `GET /api/items/<id>/stream` และ `GET /api/items` ด้วย session ของ `admin1` | ① ถูกพากลับ `/login` ทุกหน้า · หน้าไม่มีคำว่า `Sukhumvit` ② `403` ③ `403` ทั้งคู่ · body ไม่มี `Sukhumvit` | P1 | V14 |
| TC-G12-3 | BR-G12 · FR-02 · FR-14 | `staff1` เข้าสู่ระบบ | ① เปิด `/telemetry` และ `/report` ② `GET /api/telemetry` ด้วย session ของ `staff1` | ① ถูกพากลับ `/login` ทั้ง 2 หน้า ② `403` | P1 | V14 |

### 5.7 Telemetry และ Failover (2 ข้อ)

| รหัส | Requirement | เงื่อนไขก่อน · ข้อมูล | ขั้นตอน | ผลที่คาดหวัง | ระดับ | V |
|---|---|---|---|---|---|---|
| TC-TEL-1 | FR-14 · FR-05 · FR-10 · FR-18 (NGINX) · NFR-10 | `staff1` · 30 บรรทัด `many("where is my order", 30)` | ส่ง 30 บรรทัด · รอครบ · `admin1` เปิด `/telemetry` · อ่าน `hw/app/logs/nginx_access.log` | `upstream-row` 2 แถว (`127.0.0.1:8001` = GPU 0 · `127.0.0.1:8002` = GPU 1) `data-count` > 0 ทั้งคู่ · `telemetry-pending` = 0 · ล็อกมี `data-request-id` ของทุกแถว (ช่องสุดท้าย `hw-7b-rt7t0a`) และมี upstream ทั้ง 2 ที่อยู่ | P1 | V15 |
| TC-FO-1 | FR-14 · FR-18 (Failover) · NFR-05 | ระบบปกติ · ชุดทดสอบต้องคืน `mock-ai-1` แม้ข้อนี้ล้ม · **ต้องรันหลัง TC-TEL-1** เพราะ NGINX พัก `8002` ที่ล้มไว้ 30 วินาที (`fail_timeout=30s`) · ลำดับในไฟล์ `common.spec.ts` รับประกันแล้ว (TC-TEL-1 อยู่ก่อน TC-FO-1 ซึ่งเป็นข้อสุดท้ายของไฟล์) | ① `docker compose stop mock-ai-1` ② รอ 10 วินาที ③ `staff1` ส่ง 20 บรรทัด ④ `admin1` เปิด `/telemetry` ⑤ `docker compose start mock-ai-1` (ใน `finally`) | 20 แถวเป็น `OK` ไม่มี `ERROR` · `/telemetry` แถวของ GPU 1 (`127.0.0.1:8002`) `data-state="down"` · แถวของ GPU 0 (`127.0.0.1:8001`) `data-state="up"` | P1 | V16 |

### 5.8 กติกาเฉพาะโจทย์ 5 · Test Case ขั้นต่ำหัวข้อ 9 (18 ข้อ ★)

ทุกข้อ (ยกเว้น TC-SSE-1): reset → `staff1` ส่ง **1 บรรทัดต่อ 1 test** ผ่านหน้าเว็บ → รอแถวเป็นสถานะสุดท้าย → ตรวจ `data-item="1"` · `data-status` = `data-original-status` = ผลที่คาด · หมวดเรื่องเงิน = `CANCEL` · `REFUND` · `PAYMENT`

| รหัส | Requirement | บรรทัดที่ส่ง | ค่าที่ทดสอบ | ผลที่คาดหวัง | ระดับ | V |
|---|---|---|---|---|---|---|
| ★ TC-R1-1 | BR-R1 · FR-06 · FR-08 | `[[REFUND:74:120]] refund please` | เงิน · `conf_pct` 74 (ต่ำกว่าเส้น 75) | `WARN` | P1 | V2 |
| ★ TC-R1-2 | BR-R1 · FR-06 · FR-08 | `[[REFUND:75:120]] refund please` | 75 (เท่ากับเส้น) | `ALERT` | P1 | V2 |
| ★ TC-R1-3 | BR-R1 · FR-06 · FR-08 | `[[REFUND:76:120]] refund please` | 76 (สูงกว่าเส้น) | `ALERT` | P1 | V2 |
| ★ TC-R1-4 | BR-R1 · FR-06 · FR-08 | `[[CANCEL:75:120]] what is the cancellation fee` | `CANCEL` ที่ 75 | `ALERT` | P1 | V2 |
| ★ TC-R1-5 | BR-R1 · FR-06 · FR-08 | `[[PAYMENT:75:120]] my payment failed` | `PAYMENT` ที่ 75 | `ALERT` | P1 | V2 |
| ★ TC-R2-1 | BR-R2 · FR-06 · FR-08 | `[[ORDER:59:120]] where is it` | หมวดอื่น · `conf_pct` 59 (ต่ำกว่าเส้น 60) | `WARN` | P1 | V3 |
| ★ TC-R2-2 | BR-R2 · FR-06 · FR-08 | `[[ORDER:60:120]] where is it` | 60 (เท่ากับเส้น) | `OK` | P1 | V3 |
| ★ TC-R2-3 | BR-R2 · FR-06 · FR-08 | `[[ORDER:61:120]] where is it` | 61 (สูงกว่าเส้น) | `OK` | P1 | V3 |
| ★ TC-R3-1 | BR-R3 · FR-06 · FR-08 | `[[ORDER:90:19]] where is it` | `reply_len` 19 (ต่ำกว่าเส้น 20) | `WARN` | P1 | V4 |
| ★ TC-R3-2 | BR-R3 · FR-06 · FR-08 | `[[ORDER:90:20]] where is it` | 20 (เท่ากับเส้น) | `OK` | P1 | V4 |
| ★ TC-R3-3 | BR-R3 · FR-06 · FR-08 | `[[ORDER:90:21]] where is it` | 21 (สูงกว่าเส้น) | `OK` | P1 | V4 |
| ★ TC-R4-1 | BR-R4 · BR-G7 · FR-08 | `help` | L 4 (ต่ำกว่าเส้น 5) · ค่าตั้งต้น `ORDER:90` = `OK` แต่ R4 ชนะ | `INVALID` | P1 | V5 |
| ★ TC-R4-2 | BR-R4 · FR-08 | `helps` | L 5 (เท่ากับเส้น) | `OK` | P1 | V5 |
| ★ TC-R4-3 | BR-R4 · FR-08 | `help!!` | L 6 (สูงกว่าเส้น) | `OK` | P1 | V5 |
| ★ TC-R4-4 | BR-R4 · FR-06 · FR-08 | `[[BILLING:90:120]] refund please` | หมวดนอก 11 หมวด (เก็บตามจริง) | `INVALID` | P1 | V5 |
| ★ TC-PRI-1 | BR-G7 · BR-R1 · BR-R3 · FR-08 | `[[PAYMENT:90:10]] card declined` | R1 (`ALERT`) + R3 (`WARN`) | `ALERT` (G7) | P1 | V6 |
| ★ TC-PRI-2 | BR-G7 · BR-R1 · BR-R4 · FR-08 | `[[REFUND:90:120]] hi` | L 2: R1 (`ALERT`) + R4 (`INVALID`) | `INVALID` (G7) | P1 | V6 |
| ★ TC-SSE-1 | FR-09 · FR-05 · FR-10 · NFR-06 | `[[ORDER:90:120]] where is it` (ข้อความตามไฟล์โจทย์หัวข้อ 9 ไม่เปลี่ยน) | ① หยุด Dispatcher ② ส่ง 1 บรรทัด ③ ที่ `/results` กด `result-open` ไป `/items/<id>` (`reply-draft` ยังว่าง) ④ รอ `reply-draft` `data-stream="open"` (EventSource ได้ `snapshot` แรกแล้ว) ⑤ เริ่มจับความยาว: ทุกครั้งที่หน้าเปลี่ยน ตรวจสถานะก่อน ถ้ายังไม่ใช่สถานะสุดท้ายจึงเก็บความยาวที่ **มากกว่าค่าก่อนหน้า** ⑥ เปิด Dispatcher ⑦ รอ `item-status` เป็นสถานะสุดท้าย · เปิด Dispatcher คืนใน `finally` | เก็บความยาวที่เพิ่มขึ้นได้ **อย่างน้อย 3 ครั้ง** ขณะสถานะยังไม่ใช่สถานะสุดท้าย (การยาวขึ้นที่มาพร้อมสถานะสุดท้ายไม่นับ) · เห็นการเปลี่ยนเป็นสถานะสุดท้ายจริง · สุดท้าย = `x` 120 ตัว และ `OK` · `data-ttft-ms` เป็นจำนวนเต็ม > 0 | P1 | — |

### 5.9 FR ที่เหลือ: ตัวช่วยบนหน้าเว็บ · สคริปต์ฝั่ง GPU · Dashboard (3 ข้อ · `extra.spec.ts`)

| รหัส | Requirement | เงื่อนไขก่อน · ข้อมูล | ขั้นตอน | ผลที่คาดหวัง | ระดับ | V |
|---|---|---|---|---|---|---|
| TC-UI-1 | FR-19 · FR-09 · FR-10 · FR-02 · BR-G12 · NFR-07 | reset · ให้สิทธิ์ clipboard · `staff1` ส่ง 3 บรรทัด `[[REFUND:90:120]] refund please` (`ALERT`) · `[[ORDER:59:120]] where is it` (`WARN`) · `where is my order` (`OK`) | ① ที่ `/results` เลือก `result-filter` = `ALERT` ② เลือกกลับเป็น "ทั้งหมด" ③ เปิด `/items/<id ของแถว ALERT>` แล้วกด `reply-copy` ④ เข้าสู่ระบบเป็น `staff2` แล้วเปิด `/items/<id>` เดิม ⑤ `staff2` เรียก `GET /api/items/<id>/stream` | ① เห็น 1 แถว `data-status="ALERT"` ② เห็น 3 แถว ③ `item-status` `data-status="ALERT"` · เห็น `reply-copied` · clipboard = ร่างทั้งข้อความ (`x` 120 ตัว) ④ ถูกพาไป `/login` ⑤ `403` | P1 | V14 |
| TC-AI-1 | FR-18 (ไปป์ไลน์ · ออฟไลน์) · FR-06 | Python ≥ 3.10 + `pytest` บนเครื่องที่รันชุดทดสอบ · ไม่ต้องมี GPU หรือ vLLM · การตรวจ shell บางข้อต้องมี `bash` (Git Bash บน Windows) | รัน `python -m pytest -q -p no:cacheprovider` ใน `hw/app/ai` (หน้าเว็บแสดงผล 25 บรรทัดท้ายเพื่อทำ GIF) | ทุกข้อผ่าน (บรรทัดสรุป `N passed` ไม่มี `failed` · `error` · `skipped` · `xfail` · `deselected`): เตรียมข้อมูลและ split ตาม SEED · helper ของการเทรน · `SYSTEM_PROMPT` ตรงกับ `web/lib/prompt.ts` · ตัวแปลงคำตอบ `common/parse.py` (JSON object เดียว · `conf_pct` จาก logprob) · กติกา · eval / loadgen แบบสตรีม / summary / failover กับ vLLM ปลอม · **เป็นการซ้อมแบบออฟไลน์** ผลจริงบน GPU เป็นหลักฐานของระยะ M/C | P2 | — |
| TC-DASH-1 | FR-18 (Live Training Dashboard) | `node` ≥ 22 · พอร์ต 3555 ว่าง | ① เริ่ม `node server.mjs --demo` ใน `hw/app/dashboard` (`TRACK=B` · `TAG=hw-7b-rt7t0a` · `NONCE=rt7t0axiapsj` · `DASH_PORT=3555`) ② เปิด `http://127.0.0.1:3555/` ที่ 1280 × 720 ③ หยุด server | ② เห็น 4 ช่อง `#p1` – `#p4` (Vast.ai Instances · `nvidia-smi` · กราฟ `train-log.csv`/`val-log.csv` · ความคืบหน้า eval) · `#tag` มี `hw-7b-rt7t0a` · หน้ามี nonce `rt7t0axiapsj` · `#clock` เป็นนาฬิกา UTC `HH:MM:SS` · `#gpus` ไม่ว่าง | P2 | — |

รวม 3 + 8 + 5 + 3 + 3 + 3 + 2 + 18 + 3 = **48 ข้อ** · P1 44 ข้อ · P2 4 ข้อ (TC-G1-3 · TC-G2-3 ไม่ได้อยู่ในแถว V7 โดยตรง · TC-AI-1 · TC-DASH-1 ไม่ได้อยู่ในหมวด V) · ลำดับไฟล์ที่ Playwright รัน: `common.spec.ts` (TC-TEL-1 ก่อน TC-FO-1) → `extra.spec.ts` → `rules.spec.ts`

---

## 6. Traceability

### 6.1 FR → Test Case

| FR | ชื่อ | Test Case | การครอบ |
|---|---|---|---|
| FR-01 | เข้าสู่ระบบ | TC-AUTH-1 · TC-AUTH-2 | เต็ม |
| FR-02 | สิทธิ์ (G12) | TC-AUTH-1 · TC-G8-3 · TC-G12-1 · TC-G12-2 (`admin1` → `/items/<id>` · stream · `/api/items` ถูกปฏิเสธ ไม่เห็นข้อความ) · TC-G12-3 · TC-UI-1 (`/items/<id>` ของอีกทีม → `/login` · stream `403`) | เต็มตามบทบาทในหมวด V14 · ช่องว่างที่เหลือ (API ไม่มี session → `401` · login ผิดไม่สร้าง session) ดู PLAN-REVIEW D3-b-17 |
| FR-03 | ส่งชุดข้อความ | TC-G1-1 · TC-G1-2 · TC-G1-3 · TC-G2-1 · TC-G2-2 · TC-G2-3 · TC-G3-1 · TC-G3-2 · TC-G6-1 · TC-G6-2 · TC-G12-2 | เต็มตามจุดในหัวข้อ 6.2 (`201` · `400` · `403` · `429`) · จุดที่ยังขาดดูข้อเสนอ P-B4 · P-B12 |
| FR-04 | Outbox และลำดับการหยิบ | TC-G4-1 · TC-G6-1 · TC-G6-2 (หยุดหยิบขณะงาน `PROCESSING` ยังทำต่อ) · TC-G1-1 | เต็ม |
| FR-05 | เรียกโมเดลแบบสตรีม | TC-SSE-1 · TC-TEL-1 (`X-Request-Id` / `X-Upstream` ที่บันทึกตรงกับล็อก) · TC-G1-1 · TC-FO-1 | เต็ม |
| FR-06 | แปลงคำตอบ (`conf_pct` จาก logprob · `reply_len`) | TC-R1-1 – TC-R1-5 · TC-R2-1 – TC-R2-3 (เส้น 74/75/76 และ 59/60/61 ถูกได้ต่อเมื่อ `floor(exp(logprob) × 100)` ถูก) · TC-R3-1 – TC-R3-3 · TC-R4-4 (หมวดนอกรายการเก็บตามจริง) · TC-AI-1 (กติกาเดียวกันใน `common/parse.py`: JSON object เดียว · token ทับค่า `category`) | เต็ม (JSON ไม่ครบ · code fence · ไม่มี logprob บนเว็บเป็น unit test ตาม TEST-DATA 2.2) |
| FR-07 | ลองซ้ำ (G5) | TC-G5-1 (`fail1` · `fail2`) · TC-G5-2 · unit test G5 (timeout 60 วินาทีถึงชิ้นสุดท้าย · ไม่มีครั้งที่ 4) | เต็ม |
| FR-08 | คิดสถานะ R1 – R4 · G7 | TC-R1-1 – TC-PRI-2 (17 ข้อ) | เต็ม |
| FR-09 | สตรีมคำตอบร่าง | TC-SSE-1 · TC-UI-1 (ร่างที่เก็บถาวรถูกคัดลอกครบ 120 ตัว) | เต็ม |
| FR-10 | หน้าผล `/results` | TC-G1-1 · TC-G3-1 (`data-urgent`) · TC-G4-1 (`data-seq`) · TC-G5-2 (`data-item` · `data-attempts`) · TC-G8-2 (`data-original-status`) · TC-G12-1 (`data-unit`) · TC-TEL-1 (`data-request-id`) · TC-SSE-1 (`result-open`) · TC-UI-1 (`result-filter` · `data-id`) | เต็ม |
| FR-11 | แก้ผล (G8) | TC-G8-1 · TC-G8-2 (แก้ซ้ำ + ประวัติ: ผู้แก้ · เวลา · เดิม → ใหม่ · เหตุผล) · TC-G8-3 · TC-G9-1 | เต็มสำหรับเหตุผล 9 / 10 / 11 ตัว · บทบาท · ประวัติ · แก้รายการ `ERROR`/ยังไม่เสร็จ → `409` ยังเป็นข้อเสนอ P-B11 |
| FR-12 | รายงานรายวัน | TC-G9-1 · TC-G10-1 | เต็ม |
| FR-13 | CSV | TC-G11-1 | เต็ม |
| FR-14 | หน้า `/telemetry` | TC-TEL-1 · TC-FO-1 · TC-G6-1 · TC-G6-2 (`telemetry-pending` = 200 รวม `PROCESSING`) · TC-G12-3 (`/api/telemetry` ของ staff → `403`) | เต็ม |
| FR-15 | `build-stamp` | TC-ENV-1 | เต็ม |
| FR-16 | โหมดจำลองและ API ทดสอบ | TC-ENV-1 · TC-G5-1 (`fail1` · `fail2`) · TC-G5-2 (`poison`) · TC-G6-2 (`hold50`) · TC-G4-1 · TC-G6-1 · TC-SSE-1 (`/api/test/dispatcher`) · TC-R4-4 (ส่วนนำที่หมวดนอกรายการ) · ทุกข้อ (`/api/test/reset`) | เต็ม |
| FR-17 | `BUG_MODE=1` | ทั้ง 48 ข้อรันซ้ำด้วย `BUG_MODE=1` ในระยะ D5 · ตัดสินต่อกติกาด้วย Test Case ในหัวข้อ 6.6 (EC-4) · รอบปกติ `BUG_MODE=0` ทั้ง 48 ข้อ = "ทำงานถูกทุกกติกา" | เต็ม (ผ่านการรัน D5) |
| FR-18 | ไปป์ไลน์บนเครื่องที่เช่า | TC-AI-1 (สคริปต์ train/serve/eval/loadgen/failover ซ้อมแบบออฟไลน์) · TC-DASH-1 (Live Training Dashboard โหมดสาธิต) · TC-TEL-1 (NGINX `least_conn` แบบ `c3`) · TC-FO-1 (Failover) · TC-SSE-1 (สตรีมผ่าน NGINX ไม่ถูกบัฟเฟอร์) | บางส่วน: ซ้อมแบบออฟไลน์ + ส่วน NGINX ในโหมดจำลอง · การรันจริงบน GPU รับรองในระยะ M/C (ข้อเสนอ P-B3) |
| FR-19 | ตัวกรองสถานะ · ปุ่มคัดลอก (Could) | TC-UI-1 (`result-filter` = `ALERT` เห็นเฉพาะแถว `ALERT` · `reply-copy` คัดลอกร่างเต็ม + `reply-copied`) | เต็ม |

### 6.2 BR → Test Case (ค่าขอบ ต่ำกว่า · เท่ากับ · สูงกว่า)

| BR | Test Case และจุดที่ครอบ |
|---|---|
| BR-G1 | TC-G1-3 (0 → ปฏิเสธ) · TC-G1-1 (30 → รับ) · TC-G1-2 (31 → ปฏิเสธ) |
| BR-G2 | TC-G2-1 (500 code point มีภาษาไทย → รับ) · TC-G2-2 (501 → ปฏิเสธทั้งชุด) · TC-G2-3 (บรรทัดว่าง 0 → ปฏิเสธทั้งชุด) |
| BR-G3 | TC-G3-1 (ด่วน 5 → รับ) · TC-G3-2 (ด่วน 6 → ปฏิเสธ) |
| BR-G4 | TC-G4-1 (ด่วนติดกัน 3 → ด่วนได้ · ติดกัน 4 → ปกติ · ด่วนทุกรายการก่อนปกติรายการที่ 3) |
| BR-G5 | TC-G5-1 (ล้ม 1 แล้วสำเร็จ → `attempts` 2 · ล้ม 2 แล้วสำเร็จ → `attempts` 3) · TC-G5-2 (ล้ม 3 → `ERROR` · รายการอื่นไม่กระทบ) · TC-FO-1 (เชื่อมต่อไม่ได้ → NGINX ข้ามไป ไม่เป็น `ERROR`) · unit test `tests/attempts.test.ts` (คำตอบที่ 59 / 59.999 วินาที → สำเร็จ · 60 / 61 วินาที → ถูกตัดเป็นครั้งที่ล้ม · timeout 3 ครั้ง → ล้มที่ครั้งที่ 3 ไม่มีครั้งที่ 4 · timeout แล้วตอบที่ 59 วินาที → สำเร็จครั้งที่ 2) |
| BR-G6 | TC-G6-1 (P + n = 199 · 200 → รับ · 201 → `429` + `Retry-After: 60` · ชุดด่วนตอน P = 200 → รับ) · TC-G6-2 (P จาก 2 ทีมและรวม `PROCESSING` · 208 → 60 · 209 → 120 · 216 → 120 · 217 → 180 วินาที) · unit test สูตร |
| BR-G7 | TC-PRI-1 (`ALERT` ชนะ `WARN`) · TC-PRI-2 (`INVALID` ชนะ `ALERT`) · TC-R4-1 (`INVALID` ชนะ `OK`) · TC-R4-4 |
| BR-G8 | TC-G8-1 (9 → ปฏิเสธ) · TC-G8-2 (10 · 11 → รับ · ป้ายเดิมยังอยู่ · แก้ซ้ำได้ประวัติ 2 แถวพร้อมผู้แก้ เวลา เหตุผล) · TC-G8-3 (บทบาทอื่น `403`) · TC-G9-1 (ใช้สถานะหลังแก้ในรายงาน) |
| BR-G9 | TC-G9-1 (ไม่นับ `INVALID` `ERROR` · `NA` · เปลี่ยนตามการแก้ป้าย) · TC-G10-1 (ปัด 59.85 → 59.9 · 60.14 → 60.1) · TC-G11-1 |
| BR-G10 | TC-G10-1 (59.9 `red` · 60.0 `none` · 60.1 `none`) · TC-G9-1 (50.0 `red` → 75.0 `none`) |
| BR-G11 | TC-G11-1 |
| BR-G12 | TC-AUTH-1 · TC-G8-3 · TC-G12-1 · TC-G12-2 (`admin1` เปิดรายละเอียด · SSE · `/api/items` ไม่ได้) · TC-G12-3 · TC-UI-1 (staff ทีมอื่นเปิด `/items/<id>` → `/login` · stream `403`) |
| BR-R1 | TC-R1-1 · TC-R1-2 · TC-R1-3 (เส้น 75 ของ `REFUND`) · TC-R1-4 (`CANCEL` 75) · TC-R1-5 (`PAYMENT` 75) · TC-PRI-1 · unit test (`CANCEL` และ `PAYMENT` ที่ 74 / 75 / 76) |
| BR-R2 | TC-R2-1 · TC-R2-2 · TC-R2-3 (เส้น 60) |
| BR-R3 | TC-R3-1 · TC-R3-2 · TC-R3-3 (เส้น 20) · TC-PRI-1 (`reply_len` 10 ร่วมกับ R1) |
| BR-R4 | TC-R4-1 · TC-R4-2 · TC-R4-3 (เส้น L = 5) · TC-R4-4 (หมวดนอกรายการ) · TC-PRI-2 (L 2) |

**สรุป:** BR 16 / 16 มี TC · FR 19 / 19 มี TC (FR-18 เป็นบางส่วน: ซ้อมแบบออฟไลน์ใน TC-AI-1 · TC-DASH-1 · การรันจริงเป็นหลักฐานระยะ M/C) · EC-3 = 35 / 35

### 6.3 Test Case ขั้นต่ำของโจทย์หัวข้อ 9 (18 / 18)

| หัวข้อ 9 | ผลที่โจทย์คาด | Test Case ในแผน |
|---|---|---|
| TC-R1-1 ถึง TC-R1-3 (`REFUND` 74 · 75 · 76) | `WARN` · `ALERT` · `ALERT` | TC-R1-1 – TC-R1-3 ✓ |
| TC-R1-4 · TC-R1-5 (`CANCEL` 75 · `PAYMENT` 75) | `ALERT` · `ALERT` | TC-R1-4 · TC-R1-5 ✓ |
| TC-R2-1 ถึง TC-R2-3 (`ORDER` 59 · 60 · 61) | `WARN` · `OK` · `OK` | TC-R2-1 – TC-R2-3 ✓ |
| TC-R3-1 ถึง TC-R3-3 (`reply_len` 19 · 20 · 21) | `WARN` · `OK` · `OK` | TC-R3-1 – TC-R3-3 ✓ |
| TC-R4-1 ถึง TC-R4-3 (`help` · `helps` · `help!!`) | `INVALID` · `OK` · `OK` | TC-R4-1 – TC-R4-3 ✓ |
| TC-R4-4 (`[[BILLING:90:120]] refund please`) | `INVALID` | TC-R4-4 ✓ |
| TC-PRI-1 (`[[PAYMENT:90:10]] card declined`) | `ALERT` | TC-PRI-1 ✓ |
| TC-PRI-2 (`[[REFUND:90:120]] hi`) | `INVALID` | TC-PRI-2 ✓ |
| TC-SSE-1 (หน้ารายละเอียดระหว่างประมวลผล) | `reply-draft` ยาวขึ้น ≥ 3 ครั้งก่อนสถานะสุดท้าย · `data-ttft-ms` จำนวนเต็ม > 0 | TC-SSE-1 ✓ · GIF `hw/evidence/gif/TC-SSE-1.gif` เป็นไฟล์ที่ไฟล์โจทย์หัวข้อ 10 บังคับ |

### 6.4 หมวด V ของผู้สอน → Test Case

| V | Test Case | V | Test Case |
|---|---|---|---|
| V1 | TC-ENV-1 · TC-AUTH-1 · TC-AUTH-2 · TC-G1-1 | V10 | TC-G5-1 · TC-G5-2 |
| V2 (R1) | TC-R1-1 – TC-R1-5 | V11 | TC-G6-1 · TC-G6-2 |
| V3 (R2) | TC-R2-1 – TC-R2-3 | V12 | TC-G8-1 · TC-G8-2 · TC-G8-3 |
| V4 (R3) | TC-R3-1 – TC-R3-3 | V13 | TC-G9-1 · TC-G10-1 · TC-G11-1 |
| V5 (R4) | TC-R4-1 – TC-R4-4 | V14 | TC-G12-1 · TC-G12-2 · TC-G12-3 · TC-G8-3 · TC-UI-1 |
| V6 (G7) | TC-PRI-1 · TC-PRI-2 | V15 | TC-TEL-1 |
| V7 | TC-G1-1 · TC-G1-2 · TC-G2-1 · TC-G2-2 | V16 | TC-FO-1 |
| V8 | TC-G3-1 · TC-G3-2 | V17 | ทั้งชุดรันด้วย `BUG_MODE=1` · ตัดสินต่อกติกาตามหัวข้อ 6.6 (D5 · EC-4) |
| V9 | TC-G4-1 | | |

### 6.6 Test Case ที่ใช้ตัดสิน EC-4 / V17 (ต่อกติกา)

V17 นับ **จำนวนกติกา** (ในกลุ่ม R1 – R4 และ G3 – G6) ไม่ใช่จำนวน Test Case ที่ล้ม · กติกาหนึ่งข้อ "ถูกจับได้" เมื่อ Test Case ในแถวของกติกานั้นอย่างน้อย 1 ข้อ **ผ่านในรอบ `BUG_MODE=0` และไม่ผ่านในรอบ `BUG_MODE=1`** และข้อความ Expected/Received ชี้ไปที่กติกานั้น · Test Case หลายข้อที่ล้มเพราะกติกาเดียวกันนับเป็น 1 กติกา · `BUG-HUNT.md` บันทึกรหัส Test Case ที่จับได้แยกต่อกติกา

| กติกา | Test Case ที่ตัดสิน |
|---|---|
| R1 | TC-R1-1 – TC-R1-5 · TC-PRI-1 |
| R2 | TC-R2-1 – TC-R2-3 |
| R3 | TC-R3-1 – TC-R3-3 |
| R4 | TC-R4-1 – TC-R4-4 · TC-PRI-2 |
| G3 | TC-G3-1 · TC-G3-2 |
| G4 | TC-G4-1 |
| G5 | TC-G5-1 · TC-G5-2 |
| G6 | TC-G6-1 · TC-G6-2 |

### 6.5 User Story → Test Case (ใช้ใน `hw/DELIVERY.md`)

| US | Test Case | US | Test Case |
|---|---|---|---|
| US-01 | TC-AUTH-1 · TC-AUTH-2 · TC-G12-1 · TC-UI-1 | US-13 | TC-G8-1 · TC-G8-2 · TC-G8-3 |
| US-02 | TC-G1-1 · TC-G1-2 · TC-G1-3 | US-14 | TC-G9-1 · TC-G10-1 |
| US-03 | TC-G2-1 · TC-G2-2 · TC-G2-3 | US-15 | TC-G11-1 |
| US-04 | TC-G3-1 · TC-G3-2 | US-16 | TC-G5-1 · TC-G5-2 · unit test G5 |
| US-05 | TC-G4-1 | US-17 | TC-G6-1 · TC-G6-2 |
| US-06 | TC-R4-4 · TC-R1-1 – TC-R3-3 (หมวด เจตนา ร่างแสดงในแถว) | US-18 | TC-TEL-1 · TC-G12-2 · TC-G12-3 |
| US-07 | TC-SSE-1 | US-19 | TC-TEL-1 (ทุกคำขอผ่าน NGINX ที่ตรวจ key) · TC-G12-2 |
| US-08 | TC-R1-1 – TC-R1-5 · TC-PRI-1 | US-20 | TC-FO-1 |
| US-09 | TC-R2-1 – TC-R2-3 | US-21 · US-22 | TC-AI-1 (ซ้อมสูตร `macro_f1_category` และ SLO แบบออฟไลน์) · ผลจริงระยะ C |
| US-10 | TC-R3-1 – TC-R3-3 | US-23 · US-24 | TC-UI-1 |
| US-11 | TC-R4-1 – TC-R4-4 · TC-PRI-2 | | |
| US-12 | TC-AUTH-1 (reviewer → `/results`) · TC-G8-2 | | |

---

## 7. ข้อมูลทดสอบ

| ชุด | ที่มา | ใช้ใน |
|---|---|---|
| บัญชี 4 บัญชี รหัส `Hw-test-pass` | README ข้อกำหนดเว็บส่วนที่ 2 | ทุกข้อ |
| ข้อความปกติ `where is my order` (ไม่มีส่วนนำ → `ORDER:90:120` → `OK`) · ข้อความเตือน `[[ORDER:59:120]] where is it` | ตัวแปร `OK_LINE` · `WARN_LINE` ใน `hw/test/e2e/tests/common.spec.ts` · `many(t, n)` ต่อท้ายเลข 3 หลักให้ไม่ซ้ำ | ทุกข้อของกติกากลาง |
| บรรทัดยาวพอดี code point | `lineOf(n)` = `ขอคืนเงินค่าสินค้า ` (19 code point · ภาษาไทยที่มีสระและวรรณยุกต์) + `a` × (n − 19) · ตรวจ `[...line].length` ในสคริปต์ก่อนส่ง | TC-G2-1 (500) · TC-G2-2 (501) |
| เหตุผลการแก้ป้าย | `wrong cat` = 9 · `หมวดไม่ตรง` = ห ม ว ด ไ ม ่ ต ร ง = 10 · `wrong label` = 11 (code point หลังตัดช่องว่าง) | TC-G8-1 · TC-G8-2 |
| ชุดรายงาน | TC-G10-1: U1 `OK` 82 + `WARN` 55 (ผ่าน API ชุดละ ≤ 30) · U2 `OK` 3 + `WARN` 2 · ตรวจสูตร ⌊(2000 × 82 + 137) ÷ 274⌋ = 599 · ⌊(2000 × 3 + 5) ÷ 10⌋ = 600 · ⌊(2000 × 83 + 138) ÷ 276⌋ = 601 | TC-G9-1 · TC-G10-1 · TC-G11-1 |
| ค่าขอบ R1 – R4 · G7 | ไฟล์โจทย์หัวข้อ 5 และ 9 · TEST-DATA หัวข้อ 2 (ข้อความหลังส่วนนำของ TC-R1-4 · TC-R1-5 ใช้ตามสคริปต์ ไม่มีผลต่อสถานะ) | TC-R* · TC-PRI-* |
| สตรีม | `[[ORDER:90:120]] where is it` → `x` 120 ตัว · 12 ชิ้น ห่าง ~100 ms · ttft ≈ 200 ms | TC-SSE-1 |
| ตัวกรองและปุ่มคัดลอก | `[[REFUND:90:120]] refund please` (`ALERT`) · `[[ORDER:59:120]] where is it` (`WARN`) · `where is my order` (`OK`) · TEST-DATA TD-UI-1 · TD-SSE-2 | TC-UI-1 |
| ชุดซ้อมฝั่ง GPU | `hw/app/ai/tests/` (vLLM ปลอม `fake_vllm.py` · ข้อมูลสังเคราะห์) · standard library + `pytest` | TC-AI-1 |
| ข้อความ G5 · G6 | `fail1 please check my order` · `fail2 please check my order` · `poison message here` · `many("hold50 where is my order", 10)` (เริ่มตอบหลัง ~50 วินาที) · ข้อความลับของ TC-G12-2 `order 4455 address 99 Sukhumvit` (ข้อความสมมติ) | TC-G5-1 · TC-G5-2 · TC-G6-2 · TC-G12-2 |
| ข้อมูลสาธิตของ Dashboard | `hw/app/dashboard` โหมด `--demo` | TC-DASH-1 |

**รหัสใน TEST-DATA กับรหัสในแผน:** `hw/docs/TEST-DATA.md` ใช้รหัส `TD-…` สำหรับแถวข้อมูล (และ `UT-…` สำหรับ unit test) · รหัส `TC-…` มีเฉพาะในแผนนี้และในชื่อ test · **รหัสที่ใช้ตัดสินผลคือรหัส TC ในแผนนี้** · ทุกแถวของ TEST-DATA มีคอลัมน์หรือหมายเหตุ "TC ที่รันได้" · การจับคู่หลัก: TD-G1-1 / TD-G1-4 / TD-G1-5 → TC-G1-3 / TC-G1-1 / TC-G1-2 · TD-G2-2 + TD-G2-4 / TD-G2-3 / TD-G2-9 → TC-G2-1 / TC-G2-2 / TC-G2-3 · TD-G3-2 / TD-G3-3 → TC-G3-1 / TC-G3-2 · TD-G4-1 → TC-G4-1 · TD-G5-1 → TC-G5-1 · TC-G5-2 · TD-G6-1 – 3 + TD-G6-7 → TC-G6-1 · TD-G8-1 / TD-G8-6 – 7 / TD-G8-9 → TC-G8-1 / TC-G8-2 / TC-G8-3 · TD-G9-1 – 3 · TD-G9-7 → TC-G9-1 · TD-G10-1 – 3 → TC-G10-1 · TD-G11-1 → TC-G11-1 · TD-AUTH-1 → TC-AUTH-1 · TC-AUTH-2 · TD-G12-1 / 2 / 4 → TC-G12-3 / TC-G12-1 + TC-UI-1 / TC-G12-2 · TD-SSE-1 → TC-SSE-1 · TD-SSE-2 + TD-UI-1 → TC-UI-1 · TD-LB-1 → TC-TEL-1 · TD-FO-1 → TC-FO-1 · TD-R*/TD-PRI-1/TD-PRI-2 → ★ รหัสเดียวกันที่ขึ้นต้น `TC-`

**กติกาข้อมูล:** ทุกข้อที่ใช้ข้อมูลรายการเริ่มด้วย reset (ข้อยกเว้นในหัวข้อ 5) ไม่พึ่งผลของข้ออื่น · ห้ามรันข้อที่ใช้รายงานรายวัน (TC-G9-1 · TC-G10-1 · TC-G11-1) ระหว่าง 23:55 – 00:05 เวลาไทย · ข้อความทดสอบเป็นข้อความสมมติ ไม่มีข้อมูลลูกค้าจริงและไม่ใช้ข้อความจากชุดวัดผลลับ

## 8. Exit Criteria (ตัวเลข)

| # | เงื่อนไข | ค่าของแทร็ก B |
|---|---|---|
| EC-1 | Test Case ขั้นต่ำของโจทย์ผ่าน 100% | ★ 18 / 18 ผ่าน |
| EC-2 | Test Case ทั้งหมดผ่าน ≥ 95% · **ทุกข้อ P1 ผ่าน** (รวมทุกข้อที่หมวด V และความเป็นส่วนตัวใช้) และไม่มีข้อที่ล้มซึ่งจัดเป็น "เว็บผิด" | ผ่าน ≥ 46 / 48 (48 × 0.95 = 45.6 → 46) · P1 44 / 44 · "เว็บผิด" = 0 · ข้อที่ยอมให้ล้มได้มีเฉพาะ P2 (TC-G1-3 · TC-G2-3 · TC-AI-1 · TC-DASH-1) และต้องจัดสาเหตุใน TEST-REPORT |
| EC-3 | ทุก FR และ BR ใน `REQUIREMENTS.md` มี Test Case ≥ 1 ข้อ | **35 / 35 = 100%** ของการโยงถึง Test Case (FR 19 / 19 + BR 16 / 16 · หัวข้อ 6.1 – 6.2) · ข้อที่ครอบเพียงบางส่วนระบุไว้ในคอลัมน์ "การครอบ" · FR-18 ครอบด้วยการซ้อมแบบออฟไลน์ (TC-AI-1 · TC-DASH-1) และส่วน NGINX ในโหมดจำลอง · ส่วนที่รันจริงบน GPU เป็นหลักฐานระยะ M/C |
| EC-4 | เปิด `BUG_MODE=1` แล้วชุดทดสอบจับบั๊กที่ฝังไว้ได้ | ≥ 3 **กติกาที่ต่างกัน** ตามหัวข้อ 6.6 (ผ่านใน `BUG_MODE=0` และไม่ผ่านใน `BUG_MODE=1`) · รหัส Test Case ที่จับได้บันทึกต่อกติกาใน `BUG-HUNT.md` · ผลดิบ `hw/test/evidence/bughunt/` · ผลนี้คือการรันของทีมเอง ไม่ใช่ผลของชุดทดสอบผู้สอน (V17) |
| EC-5 | ความเร็วโหมดจำลอง | TC-G1-1: 30 ข้อความเป็นสถานะสุดท้ายใน ≤ 60 วินาที · `/api/health` ตอบภายใน ≤ 600 วินาทีหลัง `docker compose up -d --build` จาก clone ใหม่ |
| EC-6 | unit test ของเว็บผ่านทั้งหมด | `cd hw/app/web && npm run test:unit` → 113 / 113 (รวม G5 13 ข้อ) |

**ระงับการรัน (Suspension):** TC-ENV-1 ล้ม · `POST /api/test/reset` ไม่ได้ `200` · ข้อสิทธิ์หรือความเป็นส่วนตัวข้อใดล้ม (TC-G12-* · TC-G8-3 · TC-UI-1 = สิทธิ์พังหรือข้อความลูกค้ารั่ว) → หยุดทั้งรอบ แจ้งทีมพัฒนา แก้แล้วรันใหม่ทั้งชุด · Playwright รันต่อจนจบชุดเสมอ (`retries: 0`) ผู้รันจึงต้องอ่านผลของข้อเหล่านี้ใน `results.json` ก่อนนำผลรอบนั้นไปใช้ · ผลรอบที่เข้าเงื่อนไขระงับไม่นับเป็นผลส่งมอบ · **กลับมารันต่อ (Resumption)** เมื่อ E1 – E3 ผ่านอีกครั้ง และรันใหม่ทั้งชุด

## 9. วิธีรันและการเก็บผล

```bash
# 1) เปิดเว็บโหมดจำลอง (project supporttriage · พอร์ต 3430)
cd hw/app && cp .env.example .env && docker compose up -d --build
# 2) unit test ของเว็บ (EC-6) แล้วรันทุก Test Case (วิดีโอ 1280×720 ต่อ test · workers 1)
(cd web && npm ci && npm run test:unit)
cd ../test/e2e && npm ci && npx playwright install chromium
npx playwright test                 # ผลรวมที่ results/results.json
# 3) แปลงวิดีโอเป็น GIF ต่อรหัส → hw/evidence/gif/TC-*.gif
npm run gifs                        # 10 fps · กว้าง 960 px · ≤ 20 วินาที (ยาวกว่านี้เร่งความเร็ว) · ≤ 3 MB · ล้ม (exit 1) ถ้าข้อใดไม่มีวิดีโอหรือ GIF เกิน 3 MB
# 4) ตารางผลรายข้อสำหรับ hw/test/TEST-REPORT.md
npm run summary
# 5) D5: เปิด BUG_MODE=1 แล้วรันชุดเดียวกัน เก็บผลแยก
#    (แก้ .env เป็น BUG_MODE=1 → docker compose up -d --build)
RESULTS_FILE=../evidence/bughunt/results.json OUTPUT_DIR=../evidence/bughunt/test-results npx playwright test
```

- ชื่อ test ทุกตัวขึ้นต้นด้วยรหัส TC และหน้าเว็บในวิดีโอมีป้ายรหัส TC สีเหลืองที่มุมขวาล่าง ทำให้ GIF แต่ละไฟล์บอกตัวเองได้ว่าเป็นข้อใด · `TC-SSE-1.gif` ต้องเห็นตัวอักษร `x` ใน `reply-draft` ยาวขึ้นทีละช่วงก่อนสถานะเป็น `OK` (ผู้ตรวจดูด้วยตา)
- ข้อที่ไม่ผ่านจัดเป็น 3 แบบใน `TEST-REPORT.md`: **เว็บผิด** · **แผนผิด** · **สคริปต์ผิด** พร้อมความรุนแรง สูง / กลาง / ต่ำ

## 10. ความเสี่ยงของแผนและการรัน

| ระดับ | ความเสี่ยง | ผลกระทบ | การรับมือ |
|---|---|---|---|
| สูง | reset ชนกับ Dispatcher เป็น deadlock (B-1 · โค้ดเดียวกับแทร็ก A ที่วัดได้ 5 / 40 ครั้งก่อนแก้) | ทุกข้อเริ่มด้วย reset · ข้อมูลเก่าค้าง | ตรวจว่าการแก้ใน `route.ts` ถูก commit · E3 · `reset()` ใน `helpers.ts` ตรวจ `200` ทุกครั้ง |
| สูง | TC-FO-1 หยุด `mock-ai-1` ของชุดที่ใช้ร่วมกัน · NGINX พัก upstream ที่ล้มไว้ 30 วินาที (`fail_timeout=30s`) | ถ้าไม่เปิดคืน หรือ TC-TEL-1 รันภายใน 30 วินาทีหลัง TC-FO-1 แถว `8002` จะได้ count 0 | เปิดคืนใน `finally` · TC-TEL-1 ต้องรันก่อน TC-FO-1: ลำดับในไฟล์ `common.spec.ts` รับประกันแล้ว (TC-FO-1 เป็นข้อสุดท้ายของไฟล์ · `workers: 1`) · ถ้ารันซ้ำเฉพาะข้อ ให้รอ 30 วินาทีหลัง TC-FO-1 · ห้าม restart `nginx` เดี่ยว ๆ (mock ใช้ network ของ `nginx` ต้อง recreate ทั้ง 3 ตัว) |
| กลาง | TC-SSE-1 ขึ้นกับจังหวะ: ถ้าเปิด Dispatcher ก่อนหน้า `/items/<id>` เชื่อม SSE ร่างอาจมาเป็นก้อนใหญ่ | นับการยาวขึ้นได้น้อยกว่า 3 | สคริปต์รอ `data-stream="open"` (ได้ `snapshot` แรกแล้ว) ก่อนเปิด Dispatcher · สำรวจแล้วว่าได้ 12 ครั้ง (ห่าง ~100 ms) · ใช้ข้อความตามไฟล์โจทย์เท่านั้น ไม่เปลี่ยน `reply_len` |
| กลาง | TC-G6-2 ต้องเติมงาน 190 รายการก่อนงาน `hold50` เริ่มตอบ (~50 วินาที) | ถ้าเครื่องช้ามากจนเกิน ข้อนี้ **ล้ม** (ขั้น ⑥ นับ `PROCESSING` ได้น้อยกว่า 10) ไม่ผ่านแบบผิด ๆ | เติมผ่าน API · ปกติใช้ ~4 วินาที |
| กลาง | GIF ยาวเกิน 20 วินาที (TC-G6-1 · TC-G10-1 · TC-FO-1 · TC-AI-1) | ถูกเร่งความเร็ว · เพดาน 90 MB รวม GIF ของ Test Case 48 ไฟล์ **และ** GIF ฉาก GPU 3 ไฟล์ (ระยะ C) → งบของ Test Case ≤ 81 MB | เตรียมข้อมูลจำนวนมากผ่าน API · TC-AI-1 แสดงเฉพาะผลสรุปบนหน้า · `make-gifs.mjs` ลดสีเมื่อเกิน 3 MB |
| กลาง | TC-AI-1 ต้องมี Python + `pytest` · TC-DASH-1 ต้องใช้พอร์ต 3555 · TC-UI-1 ต้องได้สิทธิ์ clipboard | เครื่องที่ขาดสิ่งเหล่านี้ล้มทั้งที่โค้ดถูก (จัดเป็น "สคริปต์ผิด"/สภาพแวดล้อม) | ตรวจใน E4 · timeout ของ TC-AI-1 300 วินาที |
| กลาง | ชุด 205 รายการของ TC-G6-1 ใช้เวลาระบาย ~37 วินาทีหลังเปิด Dispatcher (`reply_len` 120 = ~1.4 วินาทีต่อรายการ) | ถ้า test ถัดไป reset ระหว่างนั้น worker รุ่นเก่าต้องถูกทิ้งถูกต้อง | การสำรวจยืนยันว่า reset ระหว่างประมวลผลไม่ทิ้งแถวค้าง (แทร็ก A C3 ข้อ 12 · โค้ดเดียวกัน) |
| กลาง | `hw/app/logs/nginx_access.log` เป็นไฟล์เดียวต่อเนื่อง ไม่ล้างตอน reset | TC-TEL-1 อาจเจอบรรทัดของรอบก่อน | ตรวจด้วย `request_id` ของแถวในรอบนี้เท่านั้น |
| ต่ำ | รายงานใช้วันที่เวลาไทยของเครื่อง | รันคร่อมเที่ยงคืนแล้วรายการแยกวัน | ห้ามรันกลุ่ม 5.5 ระหว่าง 23:55 – 00:05 |

## 11. ข้อเสนอเพิ่ม (ยังไม่อยู่ในชุดรัน)

ข้อเหล่านี้ยัง **ไม่นับ** ใน 48 ข้อ และไม่มี GIF · ถ้าทีมรับข้อใด ต้องเพิ่ม test ใน `hw/test/e2e/tests/` และ GIF ก่อนย้ายเข้าหัวข้อ 5

**ย้ายเข้าชุดรันแล้ว (รุ่น 1.1):** P-B1 ส่วน `staff2` → `/items/<id>` และ stream ของทีมอื่น → **TC-UI-1** · P-B2 (ตัวกรองและปุ่มคัดลอก) → **TC-UI-1** · P-B3 ส่วนหน้า Dashboard โหมดสาธิต → **TC-DASH-1** และการซ้อมโค้ดของไปป์ไลน์แบบออฟไลน์ → **TC-AI-1**

**ย้ายเข้าชุดรันแล้ว (รุ่น 1.2 · ตามรีวิว D3):** P-B1 ส่วนที่เหลือ (`admin1` → `/items/<id>` · SSE) → **TC-G12-2** · P-B5 (`Retry-After` 8 · 9 · 16 · 17) → **TC-G6-2** (เพิ่มงานจาก 2 ทีมและงาน `PROCESSING`) · P-B6 (timeout 60 วินาที) → unit test `tests/attempts.test.ts`

| รหัสข้อเสนอ | Requirement ที่ปิดช่องว่าง | ขั้นตอน | ผลที่คาดหวัง | เหตุผล |
|---|---|---|---|---|
| P-B3 (ส่วนที่เหลือ) | FR-18 (ผลจริง) | test อ่านไฟล์ผลหลังระยะ M/C: `results/train/split.json` · `train-config.json` · `prompt.md` · `results/quality/*predictions.jsonl` · `results/serving/summary.json` · `failover_timeline.json` | split 8,000 + 800 ตาม SEED 2785623519 · predictions 200 บรรทัด × 2 รุ่น · มี c1 c2 c3 · error ช่วง [40, 90) = 0 | TC-AI-1 · TC-DASH-1 ซ้อมโค้ดและหน้าเท่านั้น · ข้อนี้ตรวจหลักฐานการรันจริงซ้ำได้ |
| P-B11 | FR-11 · BR-G8 (`ERROR` แก้ไม่ได้ · ชนิดของ body) | `reviewer1` ที่แถว `poison` (`ERROR`) · เรียก API แก้ผลตรงด้วย body ที่ `status`/`reason` ไม่ใช่สตริง (TEST-DATA TD-G8-11 · TD-G8-12) | ไม่มีปุ่ม `override-open` · `409` · `400` · `overrides` ไม่เพิ่ม | โค้ดตรวจแล้วแต่ยังไม่มี TC ที่รันได้ |
| P-B12 | FR-03 · BR-G1 · BR-G2 (การแบ่งบรรทัด) | 30 บรรทัด + ขึ้นบรรทัด 1 ตัว · + 2 ตัว · CRLF · `text` ไม่ใช่สตริง (TD-G1-6 · TD-G1-7 · TD-G1-9 · TD-G2-14) | รับ 30 · ปฏิเสธ · รับ 3 · `400` | ยืนยันกติกาขึ้นบรรทัดท้ายข้อความ |
| P-B4 | BR-G2 (จุดที่ตาราง BR ระบุแต่ชุดรันไม่ครอบ) | `a`×499 · `ที่`×166 + `ok` (500) · `ที่`×167 (501) · `[[REFUND:90:120]] ` + `a`×500 / ×501 · ส่วนนำล้วน | รับ · รับ · ปฏิเสธ · รับ / ปฏิเสธ · ปฏิเสธ | ยืนยันว่าส่วนนำไม่นับและนับเป็น code point (สำรวจ C1 ผ่านแล้ว) |
| P-B7 | BR-R1 · BR-R2 · BR-R4 (กรณีเสริมของ TEST-DATA) | `[[CANCEL:74:120]]` · `[[CANCEL:76:120]]` · `[[PAYMENT:74:120]]` · `[[PAYMENT:76:120]]` · `[[DELIVERY:59:120]]` · `[[ACCOUNT:74:120]]` · `[[REFUND:90:120]] help` | `WARN` · `ALERT` · `WARN` · `ALERT` · `WARN` · `OK` · `INVALID` | ครบเส้น 74/75/76 ของ `CANCEL` และ `PAYMENT` ผ่านหน้าเว็บ (unit test ครอบสูตรนี้แล้ว) · R1 ไม่ใช้กับหมวดอื่น · ส่วนนำไม่นับใน L |
| P-B8 | BR-G4 (ไม่มีปกติรอ) | หยุด → ด่วน 5 + ด่วน 1 → เปิด | `data-seq` 1 – 6 เป็นด่วนทั้งหมด | ครบกรณี "ไม่มีปกติรอ" |
| P-B9 | FR-16 (ความทนของ reset) | reset 20 ครั้งติดกันขณะว่าง และ 5 ครั้งระหว่างประมวลผลชุด 30 ข้อความ | ทุกครั้ง `200` · ไม่มีแถวเหลือ · `data-seq` ใหม่เริ่มที่ 1 | กันการถดถอยของ B-1 |
| P-B13 | BR-G9 · NFR-09 (เส้นเที่ยงคืนเวลาไทย) | unit test ของฟังก์ชันแปลงเวลาที่ส่งเป็นวันไทย: `16:59:59.999Z` → วันเดิม · `17:00:00.000Z` → วันถัดไป · รายงานเลือกวันที่ชัดเจน | วันที่ตามเวลาไทย | ปิดช่องว่างที่ยอมรับไว้ในหัวข้อ 2.2 (D3-b-10) |
| P-B10 | FR-14 (upstream ล่มทั้งหมด) | หยุด `mock-ai-0` และ `mock-ai-1` → ส่ง 1 ข้อความ → `/telemetry` | `ERROR` · `data-attempts="3"` · `upstream-row` ยังเป็น 2 แถว ทั้งคู่ `down` | ผลสำรวจ B-4 (เดิมมีแถว `ai_backend`) · โค้ดปัจจุบันใช้เฉพาะค่า `host:port` ของ `X-Upstream` แล้ว ข้อนี้กันการถดถอย |

## 12. ประวัติการแก้

| รุ่น | วันที่ | สิ่งที่เปลี่ยน |
|---|---|---|
| 1.0 | 16 ธ.ค. 2569 | ร่างแรก 44 ข้อ ตามรายการ Test Case ที่ทีมใช้รัน Playwright · Traceability FR/BR · ข้อเสนอ P-B1 – P-B10 จากผลสำรวจ C1 – C7 |
| 1.1 | 16 ธ.ค. 2569 | เพิ่ม TC-UI-1 · TC-AI-1 · TC-DASH-1 (`extra.spec.ts`) → 47 ข้อ · EC-3 = 35 / 35 · TC-G6-1 ตรวจ `telemetry-pending` และข้อความ `Retry-After` · TC-G9-1 เขียนผลที่คาดให้ชัดว่าอัตราปกติไม่นับ `INVALID`/`ERROR` · TC-G12-3 ตรวจ `/api/telemetry` `403` · TC-FO-1 ตรวจแถว GPU 0 เป็น `up` และระบุว่าต้องรันหลัง TC-TEL-1 · `DISPATCH_CONCURRENCY` 8 → 32 · รหัสของ TEST-DATA เปลี่ยนเป็น `TD-…` · ย้าย P-B1 (บางส่วน) P-B2 P-B3 (บางส่วน) ออกจากข้อเสนอ · เพิ่ม P-B11 · P-B12 |
| 1.2 | 16 ธ.ค. 2569 | แก้ตามรีวิวไขว้ D3 ของ Codex (`PLAN-REVIEW.md`): ข้อรุนแรงสูง 2 ข้อแก้ครบ → TC-SSE-1 นับเฉพาะการยาวขึ้นก่อนสถานะสุดท้ายและรอ `snapshot` แรก · TC-G12-2 ตรวจ `admin1` กับหน้ารายละเอียด SSE และ `/api/items` · Suspension รวม TC-UI-1 · ข้อกลางที่แก้ไปด้วย: TC-G6-2 ใหม่ (48 ข้อ · `Retry-After` 4 จุด · 2 ทีม · `PROCESSING`) · TC-G5-1 เพิ่ม `fail1` · TC-G8-2 แก้ซ้ำและตรวจประวัติ · unit test G5 ด้วยนาฬิกาปลอม (EC-6) · หัวข้อ 6.6 ตัดสิน EC-4 ต่อกติกา · EC-2 บังคับ P1 ผ่านทั้งหมด · งบ GIF รวมฉาก GPU · TC-AI-1 ไม่ยอมรับ `skipped` · P-B7 ครบ 74/76 · ย้าย P-B1 · P-B5 · P-B6 เข้าชุดรัน · เพิ่ม P-B13 |
