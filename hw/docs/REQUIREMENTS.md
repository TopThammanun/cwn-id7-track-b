# Software Requirements Specification · ข้อ 5 SupportTriage (แทร็ก B)

> **ระบบ:** SupportTriage — จัดหมวดข้อความขอความช่วยเหลือและสตรีมคำตอบร่าง (`Qwen/Qwen3-4B-Instruct-2507` + LoRA · vLLM 2 GPU หลัง NGINX)
> **อ้างอิง:** โจทย์กลาง `05_Final_Homework/README.md` (กติกากลาง G1–G12 · ข้อกำหนดของเว็บเพื่อการตรวจ · การวัด Serving) · โจทย์ `05_Final_Homework/problems/05_supporttriage.md` (§1.1 บทสัมภาษณ์ · §4 Input/Output · §5 R1–R4 · §7 เกณฑ์คุณภาพ · §8 SLO) · [USER-STORIES.md](USER-STORIES.md) · [DESIGN.md](DESIGN.md)
> **ค่าประจำข้อ:** เลขผู้สอบ `7` · ป้ายเครื่อง `hw-7b-rt7t0a` · `nonce = rt7t0axiapsj` · `SEED = 2785623519`

---

## 1. Functional Requirements (FR)

| รหัส | หมวด | ข้อกำหนด | ระดับ |
|---|---|---|---|
| **FR-01** | เข้าสู่ระบบ | หน้า `/login` (`login-username` · `login-password` · `login-submit` · `login-error`) ตรวจรหัสผ่าน (scrypt) ของ 4 บัญชี `staff1` · `staff2` · `reviewer1` · `admin1` · สำเร็จแล้วสร้าง session token สุ่ม 32 ไบต์ใน cookie `hw_session` (HttpOnly · SameSite=Lax) เก็บในตาราง `sessions` แล้วพาไปหน้าแรกตามบทบาท (staff → `/submit` · reviewer → `/results` · admin → `/telemetry`) · รหัสผิดแสดง `login-error` และไม่สร้าง session | Must |
| **FR-02** | สิทธิ์ (G12) | ตรวจบทบาทที่ฝั่ง server ทุกหน้าและทุก API: staff ใช้ `/submit` · `/results` · `/items/<id>` เฉพาะหน่วยงานตัวเอง · reviewer ใช้ `/results` · `/items/<id>` ทุกหน่วยงาน · แก้ผล · `/report` + CSV · admin ใช้ `/telemetry` อย่างเดียว · หน้าที่ไม่มีสิทธิ์ `redirect('/login?denied=1')` (รวม `/items/<id>` ของอีกหน่วยงาน) · API ไม่มี session ตอบ `401` บทบาทผิดตอบ `403` · `GET /api/items/<id>/stream` ของอีกหน่วยงานตอบ `403` | Must |
| **FR-03** | ส่งชุดข้อความ | หน้า `/submit` มี `submit-text` (textarea 1 บรรทัด = 1 ข้อความ) · `submit-urgent` · `submit-send` · `submit-error` · `submit-success` · ส่งไป `POST /api/batches` body `{"text": "...", "urgent": bool}` (`text` ต้องเป็นสตริง JSON ไม่เช่นนั้น `400`) · แบ่งบรรทัดตาม G1/G2: CRLF → LF · ตัดขึ้นบรรทัด **ตัวเดียว** ท้ายข้อความ · บรรทัดว่างหรือมีแต่ช่องว่างที่เหลือ → ปฏิเสธ · ตรวจ G1 · G2 · G3 ก่อน แล้วตรวจ G6 และบันทึกทั้งชุดในธุรกรรมเดียวที่ถือ `pg_advisory_xact_lock(42)` · ตอบ `201` (รับ) · `400` (ผิด G1/G2/G3) · `401` (ไม่มี session) · `403` (ไม่ใช่ staff) · `429` + `Retry-After` (G6) · ปฏิเสธแล้วไม่บันทึกรายการใดของชุดนั้น | Must |
| **FR-04** | Outbox และลำดับการหยิบ (G4) | รายการที่รับแล้วเป็นแถว `items` สถานะ `QUEUED` (Outbox) · Dispatcher ใน process ของเว็บ (worker `DISPATCH_CONCURRENCY` ตัว ค่าเริ่มต้น 32 · pool ฐานข้อมูล 40) หยิบทีละรายการในธุรกรรมที่ล็อก `dispatcher_state` (`FOR UPDATE`) อ่านหัวคิวด่วนและปกติในคำสั่งเดียว (`SELECT DISTINCT ON (urgent) id, urgent ... ORDER BY urgent, id`) แล้วล็อกแถวที่เลือกด้วย `FOR UPDATE SKIP LOCKED` ตามกติกา 4 : 1 · ให้เลข `seq` (เริ่ม 1 เพิ่มทีละ 1 ทั้งระบบ) และนับ `urgent_streak` เฉพาะการหยิบครั้งแรก (รายการที่ถูกหยิบซ้ำคง `seq` เดิม) · ตั้งสถานะ `PROCESSING` · ตอนเริ่ม รายการที่ค้าง `PROCESSING` กลับเป็น `QUEUED` · หยุด/เปิดได้ด้วย `dispatcher_state.paused` | Must |
| **FR-05** | เรียกโมเดลแบบสตรีม | Dispatcher ส่ง 1 คำขอต่อ 1 ครั้งที่ลอง ไป `POST <AI_BASE_URL>/v1/chat/completions` พร้อม `Authorization: Bearer <AI_API_KEY>` · `X-Attempt: k` · body แบบ OpenAI-compatible (`stream: true` · `temperature: 0` · `max_tokens: 256` · `logprobs: true` · `top_logprobs: 1` · `stream_options.include_usage: true`) และ system prompt ชุดเดียวกับที่ใช้เทรน วัดผล และยิงโหลด · อ่าน `X-Request-Id` · `X-Upstream` จาก response header แล้วเก็บตามที่ได้รับ | Must |
| **FR-06** | แปลงคำตอบ | ต่อ `delta.content` ของทุก chunk เป็นข้อความเต็ม แล้ว `JSON.parse(text.trim())` — **ทั้งข้อความต้องเป็น JSON object เดียว** (ไม่ตัด code fence หรือข้อความรอบนอก) ที่ `category` · `intent` · `reply` เป็น string · `answer` = `category` ตัวพิมพ์ใหญ่ตัดช่องว่าง · `intent` ตัวพิมพ์เล็กตัดช่องว่าง · `conf_pct` = `floor(exp(ผลรวม logprob ของ token ที่ทับช่วงตัวอักษรของค่า category) × 100)` ไม่บวกค่าเผื่อ · `reply_len` = จำนวน code point ของ `reply` หลังตัดช่องว่าง · เก็บ `raw` = `{text, logprobs, completion_tokens}` · แปลงไม่ได้ หรือไม่มี token logprob ทับค่า `category` = ครั้งนั้นล้มเหลว | Must |
| **FR-07** | ลองซ้ำ (G5) | แต่ละรายการลองได้ไม่เกิน 3 ครั้งต่อเนื่องใน worker เดียว (ไม่คืนเข้าคิว) · ครั้งที่ k ตั้ง `attempts = k` ก่อนเรียก และเริ่มที่ `attempts + 1` งบ 3 ครั้งจึงนับต่อเนื่องแม้ web เริ่มใหม่ · ล้มเหลว = HTTP ไม่ใช่ 200 · ต่อไม่ได้ · ไม่ถึง `[DONE]` ภายใน 60 วินาที · สตรีมขาด · คำตอบแปลงไม่ได้ · ล้มเหลวแล้วรอ 300 ms ก่อนครั้งถัดไป · ครบ 3 ครั้ง → `ERROR` (`status` = `original_status` = `ERROR` · `answer = null`) ไม่มีครั้งที่ 4 | Must |
| **FR-08** | คิดสถานะ (R1–R4 · G7) | เว็บคิดสถานะด้วยฟังก์ชันเดียวใน `web/lib/rules.ts` ทั้งโหมดจำลองและโหมด GPU ตอนบันทึกผล: `status = original_status = rules(answer, item)` ตามลำดับ `INVALID` > `ALERT` > `WARN` > `OK` · L คิดจากข้อความหลังตัดส่วนนำของโหมดจำลองและช่องว่างหัวท้าย | Must |
| **FR-09** | สตรีมคำตอบร่าง | Dispatcher แยกค่า `reply` ที่ยาวขึ้นจากสตรีมแล้วส่งเข้า event bus ใน process (`globalThis`) · `GET /api/items/<id>/stream` เป็น SSE (`text/event-stream`) ที่ส่ง **event มีชื่อ**: `snapshot` `{status, reply, ttftMs}` ก่อน · `attempt` `{attempt}` เมื่อเริ่มแต่ละครั้ง (หน้าเว็บล้างร่างเดิม) · `draft` `{reply, ttftMs}` ทุกครั้งที่ร่างเปลี่ยน · จบด้วย `done` `{status, reply, ttftMs}` · `ping` ทุก 15 วินาที · หน้า `/items/<id>` แสดง `reply-draft` ที่ยาวขึ้นระหว่างโมเดลยังตอบ มี `data-ttft-ms` (จำนวนเต็ม ≥ 1 = เวลาจากที่ Dispatcher ส่งคำขอถึง chunk แรกที่มีข้อความ) และ `item-status` (`data-status`) · เก็บ `reply` · `ttft_ms` ลงฐานข้อมูลเมื่อจบ | Must |
| **FR-10** | หน้าผล `/results` | แสดงทุกรายการที่ผู้ใช้มีสิทธิ์เห็นในหน้าเดียว ไม่แบ่งหน้า (≥ 300 แถว) รายการใหม่อยู่บน · `result-row` มี `data-item` (ลำดับบรรทัดในชุด เริ่ม 1) · `data-unit` · `data-urgent` · `data-status` · `data-original-status` · `data-seq` · `data-attempts` · `data-upstream` · `data-request-id` · `data-id` · แสดงหมวด เจตนา `conf_pct` `reply_len` · ลิงก์ `result-open` ไป `/items/<id>` · ปุ่ม `override-open` เฉพาะ reviewer และเฉพาะแถว `OK` `WARN` `ALERT` `INVALID` · หน้าอ่านข้อมูลใหม่ทุก 1 วินาที | Must |
| **FR-11** | แก้ผล (G8) | กล่องโต้ตอบ `override-status` (`OK` · `WARN` · `ALERT` · `INVALID`) · `override-reason` · `override-submit` · `override-error` · reviewer เท่านั้น · `status` และ `reason` ต้องเป็นสตริง JSON (ไม่เช่นนั้น `400`) · เหตุผลหลังตัดช่องว่าง ≥ 10 code point · แก้ได้เฉพาะรายการที่สถานะปัจจุบันเป็น `OK` `WARN` `ALERT` `INVALID`: ยัง `QUEUED`/`PROCESSING` → `409` · **`ERROR` แก้ไม่ได้ → `409`** · บันทึกแถวใหม่ใน `overrides` (append-only: `from_status` · `to_status` · `reason` · `user_id` · `username` · `created_at`) และ `items.status` = ใหม่ · `overridden = true` · `original_status` ไม่เปลี่ยน | Must |
| **FR-12** | รายงานรายวัน (G9 · G10) | `/report` มี `report-date` (input type=date เริ่มที่วันนี้ตาม Asia/Bangkok) · `report-row` 1 แถวต่อหน่วยงาน (`U1` · `U2` แสดงเสมอแม้ไม่มีรายการ) · นับตามสถานะปัจจุบันของรายการที่ `submit_date` = วันที่เลือก · `total` = OK + WARN + ALERT + INVALID + ERROR · `ok_rate` ทศนิยม 1 ตำแหน่ง ปัดครึ่งขึ้นด้วยเลขจำนวนเต็ม · ตัวหาร 0 → `NA` · `data-alert="red"` เมื่อ `ok_rate` < 60.0 · หน้าอ่านข้อมูลใหม่ทุก 2 วินาที · `GET /api/report` และ `/api/report/csv`: ไม่ส่ง `date` → วันนี้ (Asia/Bangkok) · วันที่ไม่จริงหรือรูปแบบผิด (เช่น `2026-02-30` · `abc`) → `400` | Must |
| **FR-13** | CSV (G11) | ปุ่ม `report-export-csv` ดาวน์โหลด CSV ของวันที่เลือก คอลัมน์ `date,unit,total,ok,warn,alert,invalid,error,ok_rate` ตัวเลขตรงกับ `report-row` · ไม่มี BOM · ไม่มีข้อความลูกค้า | Must |
| **FR-14** | หน้า `/telemetry` | `telemetry-pending` = จำนวนรายการปกติ `QUEUED` + `PROCESSING` · `upstream-row` 1 แถวต่อ upstream ที่ตั้งใน `UPSTREAMS` (`127.0.0.1:8001` · `127.0.0.1:8002`) มี `data-upstream` · `data-state` (`up`/`down`) · `data-count` (จำนวนคำตอบตั้งแต่ reset) คิดจาก header `X-Upstream` (ใช้เฉพาะค่า `host:port`): ทุกตัวยกเว้นตัวสุดท้าย = ต่อไม่ได้ (ล้ม) · ตัวสุดท้ายได้ HTTP 200 → สำเร็จ + นับคำตอบ · HTTP อื่น → นับคำตอบ + ล้ม · `502`/`504` → ล้ม ไม่นับ · `down` เมื่อผลล่าสุดล้ม หรือ upstream นี้ไม่ตอบ HTTP ใน 30 วินาทีล่าสุดขณะที่ตัวอื่นตอบ · หน้าอ่านข้อมูลใหม่ทุก 1 วินาที · ไม่แสดงข้อความลูกค้า | Must |
| **FR-15** | `build-stamp` | ทุกหน้าแสดง `build-stamp` ท้ายหน้า: `STUDENT_TAG` (`hw-7b-rt7t0a`) · `AI_MODE` · รหัส commit แบบสั้น · เวลา UTC ของเซิร์ฟเวอร์ · instance id ของ Vast.ai เมื่อ `AI_MODE=gpu` | Must |
| **FR-16** | โหมดจำลองและ API ทดสอบ | `docker compose` มี service `web` · `db` · `nginx` · `mock-ai-0` · `mock-ai-1` · mock ใช้ API contract เดียวกับ vLLM (`AI_MODEL=triage`) และตอบจากส่วนนำ `[[CATEGORY:conf_pct:reply_len]] ` (ไม่มีส่วนนำ = `ORDER:90:120` · หมวดนอก 11 หมวดได้ intent `unknown`) · รอ `MOCK_DELAY_MS` ก่อน chunk แรก · logprob ของ token หมวด = ln((`conf_pct` + 0.5) ÷ 100) · token อื่น −0.0001 ถึง −0.01 · `poison` → HTTP 500 ทุกครั้ง · `fail2` → HTTP 500 เมื่อ `X-Attempt` ≤ 2 · เว็บตัดส่วนนำด้วย `^\[\[[^\]]*\]\] ?` ก่อนคิด L และเพดาน 500 · `GET /api/health` → `{"status":"ok"}` · `POST /api/test/reset` · `POST /api/test/dispatcher` (เมื่อ `ENABLE_TEST_API=1` และ `X-Test-Key: hw-test-key`) | Must |
| **FR-17** | `BUG_MODE=1` | เมื่อตั้ง `BUG_MODE=1` กติกาผิดที่ค่าขอบ 3 ข้อในกลุ่ม R1–R4 และ G3–G6 (ระบุไว้ใน [BUGS-SECRET.md](BUGS-SECRET.md) เท่านั้น) · `BUG_MODE=0` ทำงานถูกทุกกติกา · หน้าเว็บ ล็อก และข้อความตอบกลับไม่บอกใบ้ | Must |
| **FR-18** | ไปป์ไลน์บนเครื่องที่เช่า | `hw/app/ai/`: `common/prompt.py` (`SYSTEM_PROMPT` · `build_messages`) · `train/` เทรน LoRA (สคริปต์ `train_qlora.py` · `--method lora` เป็นค่าเริ่มต้น · มี `--method qlora` สำรอง) จากชุดเทรน 8,000 แถว/validation 800 แถวตาม `SEED` เขียนล็อกลง `~/hw/results/train/` ขณะรัน · `serve/` เปิด vLLM 1 replica ต่อ GPU (`8001` · `8002`) เสิร์ฟ base + LoRA ชื่อ `triage` และ NGINX แบบ `c1` · `c2` · `c3` · `eval/` วัด Baseline และโมเดลที่เทรนบนชุดวัดผลลับ 200 ข้อความผ่าน NGINX · `loadgen/` ยิงโหลดและ Failover · `app/dashboard/` Live Training Dashboard | Should |
| **FR-19** | ตัวช่วยบนหน้าเว็บ | ตัวกรองสถานะบน `/results` (`data-testid="result-filter"` · ค่าเริ่มต้น "ทั้งหมด" · กรอง `ALERT` · `WARN` · `OK` · `INVALID` · `ERROR` · รอ/กำลังประมวลผล ฝั่งเบราว์เซอร์) และปุ่มคัดลอกคำตอบร่างทั้งข้อความบน `/items/<id>` (`reply-copy` · ใช้ได้เมื่อได้สถานะสุดท้าย · กดแล้วแสดง `reply-copied`) | Could |

