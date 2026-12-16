# Test Data · ข้อ 5 SupportTriage (แทร็ก B)

> **จุดประสงค์:** ข้อมูลทดสอบที่กำหนดผลได้แน่นอนของทุกค่าขอบใน **R1–R4** · ลำดับสถานะ **G7** · การสตรีม (**TD-SSE-1**) · กติกากลาง **G1–G12** และการทดสอบ Load Balance / Failover ในโหมดจำลอง (`AI_MODE=mock`) · ใช้เป็นข้อมูลของ Test Plan ระยะ D2 และ Playwright ระยะ D4
> **ป้ายเครื่อง:** `hw-7b-rt7t0a` · กติกาและค่าขอบอ้างจาก [REQUIREMENTS.md](REQUIREMENTS.md) · กลไกอ้างจาก [DESIGN.md](DESIGN.md)
> **รหัสในเอกสารนี้:** แถวข้อมูลใช้รหัส `TD-…` (Test Data) · ข้อมูลระดับหน่วยใช้ `UT-…` · รหัส `TC-…` สงวนไว้ให้ Test Case ที่รันได้ใน [`hw/test/TEST-PLAN.md`](../test/TEST-PLAN.md) และ `hw/test/e2e/tests/*.spec.ts` เท่านั้น · คอลัมน์ "TC ที่รันได้" บอกว่าแถวนั้นถูกใช้ใน Test Case ใด (— = ยังไม่มีในชุดรัน) · ข้อมูลกับ TC ที่จับคู่กันอาจใช้ข้อความต่างกันแต่ทดสอบจุดเดียวกัน · ผลที่คาดเมื่อเปิด `BUG_MODE=1` อยู่ใน `BUGS-SECRET.md` เท่านั้น

---

## 1. ข้อตกลงของข้อมูลทดสอบ