---

## 2. Business Rules (BR) — G1–G12 และ R1–R4 ครบ 16 ข้อ

> **หลักการนับและเทียบค่า**
> 1. จำนวนตัวอักษรนับเป็น **Unicode code point หลังตัดช่องว่างหัวท้าย** · สระและวรรณยุกต์ไทยนับ 1 ตัวต่อ 1 code point (`ที่` = 3)
> 2. **ส่วนนำของโหมดจำลอง** `[[CATEGORY:conf_pct:reply_len]]` และช่องว่าง 1 ตัวที่ตามมา **ไม่นับ** ทั้งใน L (R4) และในเพดาน 500 ตัวอักษร (G2)
> 3. ความมั่นใจและร้อยละเทียบด้วยจำนวนเต็ม: `conf_pct` เป็นจำนวนเต็ม 0–100 · `ok_rate` เทียบที่หน่วยทศนิยม 1 ตำแหน่งคูณ 10 (`599` < `600`)
> 4. `conf` = exp(ผลรวม `logprob` ของ token ที่ประกอบเป็นค่าของ `category`) · `conf_pct` = ⌊`conf` × 100⌋ · **ห้ามให้โมเดลพิมพ์ตัวเลขความมั่นใจเอง**
> 5. หมวดเรื่องเงิน = `CANCEL` · `REFUND` · `PAYMENT` · หมวดอื่น 8 หมวด = `ACCOUNT` · `ORDER` · `CONTACT` · `INVOICE` · `FEEDBACK` · `DELIVERY` · `SHIPPING` · `SUBSCRIPTION`