| เรื่อง | ค่า |
|---|---|
| วิธีส่ง | ล็อกอิน `staff1` (`U1`) รหัส `Hw-test-pass` · วางข้อความใน `submit-text` บรรทัดละ 1 ข้อความ · ไม่ติ๊ก `submit-urgent` · กด `submit-send` (หรือ `POST /api/batches` body `{"text": "<บรรทัดคั่นด้วย \n>", "urgent": false}`) · เว้นแต่แถวจะระบุอื่น |
| ก่อนแต่ละกรณี | `POST /api/test/reset` พร้อม header `X-Test-Key: hw-test-key` |
| รูปแบบจำลอง | `[[<CATEGORY>:<conf_pct>:<reply_len>]]` + ช่องว่าง 1 ตัว + ข้อความ · ไม่มีส่วนนำ = `ORDER` · `90` · `120` |
| `intent` ของ mock | เจตนาแรกของหมวด (`REFUND` → `check_refund_policy` · `CANCEL` → `check_cancellation_fee` · `PAYMENT` → `check_payment_methods` · `ORDER` → `cancel_order` · `DELIVERY` → `delivery_options` · `ACCOUNT` → `create_account`) · หมวดนอก 11 หมวด → `unknown` |
| คำตอบร่างของ mock | ตัวอักษร `x` จำนวน `reply_len` ตัว · สตรีม chunk ละ 10 ตัว ห่างกัน 100 ms หลังรอ `MOCK_DELAY_MS` = 200 ms (mock รอ 200 ms ก่อนตอบ 500 ของ `poison`/`fail2` ด้วย) |
| logprob ของ mock | token ค่าหมวด = ln((`conf_pct` + 0.5) ÷ 100) (`conf_pct` 100 → 0) · token อื่น −0.0001 ถึง −0.01 (ไม่ทับค่าหมวด) · เว็บคิด `conf_pct` = `floor(exp(Σ) × 100)` ไม่บวก epsilon → ได้ `conf_pct` ตามส่วนนำพอดี |
| L | จำนวน Unicode code point ของข้อความหลังตัดส่วนนำ (regex ของเว็บ `^\[\[[^\]]*\]\] ?` รวมช่องว่าง 1 ตัวที่ตามมา) และตัดช่องว่างหัวท้าย · ส่วนนำ `[[REFUND:90:120]] ` ยาว 18 ตัวอักษรและไม่ถูกนับ |
| การแบ่งบรรทัด | CRLF และ CR เดี่ยว → LF · ขึ้นบรรทัด **ตัวเดียว** ท้ายข้อความถูกตัด (ไม่ใช่บรรทัดใหม่) · บรรทัดว่างอื่นทุกบรรทัด → ปฏิเสธทั้งชุด |
| การนับตัวอักษร | code point หลังตัดช่องว่างหัวท้าย · `ที่` = 3 code point (ท + ี + ่) |
| ข้อความในตาราง | อยู่ในเครื่องหมาย `` ` `` ตรงตัวทุกตัวอักษร (ไม่รวมเครื่องหมาย) · `a×500` หมายถึงตัว `a` 500 ตัวติดกัน |

---

## 2. ค่าขอบ R1–R4 · G7 · การสตรีม (Test Case ขั้นต่ำของโจทย์ §9 ครบ 18 ข้อ + กรณีเสริม)

แถวที่ **ตัวหนา** คือ Test Case ขั้นต่ำตามไฟล์โจทย์ §9 · ส่งแต่ละบรรทัดเป็นชุดละ 1 บรรทัด หรือรวมเป็นชุดเดียวได้ (สถานะของแต่ละรายการไม่ขึ้นกับรายการอื่น)

| รหัสข้อมูล | กติกา · จุดที่ทดสอบ | บรรทัดที่ส่ง | L | `answer` ที่เว็บได้ (`category` · `intent` · `conf_pct` · `reply_len`) | สถานะที่คาดหวัง | TC ที่รันได้ |
|---|---|---|---|---|---|---|
| **TD-R1-1** | R1 · `REFUND` ต่ำกว่าเส้น 75 | `[[REFUND:74:120]] refund please` | 13 | `REFUND` · `check_refund_policy` · 74 · 120 | `WARN` | TC-R1-1 |
| **TD-R1-2** | R1 · `REFUND` เท่ากับเส้น | `[[REFUND:75:120]] refund please` | 13 | `REFUND` · `check_refund_policy` · 75 · 120 | `ALERT` | TC-R1-2 |
| **TD-R1-3** | R1 · `REFUND` สูงกว่าเส้น | `[[REFUND:76:120]] refund please` | 13 | `REFUND` · `check_refund_policy` · 76 · 120 | `ALERT` | TC-R1-3 |
| **TD-R1-4** | R1 · `CANCEL` เท่ากับเส้น | `[[CANCEL:75:120]] what is the cancellation fee` | 28 | `CANCEL` · `check_cancellation_fee` · 75 · 120 | `ALERT` | TC-R1-4 |
| **TD-R1-5** | R1 · `PAYMENT` เท่ากับเส้น | `[[PAYMENT:75:120]] card declined` | 13 | `PAYMENT` · `check_payment_methods` · 75 · 120 | `ALERT` | TC-R1-5 (ข้อความ `my payment failed`) |
| TD-R1-6 | R1 · `CANCEL` ต่ำกว่าเส้น | `[[CANCEL:74:120]] what is the cancellation fee` | 28 | `CANCEL` · `check_cancellation_fee` · 74 · 120 | `WARN` | — |
| TD-R1-7 | R1 · `CANCEL` สูงกว่าเส้น | `[[CANCEL:76:120]] what is the cancellation fee` | 28 | `CANCEL` · `check_cancellation_fee` · 76 · 120 | `ALERT` | — |
| TD-R1-8 | R1 · `PAYMENT` ต่ำกว่าเส้น | `[[PAYMENT:74:120]] card declined` | 13 | `PAYMENT` · `check_payment_methods` · 74 · 120 | `WARN` | — |
| TD-R1-9 | R1 · `PAYMENT` สูงกว่าเส้น | `[[PAYMENT:76:120]] card declined` | 13 | `PAYMENT` · `check_payment_methods` · 76 · 120 | `ALERT` | — |
| **TD-R2-1** | R2 · `ORDER` ต่ำกว่าเส้น 60 | `[[ORDER:59:120]] where is it` | 11 | `ORDER` · `cancel_order` · 59 · 120 | `WARN` | TC-R2-1 |
| **TD-R2-2** | R2 · `ORDER` เท่ากับเส้น | `[[ORDER:60:120]] where is it` | 11 | `ORDER` · `cancel_order` · 60 · 120 | `OK` | TC-R2-2 |
| **TD-R2-3** | R2 · `ORDER` สูงกว่าเส้น | `[[ORDER:61:120]] where is it` | 11 | `ORDER` · `cancel_order` · 61 · 120 | `OK` | TC-R2-3 |
| TD-R2-4 | R2 · หมวดอื่น (`DELIVERY`) ต่ำกว่าเส้น | `[[DELIVERY:59:120]] when will it arrive` | 19 | `DELIVERY` · `delivery_options` · 59 · 120 | `WARN` | — |
| TD-R2-5 | R2 · `DELIVERY` เท่ากับเส้น | `[[DELIVERY:60:120]] when will it arrive` | 19 | `DELIVERY` · `delivery_options` · 60 · 120 | `OK` | — |
| TD-R2-6 | R1 ใช้เฉพาะหมวดเงิน · หมวดอื่นที่ 74 | `[[ACCOUNT:74:120]] reset my password` | 17 | `ACCOUNT` · `create_account` · 74 · 120 | `OK` | — |
| **TD-R3-1** | R3 · `reply_len` ต่ำกว่าเส้น 20 | `[[ORDER:90:19]] where is it` | 11 | `ORDER` · `cancel_order` · 90 · 19 | `WARN` | TC-R3-1 |
| **TD-R3-2** | R3 · เท่ากับเส้น | `[[ORDER:90:20]] where is it` | 11 | `ORDER` · `cancel_order` · 90 · 20 | `OK` | TC-R3-2 |
| **TD-R3-3** | R3 · สูงกว่าเส้น | `[[ORDER:90:21]] where is it` | 11 | `ORDER` · `cancel_order` · 90 · 21 | `OK` | TC-R3-3 |
| TD-R3-4 | R3 · ร่างว่าง | `[[ORDER:90:0]] where is it` | 11 | `ORDER` · `cancel_order` · 90 · 0 | `WARN` | — |
| **TD-R4-1** | R4 · L ต่ำกว่าเส้น 5 | `help` | 4 | `ORDER` · `cancel_order` · 90 · 120 | `INVALID` | TC-R4-1 |
| **TD-R4-2** | R4 · L เท่ากับเส้น | `helps` | 5 | `ORDER` · `cancel_order` · 90 · 120 | `OK` | TC-R4-2 |
| **TD-R4-3** | R4 · L สูงกว่าเส้น | `help!!` | 6 | `ORDER` · `cancel_order` · 90 · 120 | `OK` | TC-R4-3 |
| **TD-R4-4** | R4 · หมวดนอก 11 หมวด | `[[BILLING:90:120]] refund please` | 13 | `BILLING` · `unknown` · 90 · 120 | `INVALID` | TC-R4-4 |
| TD-R4-5 | R4 · ส่วนนำไม่นับใน L | `[[REFUND:90:120]] help` | 4 | `REFUND` · `check_refund_policy` · 90 · 120 | `INVALID` | — |
| TD-R4-6 | R4 · ส่วนนำไม่นับใน L | `[[REFUND:90:120]] helps` | 5 | `REFUND` · `check_refund_policy` · 90 · 120 | `ALERT` | — |
| TD-R4-7 | R4 · ช่องว่างหัวท้ายไม่นับ | `   helps   ` | 5 | `ORDER` · `cancel_order` · 90 · 120 | `OK` | — |
| **TD-PRI-1** | G7 · R1 (`ALERT`) + R3 (`WARN`) | `[[PAYMENT:90:10]] card declined` | 13 | `PAYMENT` · `check_payment_methods` · 90 · 10 | `ALERT` | TC-PRI-1 |
| **TD-PRI-2** | G7 · R1 (`ALERT`) + R4 (`INVALID`) | `[[REFUND:90:120]] hi` | 2 | `REFUND` · `check_refund_policy` · 90 · 120 | `INVALID` | TC-PRI-2 |
| TD-PRI-3 | G7 · R2 + R3 (ทั้งคู่ `WARN`) | `[[ORDER:59:10]] where is it` | 11 | `ORDER` · `cancel_order` · 59 · 10 | `WARN` | — |
| TD-PRI-4 | G7 · R4 ทั้ง 2 เงื่อนไข + R3 | `[[BILLING:50:5]] hi` | 2 | `BILLING` · `unknown` · 50 · 5 | `INVALID` | — |
| TD-PRI-5 | G7 · R1 ต่ำกว่า 75 + R3 | `[[CANCEL:74:10]] what is the cancellation fee` | 28 | `CANCEL` · `check_cancellation_fee` · 74 · 10 | `WARN` | — |
| TD-MOCK-1 | ค่าเริ่มต้นเมื่อไม่มีส่วนนำ | `where is my order` | 17 | `ORDER` · `cancel_order` · 90 · 120 | `OK` | ข้อความ `OK_LINE` ของ TC-G1-1 · TC-TEL-1 · TC-FO-1 และอื่น ๆ |
| TD-MOCK-2 | หน้าผลแสดงหมวด เจตนา ความมั่นใจ | `[[REFUND:91:212]] I want my money back` | 20 | `REFUND` · `check_refund_policy` · 91 · 212 | `ALERT` | — |
| TD-MOCK-3 | `conf_pct` 100 และหมวดตัวพิมพ์เล็ก | `[[refund:100:120]] refund please` | 13 | `REFUND` · `check_refund_policy` · 100 · 120 | `ALERT` | — |

### 2.1 TD-SSE-1 · การสตรีมคำตอบร่าง (ใช้ใน TC-SSE-1)

| ขั้น | การกระทำ | ผลที่คาดหวัง |
|---|---|---|
| 1 | `POST /api/test/reset` แล้ว `POST /api/test/dispatcher {"paused": true}` | — |
| 2 | `staff1` ส่ง 1 บรรทัด `[[ORDER:90:120]] where is it` | `201` · แถวมี `data-status="QUEUED"` · `data-seq` ว่าง |
| 3 | ที่ `/results` กด `result-open` ของแถวนั้น (หรือเปิด `/items/<data-id>`) | `item-status` `data-status="QUEUED"` · `reply-draft` ว่าง |
| 4 | `POST /api/test/dispatcher {"paused": false}` แล้วอ่านความยาวข้อความใน `reply-draft` ทุก 50 ms จน `item-status` เป็นสถานะสุดท้าย | ความยาวที่เห็นเพิ่มขึ้น **อย่างน้อย 3 ครั้ง** ก่อน `item-status` เป็น `OK` (mock ให้ 10 → 20 → … → 120 รวม 12 ครั้ง ห่างกันราว 100 ms) |
| 5 | อ่าน `data-ttft-ms` ของ `reply-draft` | จำนวนเต็ม > 0 (ราว 200 ขึ้นไป เพราะ `MOCK_DELAY_MS` = 200) |
| 6 | ตรวจข้อความสุดท้าย | `reply-draft` = `x` 120 ตัว · `item-status` `data-status="OK"` |
| 7 | โหลดหน้าเดิมใหม่ | เห็น `x` 120 ตัวทันที · `data-ttft-ms` ค่าเดิม (ไม่เปิด SSE เพราะได้สถานะสุดท้ายแล้ว) |

- ลำดับ event ที่ `GET /api/items/<id>/stream` ส่งในขั้น 3–6: `snapshot` `{"status":"QUEUED","reply":"","ttftMs":null}` → `attempt` `{"attempt":1}` → `draft` × 12 (`reply` ยาว 10, 20, …, 120) → `done` `{"status":"OK", "reply": x×120, "ttftMs": …}` · ถ้าเปิดค้างเกิน 15 วินาทีจะเห็น `ping` `{}`

**TD-SSE-2 (ใช้ใน TC-UI-1):** `staff2` เปิด `/items/<id>` ของรายการ `U1` → พากลับ `/login?denied=1` · `GET /api/items/<id>/stream` ด้วย session ของ `staff2` → `403` · ด้วย session ของ `admin1` → `403` (ยังไม่มีใน TC) · id ที่ไม่มีอยู่ → `404`

**TD-UI-1 (ใช้ใน TC-UI-1):** `staff1` ส่ง 3 บรรทัด `[[REFUND:90:120]] refund please` (`ALERT`) · `[[ORDER:59:120]] where is it` (`WARN`) · `where is my order` (`OK`) → `result-filter` = `ALERT` เห็น 1 แถว `data-status="ALERT"` · กลับเป็น "ทั้งหมด" เห็น 3 แถว · เปิด `/items/<id ของแถว ALERT>` กด `reply-copy` → เห็น `reply-copied` และ clipboard = `x` 120 ตัว (ร่างทั้งข้อความ)

### 2.2 ข้อมูลสำหรับ unit test ของตัวแปลงคำตอบ (`conf_pct` จาก logprobs)

| กรณี | ข้อความที่โมเดลตอบ / token | ผลที่คาดหวัง |
|---|---|---|
| UT-CONF-1 | token ค่าหมวด 1 token `logprob` = −0.294371 · −0.281038 · −0.267879 (ln 0.745 · ln 0.755 · ln 0.765) | `conf_pct` = 74 · 75 · 76 |
| UT-CONF-2 | `logprob` = −0.519194 · −0.502527 · −0.486133 (ln 0.595 · ln 0.605 · ln 0.615) | `conf_pct` = 59 · 60 · 61 |
| UT-CONF-3 | `{"category": "REFUND", …` token `{"` · `category` · `":` · ` "` · `REF` (−0.0213) · `UND` (−0.0009) · `",` (−0.5) | นับเฉพาะ `REF` + `UND` → exp(−0.0222) = 0.97804 → **97** (token `",` ไม่ทับค่าจึงไม่นับ) |
| UT-CONF-4 | token ` "REF` (−0.0213) คร่อมเครื่องหมายคำพูดกับค่า · `UND` (−0.0009) | ` "REF` ทับช่วงค่า จึงนับ → **97** |
| UT-PARSE-1 | `{"category": " refund ", "intent": " Get_Refund ", "reply": "  Sure, I can help.  "}` | `category` = `REFUND` · `intent` = `get_refund` · `reply_len` = 17 |
| UT-PARSE-2 | `{"category": "REFUND", "intent": "get_ref` (สตรีมจบที่ `[DONE]` แต่ JSON ไม่ครบ) | แปลงไม่ได้ → ครั้งนั้นล้มเหลว (G5) |
| UT-PARSE-3 | `{"category": "REFUND", "intent": "get_refund"}` (ไม่มี `reply`) | แปลงไม่ได้ → ล้มเหลว |
| UT-PARSE-4 | `{"category": "Billing", "intent": "x", "reply": "…"}` | สำเร็จ · `category` = `BILLING` → R4 `INVALID` (ไม่ใช่ความล้มเหลว) |
| UT-PARSE-5 | `"reply": "Hi \"Sam\"\nThanks"` | ร่างที่ถอดแล้ว `Hi "Sam"` + ขึ้นบรรทัด + `Thanks` · `reply_len` = 15 |
| UT-PARSE-6 | ข้อความครอบด้วย code fence: ` ```json ` + ขึ้นบรรทัด + `{"category": "REFUND", "intent": "get_refund", "reply": "ok"}` + ขึ้นบรรทัด + ` ``` ` | แปลงไม่ได้ → ล้มเหลว (ทั้งข้อความต้องเป็น JSON object เดียว · ไม่ตัด code fence) |
| UT-PARSE-7 | `Sure! {"category": "REFUND", "intent": "get_refund", "reply": "ok"}` (มีข้อความก่อน JSON) | แปลงไม่ได้ → ล้มเหลว |
| UT-PARSE-8 | `  {"category": "REFUND", "intent": "get_refund", "reply": "ok"}\n` (ช่องว่างและขึ้นบรรทัดหัวท้าย) | สำเร็จ (`JSON.parse(text.trim())`) |
| UT-CONF-5 | JSON ถูกต้องแต่สตรีมไม่มี `logprobs` (หรือไม่มี token ใดทับค่า `category`) | แปลงไม่ได้ → ล้มเหลว (ไม่เดา `conf_pct`) |
---

## 3. ข้อมูลทดสอบของกติกากลาง G1–G12

### 3.1 G1 · ขนาดชุด

| รหัสข้อมูล | ข้อมูลใน `submit-text` | ผลที่คาดหวัง | TC ที่รันได้ |
|---|---|---|---|
| TD-G1-1 | ว่าง (0 บรรทัด) | `400` · `submit-error` · 0 แถว | TC-G1-3 |
| TD-G1-2 | 1 บรรทัด `where is my order 01` | `201` · 1 แถว `data-item="1"` | — |
| TD-G1-3 | 29 บรรทัด `where is my order 01` … `where is my order 29` | `201` · 29 แถว | — |
| TD-G1-4 | 30 บรรทัด `where is my order 01` … `where is my order 30` | `201` · 30 แถว · `data-item` 1–30 · ทุกแถวได้ `OK` ภายใน 60 วินาที | TC-G1-1 |
| TD-G1-5 | 31 บรรทัด `where is my order 01` … `where is my order 31` | `400` · `submit-error` · 0 แถว | TC-G1-2 |
| TD-G1-6 | 30 บรรทัดของ TD-G1-4 + ขึ้นบรรทัด 1 ตัวท้ายกล่อง | `201` · 30 แถว (ขึ้นบรรทัดตัวสุดท้ายเป็นตัวจบบรรทัด ไม่ใช่บรรทัดที่ 31) | — |
| TD-G1-7 | 30 บรรทัดของ TD-G1-4 + ขึ้นบรรทัด **2** ตัวท้ายกล่อง | `400` (ตัดได้ตัวเดียว เหลือบรรทัดที่ 31 ที่ว่าง → นับเป็น 31 บรรทัด · G1) · 0 แถว | — |
| TD-G1-8 | `   ` (มีแต่ช่องว่าง) | `400` · G1 (ไม่มีข้อความ) · 0 แถว | — |
| TD-G1-9 | 3 บรรทัดคั่นด้วย CRLF (`where is it\r\nhelps\r\nhelp!!\r\n`) | `201` · 3 แถว (CRLF → LF · CRLF ตัวสุดท้ายถูกตัด) | — |

### 3.2 G2 · ขนาดข้อความ

| รหัสข้อมูล | บรรทัดที่ส่ง | ความยาวที่นับ | ผลที่คาดหวัง | TC ที่รันได้ |
|---|---|---|---|---|
| TD-G2-1 | `a×499` | 499 | `201` → `OK` | — |
| TD-G2-2 | `a×500` | 500 | `201` → `OK` | TC-G2-1 (ข้อความไทยผสม 500) |
| TD-G2-3 | `a×501` | 501 | `400` · 0 แถว | TC-G2-2 (ข้อความไทยผสม 501) |
| TD-G2-4 | `ที่×166` + `ok` (ภาษาไทย 498 code point + 2) | 500 (1,496 ไบต์ UTF-8) | `201` | TC-G2-1 |
| TD-G2-5 | `ที่×167` | 501 (1,503 ไบต์) | `400` · 0 แถว | — |
| TD-G2-6 | `[[REFUND:90:120]] ` + `a×500` (ทั้งบรรทัด 518 ตัว) | 500 (ส่วนนำไม่นับ) | `201` → `ALERT` | — |
| TD-G2-7 | `[[REFUND:90:120]] ` + `a×501` | 501 | `400` · 0 แถว | — |
| TD-G2-8 | `  ` + `a×500` + `  ` (ช่องว่างหัวท้าย 2 ตัว) | 500 | `201` | — |
| TD-G2-9 | 3 บรรทัด: `where is it` · (บรรทัดว่าง) · `helps` | บรรทัดที่ 2 = 0 | `400` · `submit-error` ระบุบรรทัด 2 · 0 แถว (บรรทัด 1 และ 3 ก็ไม่ถูกบันทึก) | TC-G2-3 |
| TD-G2-10 | 3 บรรทัด: `where is it` · `   ` (ช่องว่าง 3 ตัว) · `helps` | บรรทัดที่ 2 = 0 | `400` · 0 แถว | — |
| TD-G2-11 | 2 บรรทัด: `where is it` · `a×501` | บรรทัดที่ 2 = 501 | `400` · 0 แถว | — |
| TD-G2-12 | `a` | 1 | `201` → `INVALID` (ผ่าน G2 แต่ R4 L < 5) | — |
| TD-G2-13 | `[[ORDER:90:120]] ` (มีแต่ส่วนนำ) | 0 | `400` · 0 แถว | — |
| TD-G2-14 | `POST /api/batches` body `{"text": ["where is it"], "urgent": false}` (`text` ไม่ใช่สตริง) | — | `400` · 0 แถว | — |

### 3.3 G3 · ชุดด่วน (ติ๊ก `submit-urgent`)

| รหัสข้อมูล | ข้อมูล | ผลที่คาดหวัง | TC ที่รันได้ |
|---|---|---|---|
| TD-G3-1 | ด่วน 4 บรรทัด `customer waiting 01` … `customer waiting 04` | `201` · ทุกแถว `data-urgent="true"` | — |
| TD-G3-2 | ด่วน 5 บรรทัด `customer waiting 01` … `customer waiting 05` | `201` · ทุกแถว `data-urgent="true"` | TC-G3-1 |
| TD-G3-3 | ด่วน 6 บรรทัด `customer waiting 01` … `customer waiting 06` | `400` · `submit-error` · 0 แถว | TC-G3-2 |
| TD-G3-4 | **ไม่ติ๊ก** ด่วน 6 บรรทัดเดียวกัน | `201` · ทุกแถว `data-urgent="false"` | — |

### 3.4 G4 · ลำดับ 4 : 1

**TD-G4-1 (ตรงกับ V9 · ใช้ใน TC-G4-1):** reset → `{"paused": true}` → `staff1` ส่งชุดปกติ 10 บรรทัด `normal n01` … `normal n10` → ส่งชุดด่วน 5 บรรทัด `urgent u01` … `urgent u05` → ส่งชุดด่วนอีก 5 บรรทัด `urgent u06` … `urgent u10` → `{"paused": false}` → รอทุกแถวได้สถานะสุดท้าย → เรียงแถวตาม `data-seq`

| `data-seq` | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 | 13 | 14 | 15 | 16 | 17 | 18 | 19 | 20 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| รายการ | u01 | u02 | u03 | u04 | **n01** | u05 | u06 | u07 | u08 | **n02** | u09 | u10 | n03 | n04 | n05 | n06 | n07 | n08 | n09 | n10 |
| `urgent_streak` หลังหยิบ | 1 | 2 | 3 | 4 | 0 | 1 | 2 | 3 | 4 | 0 | 1 | 2 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

- รูปแบบ `data-urgent` ตาม `data-seq`: `U U U U N U U U U N U U N N N N N N N N`
- ที่ seq 4 (ด่วนติดกัน 3 มีปกติรอ) ยังหยิบด่วนได้ · ที่ seq 5 และ 10 (ด่วนติดกัน 4 มีปกติรอ) ต้องเป็นปกติ
- ด่วนทั้ง 10 (seq สูงสุด 12) ถูกหยิบก่อนปกติรายการที่ 3 (`n03` seq 13) · ในกลุ่มเดียวกัน seq เรียงตามลำดับที่รับ

**TD-G4-2 (ไม่มีปกติรอ · ยังไม่มี TC ที่รันได้):** reset → หยุด → ส่งด่วน 5 บรรทัด `urgent only 01` … `urgent only 05` → ส่งด่วน 1 บรรทัด `urgent only 06` → เปิด → `data-seq` 1–6 = `urgent only 01` … `06` ตามลำดับ (ด่วนติดกัน 6 ได้เพราะไม่มีปกติรอ)

**TD-G4-3 (unit test ของ picker · ยังไม่มี TC ที่รันได้):** `urgent_streak` = 3 + มีปกติรอ → เลือกด่วน · 4 + มีปกติรอ → เลือกปกติ · 4 + ไม่มีปกติรอ → เลือกด่วน · ไม่มีด่วนรอ → เลือกปกติแล้ว streak = 0 · รายการที่ถูกคืนจาก `PROCESSING` (มี `seq` แล้ว) ถูกหยิบซ้ำ → `seq` เดิม · `seq_counter` และ `urgent_streak` ไม่เปลี่ยน

### 3.5 G5 · ลองซ้ำ 3 ครั้ง

**TD-G5-1 (ตรงกับ V10 · TC-G5-1 ใช้บรรทัด `fail2` · TC-G5-2 ใช้บรรทัด `poison` + บรรทัดปกติ):** `staff1` ส่ง 1 ชุด 3 บรรทัด

| บรรทัด | ข้อความ | สิ่งที่ mock ทำ | ผลที่คาดหวัง | บรรทัดใน `nginx_access.log` |
|---|---|---|---|---|
| 1 | `where is my order now` | ตอบปกติ | `OK` · `data-attempts="1"` | 1 บรรทัด `200` |
| 2 | `[[REFUND:75:120]] fail2 refund please` | `500` เมื่อ `X-Attempt` 1 และ 2 · ครั้งที่ 3 ตอบปกติ | `ALERT` · `data-attempts="3"` · `data-request-id` = id ของครั้งที่ 3 | 3 บรรทัด `500` · `500` · `200` |
| 3 | `[[ORDER:90:120]] poison message` | `500` ทุกครั้ง | `ERROR` · `data-original-status="ERROR"` · `data-attempts="3"` · `answer` = `null` | 3 บรรทัด `500` (ไม่มีครั้งที่ 4) |

**TD-G5-2 (ส่งใหม่หลัง `ERROR` · ยังไม่มี TC ที่รันได้):** ส่ง `[[ORDER:90:120]] poison message` อีกครั้ง → ได้แถวใหม่ (`data-id` · `data-seq` ใหม่) นับ `data-attempts` ใหม่จนจบที่ `ERROR` `3` · แถวเดิมไม่เปลี่ยน

**TD-G5-3 (unit test ของ Dispatcher ด้วย upstream ปลอม · ยังไม่มี TC ที่รันได้):** ล้ม 1 ครั้งแล้วสำเร็จ → `attempts = 2` ผลปกติ · ไม่ส่ง `[DONE]` ภายใน 60,000 ms → ยกเลิกและนับล้มเหลว · ปิดการเชื่อมต่อก่อน `[DONE]` → ล้มเหลว · `[DONE]` มาแต่ JSON ไม่ครบ (UT-PARSE-2) หรือไม่ใช่ object เดียว (UT-PARSE-6 · 7) → ล้มเหลว · ล้มครบ 3 แบบใดก็ได้ → `ERROR` และเรียก upstream 3 ครั้งพอดี · ระหว่างครั้งรอ 300 ms · รายการที่ค้าง `PROCESSING` ด้วย `attempts = 2` แล้ว web เริ่มใหม่ → ถูกคืนเป็น `QUEUED` และเรียกได้อีก **1 ครั้ง** (ครั้งที่ 3) เท่านั้น

### 3.6 G6 · เพดาน 429

**TD-G6 (ตรงกับ V11):** reset → `{"paused": true}` แล้วส่งตามลำดับ (ไม่ติ๊กด่วน เว้นแต่ระบุ) · P นับรวมทุกหน่วยงาน

| รหัสข้อมูล | ผู้ส่ง · ชุด | P ก่อนส่ง | P + n | ผลที่คาดหวัง | P หลังส่ง |
|---|---|---|---|---|---|
| (เตรียม) | `staff1` ปกติ 6 ชุด × 30 บรรทัด `queue fill 001` … `queue fill 180` | 0 → 150 | 30 … 180 | `201` ทุกชุด | 180 |
| **TD-G6-1** | `staff2` ปกติ 19 บรรทัด `queue fill 181` … `queue fill 199` | 180 | **199** | `201` | 199 |
| **TD-G6-2** | `staff2` ปกติ 1 บรรทัด `queue fill 200` | 199 | **200** | `201` | 200 |
| **TD-G6-3** | `staff1` ปกติ 1 บรรทัด `queue fill 201` | 200 | **201** | `429` · `Retry-After: 60` · `submit-error` · 0 แถว | 200 |
| TD-G6-4 | `staff1` ปกติ 8 บรรทัด | 200 | 208 | `429` · `Retry-After: 60` (⌈8 ÷ 8⌉ × 60) | 200 |
| TD-G6-5 | `staff1` ปกติ 9 บรรทัด | 200 | 209 | `429` · `Retry-After: 120` (⌈9 ÷ 8⌉ × 60) | 200 |
| TD-G6-6 | `staff1` ปกติ 17 บรรทัด | 200 | 217 | `429` · `Retry-After: 180` (⌈17 ÷ 8⌉ × 60) | 200 |
| **TD-G6-7** | `staff1` **ด่วน** 5 บรรทัด `customer waiting 01` … `05` | 200 | ไม่นับ | `201` · `admin1` เห็น `telemetry-pending` = 200 | 200 |
| (จบ) | `{"paused": false}` | — | — | รายการที่รับครบ 205 แถวได้สถานะสุดท้าย · ด่วน 5 แถวได้ `data-seq` 1–4 และ 6 (ปกติแทรกที่ seq 5) | 0 |

- TC ที่รันได้: **TC-G6-1** ใช้จุด TD-G6-1 · TD-G6-2 · TD-G6-3 · TD-G6-7 (เติม 199 ผ่าน API ด้วยบัญชี `staff1` บัญชีเดียว · ตรวจ `telemetry-pending` = 200) · TD-G6-4 ถึง TD-G6-6 ยังไม่มี TC ที่รันได้ (ข้อเสนอ P-B5)

### 3.7 G7 · ลำดับสถานะ

ใช้ TD-PRI-1 ถึง TD-PRI-5 ในหัวข้อ 2 (`ALERT` ชนะ `WARN` · `INVALID` ชนะ `ALERT` · `WARN` + `WARN` = `WARN` · `INVALID` ชนะทุกอย่าง)

### 3.8 G8 · การแก้ผล

**เตรียม:** reset → `staff1` ส่ง 4 บรรทัด `[[ORDER:59:120]] where is it` (ทุกแถวได้ `WARN`) → ล็อกอิน `reviewer1` → กด `override-open` ของแถว → เลือก `OK` ใน `override-status` → กรอก `override-reason` → `override-submit`

| รหัสข้อมูล | เหตุผลที่กรอก | ความยาวหลังตัดช่องว่าง | ผลที่คาดหวัง | TC ที่รันได้ |
|---|---|---|---|---|
| TD-G8-1 | `wrong cat` | 9 | ปฏิเสธ · `override-error` · `data-status="WARN"` | TC-G8-1 |
| TD-G8-2 | `   wrong cat   ` | 9 | ปฏิเสธ | — |
| TD-G8-3 | `ผิด` (ตามที่คุณต้อมยกตัวอย่าง) | 3 | ปฏิเสธ | — |
| TD-G8-4 | `ผิดหมวดนะ` | 9 | ปฏิเสธ | — |
| TD-G8-5 | `wrong cat.` (แถวที่ 1) | 10 | รับ · `data-status="OK"` · `data-original-status="WARN"` · `overrides` มี `from_status=WARN` · `to_status=OK` · `username=reviewer1` · `created_at` | — |
| TD-G8-6 | `ตอบผิดหมวด` (แถวที่ 2) | 10 | รับ | TC-G8-2 (เหตุผลไทย 10 ตัว `หมวดไม่ตรง`) |
| TD-G8-7 | `wrong label` (แถวที่ 3) | 11 | รับ | TC-G8-2 |
| TD-G8-8 | `ผิดหมวดแล้ว` (แถวที่ 4) | 11 | รับ | — |
| TD-G8-9 | `staff1` · `staff2` · `admin1` | — | ไม่เห็น `override-open` · `POST /api/items/<id>/override` ตอบ `403` | TC-G8-3 (`staff1` · `admin1`) |
| TD-G8-10 | `reviewer1` แก้แถวที่ยัง `QUEUED` (Dispatcher หยุดอยู่) | 10 | ปฏิเสธ `409` | — |
| TD-G8-11 | `reviewer1` แก้แถว `[[ORDER:90:120]] poison message` ที่เป็น `ERROR` | 10 | ไม่มีปุ่ม `override-open` ในแถวนั้น · เรียก API ตรงได้ `409` · ยัง `ERROR` · `overrides` ไม่เพิ่ม | — |
| TD-G8-12 | `reviewer1` เรียก API ตรงด้วย body `{"status": 1, "reason": "wrong label"}` หรือ `{"status": "OK", "reason": 12345678901}` | — | `400` (ไม่ใช่สตริง JSON) · ไม่เปลี่ยนอะไร | — |

### 3.9 G9 · G10 · G11 · รายงานและ CSV

ทุกกรณีส่งและเปิดรายงานในวันเดียวกัน (Asia/Bangkok) · เปิด `/report` ด้วย `reviewer1` หลังทุกแถวได้สถานะสุดท้าย · ข้อความ OK = `where is it` (ไม่มีส่วนนำ → `OK`) · ข้อความ WARN = `[[ORDER:59:120]] where is it`

**TD-G10 (ตรงกับ V13 ส่วนรายงาน · ต่อเนื่องใน `U1` · TC-G10-1 ตรวจจุด 59.9 และ 60.1 ใน `U1` และจุด 60.0 ด้วย OK 3 · WARN 2 ใน `U2`):**

| รหัสข้อมูล | ส่งเพิ่ม (`staff1`) | OK | WARN | d | ok ÷ d × 100 | `data-ok-rate` | `data-alert` | `data-total` |
|---|---|---|---|---|---|---|---|---|
| **TD-G10-2** | OK 81 บรรทัด (30 + 30 + 21) และ WARN 54 บรรทัด (30 + 24) | 81 | 54 | 135 | 60.000 | `60.0` | `none` | 135 |
| **TD-G10-1** | อีก 1 ชุด: OK 1 + WARN 1 | 82 | 55 | 137 | 59.854 | `59.9` | `red` | 137 |
| **TD-G10-3** | อีก 1 ชุด: OK 1 | 83 | 55 | 138 | 60.145 | `60.1` | `none` | 138 |

**TD-G9 (ใน `U2` ด้วย `staff2`):**

| รหัสข้อมูล | ข้อมูล | ผลที่คาดหวังใน `report-row` ของ `U2` | TC ที่รันได้ |
|---|---|---|---|
| TD-G9-1 | 1 ชุด 7 บรรทัด: `where is it` × 3 · `[[ORDER:59:120]] where is it` · `[[REFUND:90:120]] refund please` · `help` · `[[ORDER:90:120]] poison x` | total 7 · ok 3 · warn 1 · alert 1 · invalid 1 · error 1 · `ok_rate` = 3 ÷ 5 = `60.0` · `none` (ไม่นับ `INVALID` · `ERROR` · นับ `ALERT`) | TC-G9-1 (ข้อมูลอีกชุดใน `U1`: OK 2 · WARN 1 · ALERT 1 · INVALID 1 · ERROR 1 → `50.0`) |
| TD-G9-2 | ต่อจาก TD-G9-1: `reviewer1` แก้แถว `OK` 1 แถวเป็น `WARN` เหตุผล `wrong cat.` | total 7 (ไม่เปลี่ยน) · ok 2 · warn 2 · `ok_rate` = `40.0` · `red` · แถวนั้น `data-original-status="OK"` | TC-G9-1 ขั้น ② ③ (แก้ `WARN` → `OK` · `50.0` → `75.0`) |
| TD-G9-3 | reset → `staff1` ส่ง `help` และ `[[ORDER:90:120]] poison x` | `U1`: total 2 · invalid 1 · error 1 · `ok_rate` = `NA` · `none` · `U2`: total 0 · `NA` · `none` | TC-G9-1 (`U2` ไม่มีรายการ → `NA`) |
| TD-G9-4 | unit test: d = 10,000 และ OK = 5,994 · 5,995 · 5,996 | `59.9` · `60.0` · `60.0` (`tenths` 599 · 600 · 600) | — |
| TD-G9-5 | unit test: d = 1 (OK 1) · d = 2 (OK 1 + WARN 1) | `100.0` · `50.0` | — |
| TD-G9-6 | unit test ของ `submit_date`: `received_at` = `2026-12-17T16:59:59.999Z` และ `2026-12-17T17:00:00.000Z` | `2026-12-17` และ `2026-12-18` (เวลาไทย 23:59:59.999 กับ 00:00:00.000) | — |
| TD-G9-7 | เปิด `/report` โดยไม่เลือกวัน | `report-date` = วันนี้ตาม Asia/Bangkok · มี `report-row` 2 แถว `U1` · `U2` | TC-G9-1 · TC-G10-1 · TC-G11-1 |
| TD-G9-8 | `reviewer1` เรียก `GET /api/report` ไม่มี `date` · `?date=2026-12-17` · `?date=2026-02-30` · `?date=abc` | วันนี้ (Asia/Bangkok) · วันนั้น · `400` · `400` (`/api/report/csv` ให้ผลเดียวกัน) | — |

**TD-G11-1 (ตรงกับ V13 ส่วน CSV · TC-G11-1 ตรวจเรื่องเดียวกันด้วยข้อมูลอีกชุด):** reset → ทำ TD-G9-1 ด้วย `staff2` และส่ง `help` กับ `[[ORDER:90:120]] poison x` ด้วย `staff1` → `reviewer1` กด `report-export-csv` → ได้ไฟล์ (วันที่ตัวอย่าง `2026-12-18`)

```text
date,unit,total,ok,warn,alert,invalid,error,ok_rate
2026-12-18,U1,2,0,0,0,1,1,NA
2026-12-18,U2,7,3,1,1,1,1,60.0
```

- บรรทัดแรกตรงลำดับคอลัมน์ทุกตัวอักษร (ไม่มี BOM) · ตัวเลขทุกช่องตรงกับ `data-total` · `data-n-ok` · `data-n-warn` · `data-n-alert` · `data-n-invalid` · `data-n-error` · `data-ok-rate` ของ `report-row` แถวเดียวกัน
- ทำ TD-G9-2 ต่อแล้วดาวน์โหลดใหม่ → แถว `U2` เป็น `…,U2,7,2,2,1,1,1,40.0`

### 3.10 G12 · สิทธิ์ และการเข้าสู่ระบบ

**TD-AUTH-1 (ใช้ใน TC-AUTH-1 · TC-AUTH-2):** ล็อกอินทั้ง 4 บัญชีด้วย `Hw-test-pass` สำเร็จ (staff → `/submit` · reviewer → `/results` · admin → `/telemetry`) · `staff1` กับรหัส `Wrong-pass` → `login-error` และยังอยู่ที่ `/login`

**TD-G12 (ตรงกับ V14):** เตรียมรายการของ `U1` 1 แถว (`staff1` ส่ง `where is it`) และของ `U2` 1 แถว (`staff2` ส่ง `where is it`)

| รหัสข้อมูล | บัญชี | `/submit` | `/results` | `/items/<id>` | `/report` + CSV | `/telemetry` | แก้ผล | TC ที่รันได้ |
|---|---|---|---|---|---|---|---|---|
| TD-G12-1 | `staff1` | ได้ | เห็นเฉพาะ `U1` | เฉพาะ `U1` (ของ `U2` → `/login?denied=1` · stream ของ `U2` → `403`) | ไม่ได้ | **ไม่ได้** (`/api/telemetry` → `403`) | ไม่ได้ (`403`) | TC-G12-3 · TC-G8-3 |
| TD-G12-2 | `staff2` | ได้ | **เห็นเฉพาะ `U2` ไม่เห็นแถว `U1`** | เฉพาะ `U2` (ของ `U1` → `/login?denied=1` · stream ของ `U1` → `403`) | ไม่ได้ | ไม่ได้ | ไม่ได้ (`403`) | TC-G12-1 · TC-UI-1 |
| TD-G12-3 | `reviewer1` | ไม่ได้ (`POST /api/batches` → `403`) | เห็น `U1` + `U2` · มี `override-open` (แถว `OK` `WARN` `ALERT` `INVALID`) | ทุกหน่วยงาน | ได้ | ไม่ได้ | ได้ | — (TC-AUTH-1 ตรวจหน้าแรก) |
| TD-G12-4 | `admin1` | **ไม่ได้** (`POST /api/batches` → `403`) | ไม่ได้ | ไม่ได้ (ไม่เห็นข้อความลูกค้า) | ไม่ได้ | ได้ | **ไม่ได้** (`403`) | TC-G12-2 · TC-G8-3 |
| TD-G12-5 | ไม่ล็อกอิน | → `/login` | → `/login` | → `/login` | → `/login` · CSV `401` | → `/login` | `401` | — |

---

## 4. Load Balance และ Failover ในโหมดจำลอง

| รหัสข้อมูล | ขั้นตอนและข้อมูล | ผลที่คาดหวัง | TC ที่รันได้ |
|---|---|---|---|
| TD-LB-1 (V15) | reset → `staff1` ส่ง 30 บรรทัด `load balance 01` … `load balance 30` → รอสถานะสุดท้าย → `admin1` เปิด `/telemetry` | `upstream-row` 2 แถว `127.0.0.1:8001` และ `127.0.0.1:8002` · `data-count` > 0 ทั้งคู่ (รวม 30) · `hw/app/logs/nginx_access.log` มีทั้ง 2 ที่อยู่ในช่อง `$upstream_addr` และช่องสุดท้าย `hw-7b-rt7t0a` | TC-TEL-1 |
| TD-FO-1 (V16) | `docker compose stop mock-ai-1` → รอ 10 วินาที → `staff1` ส่ง 20 บรรทัด `failover 01` … `failover 20` | ครบ 20 แถวได้ `OK` ไม่มี `ERROR` · บางแถวอาจมี `data-upstream="127.0.0.1:8002, 127.0.0.1:8001"` · `/telemetry` แถว `127.0.0.1:8002` เป็น `data-state="down"` (ผลล่าสุดเป็นการต่อไม่ได้ หรือไม่ตอบ HTTP ใน 30 วินาทีขณะที่ `8001` ตอบ) · `127.0.0.1:8001` เป็น `up` · จบแล้ว `docker compose start mock-ai-1` · NGINX พัก `8002` ต่ออีกถึง 30 วินาที (`fail_timeout=30s`) จึงต้องทำ TD-LB-1 ก่อน | TC-FO-1 |
| TD-KEY-1 | `curl -X POST http://127.0.0.1:8080/v1/chat/completions` จากใน container `nginx` โดยไม่มี `Authorization` หรือ key ผิด | `401` · ไม่มีคำขอถึง upstream | — |

---

## 5. ข้อมูลฝั่งเครื่องที่เช่า (ระยะ M · C)

ซ้อมแบบออฟไลน์ใน TC-AI-1 (`python -m pytest` ใน `hw/app/ai` ด้วยข้อมูลสังเคราะห์และ vLLM ปลอม) · ข้อมูลจริงข้างล่างใช้เฉพาะบนเครื่องที่เช่า

| ชุด | ข้อมูล | เงื่อนไข |
|---|---|---|
| ชุดเทรน | 8,000 แถวจากกองเทรน (เลขแถว i mod 10 = 0–7 · 21,498 แถว) ของ `bitext/Bitext-customer-support-llm-chatbot-training-dataset` split `train` · `sorted(random.Random(2785623519).sample(กองเทรน, 8000))` | ห้ามใช้แถว i mod 10 = 9 · `split.json` คำนวณซ้ำได้ |
| Validation | 800 แถวจากกอง validation (i mod 10 = 8 · 2,687 แถว) ด้วยวิธีเดียวกัน | ใช้เลือก checkpoint และคิด `macro_f1_category` ใน `COMPARE.md` |
| ชุดวัดผลลับ | 200 ข้อความ `hidden_eval/<id>.txt` (5–500 ตัวอักษร) + `manifest.csv` | อยู่บนเครื่องที่เช่าเท่านั้น · commit เฉพาะ `manifest.csv` · `ORDER = sorted(ids, key=lambda i: sha256(f"rt7t0axiapsj:{i}").hexdigest())` |
| ขั้น C1 (`gpu-e2e.gif`) | 10 รายการแรกของ `ORDER` วางใน `submit-text` 1 ชุด ผ่านเว็บโหมด GPU | ทุกรายการได้สถานะสุดท้าย · `request_id` ทุกตัวพบใน `nginx_access.log` · มีทั้ง `127.0.0.1:8001` และ `127.0.0.1:8002` |
| ยิงโหลด | ผู้ใช้ `u` คำขอ `j` ใช้ `ORDER[(u + j) % 200]` | ตาม NFR-01 ถึง NFR-03 |