### 2.1 กติกากลาง G1–G12

| รหัส | เรื่อง | กติกา | ค่าขอบ 3 จุด (ต่ำกว่าเส้น · เท่ากับเส้น · สูงกว่าเส้น) |
|---|---|---|---|
| **BR-G1** | ขนาดชุด | ชุดละ 1–30 ข้อความ (นับบรรทัดของ `submit-text` หลังแปลง CRLF เป็น LF และตัดขึ้นบรรทัดตัวเดียวท้ายข้อความ) · 0 (กล่องว่างหรือมีแต่ช่องว่าง) หรือมากกว่า 30 ปฏิเสธทั้งชุด `400` | **ขอบบน:** 29 บรรทัด → รับ · **30 → รับ** · **31 → ปฏิเสธทั้งชุด**<br>**ขอบล่าง:** **0 (กล่องว่าง) → ปฏิเสธ** · 1 → รับ · 2 → รับ |
| **BR-G2** | ขนาดข้อความ | ทุกบรรทัดต้องยาว 1–500 ตัวอักษร (หลังตัดส่วนนำและช่องว่างหัวท้าย) · มีบรรทัดใดผิด ปฏิเสธทั้งชุด `400` · บรรทัดว่างหรือมีแต่ช่องว่าง (หรือมีแต่ส่วนนำ) = 0 ตัวอักษร → ปฏิเสธ · ยกเว้นขึ้นบรรทัด **ตัวเดียว** ท้ายข้อความซึ่งไม่นับเป็นบรรทัด · รับข้อความเท่านั้น ไม่รับไฟล์ (`text` ต้องเป็นสตริง JSON) | **ขอบบน:** 499 → รับ · **500 → รับ** · **501 → ปฏิเสธทั้งชุด** (ใช้ทั้งข้อความอังกฤษ `a`×500/501 และไทย `ที่`×166+`ok` = 500 / `ที่`×167 = 501)<br>**ขอบล่าง:** **บรรทัดว่าง (0) → ปฏิเสธทั้งชุด** · 1 → รับ (แล้วได้ `INVALID` ตาม R4) · 2 → รับ<br>**ส่วนนำไม่นับ:** `[[REFUND:90:120]] ` + 500 ตัว (518 ตัวทั้งบรรทัด) → รับ · `[[REFUND:90:120]] ` + 501 ตัว → ปฏิเสธ |
| **BR-G3** | ชุดด่วน | ติ๊ก "ด่วน" ได้ทั้งชุด · ชุดด่วนมีได้ไม่เกิน 5 ข้อความ · เกินปฏิเสธทั้งชุด `400` | 4 → รับ · **5 → รับ** · **6 → ปฏิเสธทั้งชุด** |
| **BR-G4** | ลำดับ 4 : 1 | หยิบด่วนก่อนปกติ · เมื่อมีปกติรอ หยิบด่วนติดกันได้ไม่เกิน 4 รายการ แล้วรายการถัดไปต้องเป็นปกติ · ในกลุ่มเดียวกันเรียงตามลำดับที่รับ (`items.id`) · วัดจาก `data-seq` | **ด่วนติดกัน 3** (มีปกติรอ) → ถัดไปเป็นด่วนได้ · **ด่วนติดกัน 4** (มีปกติรอ) → ถัดไปต้องเป็นปกติ · **ไม่มีปกติรอ** → ด่วนติดกันกี่รายการก็ได้ |
| **BR-G5** | ลองซ้ำ 3 ครั้ง | ล้มเหลว = HTTP ไม่ใช่ 200 · ต่อไม่ได้ · ไม่จบภายใน 60 วินาที · สตรีมขาดก่อน `[DONE]` · คำตอบแปลงไม่ได้ · ส่งรวมไม่เกิน 3 ครั้ง · ครบ 3 ครั้ง → `ERROR` · `data-attempts` ไม่เกิน 3 · ผู้ส่งงานส่งข้อความนั้นใหม่เป็นรายการใหม่ได้ | ล้มเหลว 1 แล้วสำเร็จ (`attempts` 2) → ผลปกติ · **ล้มเหลว 2 แล้วครั้งที่ 3 สำเร็จ (`fail2`) → ผลปกติ `attempts` 3** · **ล้มเหลว 3 ครั้ง (`poison`) → `ERROR` `attempts` 3** ไม่มีครั้งที่ 4<br>**เวลา:** จบที่ 59.9 วินาที → สำเร็จ · ยังไม่จบที่ 60.0 วินาที → ยกเลิก นับเป็นล้มเหลว |
| **BR-G6** | เพดาน 429 | P = จำนวนรายการ **ปกติ** ที่ `QUEUED` + `PROCESSING` ทั้งระบบ (ทุกหน่วยงาน) · ชุดปกติขนาด n รับเมื่อ P + n ≤ 200 · เกิน → `429` + `Retry-After` = max(60, ⌈(P + n − 200) ÷ 8⌉ × 60) วินาที · ชุดด่วนไม่ถูกนับและไม่ถูกปฏิเสธด้วยกติกานี้ | **P + n = 199 → รับ** · **200 → รับ** · **201 → `429` และ `Retry-After: 60`**<br>**สูตร `Retry-After`:** 208 → 60 · 209 → 120 · 217 → 180<br>**ชุดด่วน:** P = 200 ส่งด่วน 5 → รับ และ P ยังเป็น 200 |
| **BR-G7** | ลำดับสถานะ | รายการที่เข้าหลายเงื่อนไขใช้สถานะที่สำคัญที่สุด `INVALID` > `ALERT` > `WARN` > `OK` | *(ไม่มีเส้นตัวเลข)* `[[PAYMENT:90:10]] card declined` (R1 + R3) → `ALERT` · `[[REFUND:90:120]] hi` (R1 + R4) → `INVALID` · `[[BILLING:90:120]] refund please` → `INVALID` · `[[ORDER:59:10]] where is it` (R2 + R3) → `WARN` |
| **BR-G8** | การแก้ผล | หัวหน้ากะ (`reviewer1`) เท่านั้น · เหตุผล ≥ 10 ตัวอักษร (code point หลังตัดช่องว่าง) · เก็บสถานะเดิม ผู้แก้ เวลา · `original_status` ไม่เปลี่ยน · แก้ได้เฉพาะรายการที่ได้ `OK` `WARN` `ALERT` `INVALID` (`ERROR` และรายการที่ยังไม่เสร็จ → `409`) | **9 → ปฏิเสธ** (`wrong cat` · `ผิดหมวดนะ`) · **10 → รับ** (`wrong cat.` · `ตอบผิดหมวด`) · **11 → รับ** (`wrong label` · `ผิดหมวดแล้ว`) |
| **BR-G9** | อัตราปกติรายวัน | `ok_rate` = OK ÷ (OK + WARN + ALERT) × 100 ปัดครึ่งขึ้นเหลือทศนิยม 1 ตำแหน่ง · คิดด้วยจำนวนเต็ม `tenths` = ⌊(2·1000·OK + d) ÷ (2·d)⌋ เมื่อ d = OK + WARN + ALERT · ใช้สถานะหลังการแก้ผล · ไม่นับ `INVALID` · `ERROR` · d = 0 → `NA` · วันของรายการ = วันที่ส่งตามเวลา Asia/Bangkok | **ตัวหาร:** d = 0 → `NA` · d = 1 (OK 1) → `100.0` · d = 2 (OK 1 WARN 1) → `50.0`<br>**การปัด:** 59.94 → `59.9` · 59.95 → `60.0` · 59.96 → `60.0`<br>**วันที่:** ส่ง 23:59:59 น. (ไทย) → วันนั้น · 00:00:00 น. → วันถัดไป |
| **BR-G10** | สีแดง | `ok_rate` **ต่ำกว่า 60.0** → `data-alert="red"` · ตั้งแต่ 60.0 หรือ `NA` → `none` | **59.9 → แดง** (OK 82 · WARN 55) · **60.0 → ไม่แดง** (OK 81 · WARN 54) · **60.1 → ไม่แดง** (OK 83 · WARN 55) |
| **BR-G11** | CSV | คอลัมน์ตามลำดับ `date,unit,total,ok,warn,alert,invalid,error,ok_rate` · 1 แถวต่อหน่วยงาน · `ok_rate` เป็น `NA` หรือทศนิยม 1 ตำแหน่ง · ตัวเลขตรงกับ `report-row` | *(ไม่มีเส้นตัวเลข)* หัวตาราง 9 คอลัมน์ตรงลำดับ · แถว `U1` และ `U2` |
| **BR-G12** | สิทธิ์ | `staff1` (`U1`) · `staff2` (`U2`): ส่งและดูผลของทีมตัวเอง · `reviewer1`: ดูทุกทีม แก้ผล ดูรายงาน · `admin1`: `/telemetry` อย่างเดียว ไม่เห็นข้อความลูกค้า | *(ไม่มีเส้นตัวเลข)* เมทริกซ์ 4 บัญชี × 6 หน้า (`/submit` · `/results` · `/items/<id>` · `/report` · `/telemetry` · API แก้ผล) |

### 2.2 กติกาเฉพาะข้อ SupportTriage R1–R4

> ทุกค่าขอบใช้ข้อความของตารางค่าขอบในไฟล์โจทย์ §5 · `answer` ของโหมดจำลอง: `category` และ `conf_pct` และ `reply_len` มาจากส่วนนำ · `intent` = เจตนาแรกของหมวด

| รหัส | เรื่อง | เงื่อนไข → สถานะ | ค่าขอบ 3 จุด (ต่ำกว่าเส้น · เท่ากับเส้น · สูงกว่าเส้น) |
|---|---|---|---|
| **BR-R1** | เรื่องเงิน | หมวด `CANCEL` · `REFUND` · `PAYMENT` และ `conf_pct` ≥ 75 → `ALERT` · หมวดเรื่องเงินและ `conf_pct` < 75 → `WARN` | **`REFUND`:** `[[REFUND:74:120]] refund please` → `WARN` · `[[REFUND:75:120]] refund please` → `ALERT` · `[[REFUND:76:120]] refund please` → `ALERT`<br>**`CANCEL`:** 74 → `WARN` · 75 → `ALERT` · 76 → `ALERT`<br>**`PAYMENT`:** 74 → `WARN` · 75 → `ALERT` · 76 → `ALERT` |
| **BR-R2** | ไม่มั่นใจ | หมวดอื่น 8 หมวด และ `conf_pct` < 60 → `WARN` · หมวดอื่นและ `conf_pct` ≥ 60 → `OK` | `[[ORDER:59:120]] where is it` → `WARN` · `[[ORDER:60:120]] where is it` → `OK` · `[[ORDER:61:120]] where is it` → `OK` |
| **BR-R3** | คำตอบร่างสั้น | `reply_len` < 20 → อย่างน้อย `WARN` (ถ้ากติกาอื่นให้หนักกว่าใช้ตาม G7) | `[[ORDER:90:19]] where is it` → `WARN` · `[[ORDER:90:20]] where is it` → `OK` · `[[ORDER:90:21]] where is it` → `OK` |
| **BR-R4** | ข้อความใช้ไม่ได้ | L < 5 **หรือ** `category` ไม่อยู่ใน 11 หมวด → `INVALID` (ชนะทุกสถานะ) | **L:** `help` (L 4) → `INVALID` · `helps` (L 5) → `OK` · `help!!` (L 6) → `OK`<br>**หมวดนอกรายการ:** `[[BILLING:90:120]] refund please` → `INVALID` · `[[REFUND:90:120]] refund please` → `ALERT` |

---

## 3. Non-Functional Requirements (NFR) — 10 ข้อ

| รหัส | หมวด | ข้อกำหนดและเกณฑ์ตัวเลข | อ้างอิง |
|---|---|---|---|
| **NFR-01** | SLO · เวลาถึงคำแรก | p95 ของ `ttft_ms` = `t_first` − `t_start` ≤ **2,000 ms** ในขั้นโหลดที่นับว่าผ่าน (`t_first` = chunk แรกที่มีข้อความคำตอบ ไม่นับ chunk เปิดที่ `content` ว่าง) | โจทย์ §8 · README การวัด Serving |
| **NFR-02** | SLO · ความเร็วการไหล | p5 ของ `speed_tps` = (`completion_tokens` − 1) ÷ max(`t_end` − `t_first`, 0.001) ≥ **15.0 token ต่อวินาที** | โจทย์ §8 |
| **NFR-03** | SLO · คำขอที่พัง | error rate < **1%** ต่อขั้น · error = HTTP ไม่ใช่ 200 · timeout 60 วินาที (นับถึง chunk สุดท้าย) · สตรีมขาดก่อน `[DONE]` · `completion_tokens` < 2 · ขั้นผ่านเมื่อผ่าน NFR-01 · NFR-02 · NFR-03 พร้อมกัน · ผู้ใช้พร้อมกัน 1, 2, 4, 8, 16, 32, 64, 128, 256, 512 · หยุดเมื่อไม่ผ่าน 2 ขั้นติดกัน | โจทย์ §8 · README |
| **NFR-04** | คุณภาพโมเดล | บนชุดวัดผลลับ 200 ข้อความผ่าน NGINX: `macro_f1_category` ของโมเดลที่เทรน ≥ **0.850** · โมเดลที่เทรน − Baseline ≥ **0.050** (ทศนิยม 3 ตำแหน่ง) · Baseline = `Qwen/Qwen3-4B-Instruct-2507` ไม่ใส่ adapter ใช้ prompt · `temperature = 0` · `max_tokens = 256` ชุดเดียวกัน · ช่วง `train` ≤ **60 นาที** · seed = `2785623519` | โจทย์ §3 · §6 · §7 |
| **NFR-05** | ความพร้อมใช้งาน · Failover | โหมด GPU แบบที่ 3: หยุด GPU 1 (พอร์ต `8002`) ที่วินาทีที่ 30 ของการทดสอบ 90 วินาที → error ของช่วง [40, 90) = **0** · NGINX `max_fails=1 fail_timeout=30s` · โหมดจำลอง: `docker compose stop mock-ai-1` รอ 10 วินาที ส่ง 20 ข้อความ → ไม่มี `ERROR` ครบ **20** | README Failover · V16 |
| **NFR-06** | ประสิทธิภาพของเว็บโหมดจำลอง | หลัง `docker compose up -d --build` · `GET /api/health` ตอบ `200 {"status":"ok"}` ภายใน **600 วินาที** · ชุด 30 ข้อความ (`MOCK_DELAY_MS=200` · `reply_len` 120) ได้สถานะสุดท้ายครบภายใน **60 วินาที** · `/results` แสดง ≥ **300** แถวในหน้าเดียว · `reply-draft` ยาวขึ้นอย่างน้อย **3** ครั้งก่อนสถานะสุดท้าย | README ข้อกำหนดเว็บ §1 · §4 · โจทย์ §9 TC-SSE-1 |
| **NFR-07** | ความเป็นส่วนตัวของข้อความลูกค้า | ข้อความลูกค้าอยู่ได้เฉพาะเครื่องเรา (PostgreSQL ของเว็บ) และเครื่องที่เช่า (NGINX + vLLM) · ห้ามเรียกบริการภายนอก · upstream ทุกตัวเป็น `127.0.0.1` · ชุดวัดผลลับไม่ออกนอกเครื่องที่เช่าและไม่ commit · `admin1` ไม่เห็นข้อความลูกค้า หมวด หรือคำตอบร่างในหน้าใดเลย · CSV ไม่มีข้อความลูกค้า | บทสัมภาษณ์ L130 · L164 · README ข้อห้าม |
| **NFR-08** | ความลับของ key และความปลอดภัย | ทุกคำขอไป NGINX ต้องมี `Authorization: Bearer <AI_API_KEY>` ไม่มีหรือผิด → `401` · key จริงอยู่ใน `.env` (ไม่ commit) · โหมดจำลอง: template ของ NGINX มีแค่ `${AI_API_KEY}` ที่ image `nginx` แทนค่าจาก env ตอนเริ่ม container · โหมด GPU: `/etc/nginx/hw_api_key.conf` (`set $hw_api_key ...` · สร้างด้วย `cluster.sh key` · ไม่ commit) ที่ `nginx*.conf` `include` เข้ามา · ไม่อยู่ในไฟล์ NGINX ที่ commit ไม่อยู่ใน HTML/JS ที่ส่งให้เบราว์เซอร์ ไม่อยู่ใน `build-stamp` · พอร์ต `8080` เป็นพอร์ตเดียวที่เปิดออกอินเทอร์เน็ตบนเครื่องที่เช่า · รหัสผ่านเก็บเป็น scrypt hash · cookie `hw_session` เป็น HttpOnly · ไม่มี token · `.env` · storage state ใน repository ทุก branch | บทสัมภาษณ์ L164 · README การหักคะแนน |
| **NFR-09** | เวลาและเขตเวลา | `submit_date` และ `report-date` ใช้ปฏิทิน **Asia/Bangkok** · เวลาในล็อกและไฟล์ผลเป็น UTC ISO 8601 ละเอียดถึงมิลลิวินาทีลงท้าย `Z` (เช่น `2026-12-20T08:15:30.123Z`) · `build-stamp` แสดงเวลา UTC ของเซิร์ฟเวอร์ | บทสัมภาษณ์ L118 · README G9 |
| **NFR-10** | การตรวจย้อนหลังและหลักฐาน | NGINX ใช้ `log_format hw` ที่ช่องสุดท้ายเป็น `hw-7b-rt7t0a` ทั้งโหมด GPU และโหมดจำลอง · `request_id` ในไฟล์ผลทุกไฟล์พบใน `nginx_access.log` 1 : 1 · เว็บเก็บ `X-Request-Id` · `X-Upstream` ตามที่ได้รับ ไม่สร้างเอง · ไฟล์ผลเขียนลง `~/hw/results/` ขณะรัน · หลักฐานไม่เกินเพดานขนาด (GIF ≤ 3 MB · MP4 ≤ 10 MB) | README ระบบหลักฐาน · K7 · K8 |

---

## 4. ตาราง User Story → Requirement (Traceability)

> ทุกเรื่องระดับ **Must** (US-01 ถึง US-20) มี FR และ BR หรือ NFR อย่างน้อย 1 ข้อ · เรื่อง Should/Could ก็โยงไว้เช่นกัน

| User Story | ความสำคัญ | FR | BR | NFR |
|---|---|---|---|---|
| **US-01** เข้าสู่ระบบ เห็นเฉพาะทีมตัวเอง | Must | FR-01 · FR-02 · FR-10 | BR-G12 | NFR-07 · NFR-08 |
| **US-02** วางข้อความเป็นชุด 1–30 | Must | FR-03 · FR-04 · FR-10 | BR-G1 | NFR-06 |
| **US-03** เพดาน 500 ตัวอักษร ห้ามบรรทัดว่าง | Must | FR-03 | BR-G2 | — |
| **US-04** ชุดด่วนไม่เกิน 5 | Must | FR-03 · FR-10 | BR-G3 | — |
| **US-05** ด่วน 4 : ปกติ 1 | Must | FR-04 · FR-16 | BR-G4 | NFR-06 |
| **US-06** หมวด เจตนา ร่างคำตอบ | Must | FR-05 · FR-06 · FR-10 | BR-R4 | NFR-04 |
| **US-07** คำตอบร่างขึ้นทีละคำ | Must | FR-05 · FR-09 | — | NFR-01 · NFR-06 |
| **US-08** เรื่องเงิน ≥ 75 → `ALERT` | Must | FR-06 · FR-08 | BR-R1 · BR-G7 | NFR-04 |
| **US-09** หมวดอื่น < 60 → `WARN` | Must | FR-06 · FR-08 | BR-R2 · BR-G7 | NFR-04 |
| **US-10** ร่างสั้น < 20 → อย่างน้อย `WARN` | Must | FR-06 · FR-08 | BR-R3 · BR-G7 | — |
| **US-11** ข้อความใช้ไม่ได้ → `INVALID` | Must | FR-06 · FR-08 | BR-R4 · BR-G7 | — |
| **US-12** หัวหน้ากะเห็นทุกทีม พร้อมป้ายเดิม | Must | FR-02 · FR-10 | BR-G12 | NFR-06 |
| **US-13** แก้ป้าย เหตุผล ≥ 10 เก็บป้ายเดิม | Must | FR-02 · FR-11 | BR-G8 · BR-G12 | NFR-10 |
| **US-14** รายงานรายวัน สีแดง < 60.0 | Must | FR-02 · FR-12 | BR-G9 · BR-G10 · BR-G12 | NFR-09 |
| **US-15** CSV | Must | FR-13 | BR-G11 | NFR-07 |
| **US-16** ลองซ้ำไม่เกิน 3 ครั้ง | Must | FR-05 · FR-07 · FR-16 | BR-G5 | NFR-10 |
| **US-17** เพดาน 200 + `Retry-After` · ด่วนรับเสมอ | Must | FR-03 · FR-14 | BR-G6 | — |
| **US-18** หน้าสถานะระบบสำหรับไอที | Must | FR-02 · FR-14 · FR-15 | BR-G12 | NFR-07 |
| **US-19** ข้อความไม่ออกนอกระบบ · key ไม่หลุด | Must | FR-05 · FR-15 | BR-G12 | NFR-07 · NFR-08 |
| **US-20** GPU ใบหนึ่งดับ อีกใบรับต่อ · ลบเครื่อง | Must | FR-14 · FR-16 · FR-18 | BR-G5 | NFR-05 · NFR-10 |
| **US-21** `macro_f1_category` ≥ 0.850 · +0.050 | Should | FR-18 | — | NFR-04 · NFR-10 |
| **US-22** SLO ช่วงคนใช้หนาแน่น | Should | FR-18 | — | NFR-01 · NFR-02 · NFR-03 |
| **US-23** กรองให้เห็น `ALERT` ก่อน | Could | FR-10 · FR-19 | BR-R1 | — |
| **US-24** คัดลอกคำตอบร่าง | Could | FR-09 · FR-19 | — | — |

### 4.1 ตรวจกลับ: ทุก FR และ BR มีที่มา

| Requirement | User Story ที่โยง |
|---|---|
| FR-01 | US-01 |
| FR-02 | US-01 · US-12 · US-13 · US-14 · US-18 |
| FR-03 | US-02 · US-03 · US-04 · US-17 |
| FR-04 | US-02 · US-05 |
| FR-05 | US-06 · US-07 · US-16 · US-19 |
| FR-06 | US-06 · US-08 · US-09 · US-10 · US-11 |
| FR-07 | US-16 |
| FR-08 | US-08 · US-09 · US-10 · US-11 |
| FR-09 | US-07 · US-24 |
| FR-10 | US-01 · US-02 · US-04 · US-06 · US-12 · US-23 |
| FR-11 | US-13 |
| FR-12 | US-14 |
| FR-13 | US-15 |
| FR-14 | US-17 · US-18 · US-20 |
| FR-15 | US-18 · US-19 |
| FR-16 | US-05 · US-16 · US-20 |
| FR-17 | ไม่มี US โดยตรง · โจทย์กลางบังคับ (A4 · V17 · D5) · ไม่โยงกับ US ของกติกาใดเพื่อไม่บอกใบ้ว่ากติกาใดมีบั๊ก (เหมือนที่ D5 ต้องหาแบบไม่รู้ล่วงหน้า) |
| FR-18 | US-20 · US-21 · US-22 |
| FR-19 | US-23 · US-24 |
| BR-G1 · G2 · G3 | US-02 · US-03 · US-04 |
| BR-G4 · G5 · G6 | US-05 · US-16 · US-20 · US-17 |
| BR-G7 | US-08 · US-09 · US-10 · US-11 |
| BR-G8 | US-13 |
| BR-G9 · G10 · G11 | US-14 · US-15 |
| BR-G12 | US-01 · US-12 · US-13 · US-14 · US-18 · US-19 |
| BR-R1 · R2 · R3 · R4 | US-08 · US-09 · US-10 · US-11 · US-06 · US-23 |
