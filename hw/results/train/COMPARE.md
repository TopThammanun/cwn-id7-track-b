# COMPARE · SupportTriage (แทร็ก B · `hw-7b-rt7t0a`)

Baseline = `Qwen/Qwen3-4B-Instruct-2507` (ไม่เทรน) · โมเดลที่เทรน = LoRA `triage` (r 16 · 2 epoch · `checkpoint-1000`) บนเครื่อง 2× RTX 4090 (Vast.ai `66255660`) · prompt ชุดเดียวกัน (`prompt.md` sha256 `5967c0c5…`) · `temperature` 0 · `max_tokens` 256 · ทุกคำขอผ่าน NGINX `127.0.0.1:8080` (ระบบแบบที่ 3)

## 1. ตัวชี้วัดบน validation ของตัวเอง (M3)

validation 800 แถวตาม `split.json` · คำนวณจาก `val_predictions.jsonl` ด้วยสูตรข้อ 6 ของโจทย์ (เศษส่วนแม่นยำ ปัดครั้งเดียว) · ไฟล์ตัวเลข `val-summary.json`

| ตัวชี้วัด | Baseline | โมเดลที่เทรน | ต่าง |
|---|---:|---:|---:|
| `macro_f1_category` (หลัก) | 0.932 | **0.998** | +0.066 |
| `acc_intent` | 84.5 | **99.8** | +15.3 |
| `json_valid_pct` | 100.0 | 99.9 | -0.1 |
| M (แถว) · intent ถูก · JSON ใช้ได้ | 800 · 676 · 800 | 800 · 798 · 799 | |

F1 รายหมวด (TP / FP / FN จาก `val-summary.json`)

| หมวด | Baseline F1 | (TP/FP/FN) | เทรนแล้ว F1 | (TP/FP/FN) |
|---|---:|---|---:|---|
| `ACCOUNT` | 0.9885 | 172/3/1 | 1.0000 | 173/0/0 |
| `CANCEL` | 0.8095 | 17/0/8 | 1.0000 | 25/0/0 |
| `CONTACT` | 0.9748 | 58/3/0 | 1.0000 | 58/0/0 |
| `DELIVERY` | 0.8807 | 48/1/12 | 0.9917 | 60/1/0 |
| `FEEDBACK` | 0.8320 | 52/5/16 | 1.0000 | 68/0/0 |
| `INVOICE` | 0.9926 | 67/0/1 | 1.0000 | 68/0/0 |
| `ORDER` | 0.9198 | 109/10/9 | 0.9957 | 117/0/1 |
| `PAYMENT` | 0.9748 | 58/3/0 | 1.0000 | 58/0/0 |
| `REFUND` | 0.9010 | 91/20/0 | 1.0000 | 91/0/0 |
| `SHIPPING` | 0.9796 | 48/2/0 | 0.9895 | 47/0/1 |
| `SUBSCRIPTION` | 1.0000 | 33/0/0 | 1.0000 | 33/0/0 |

เกณฑ์ของโจทย์ (ข้อ 7) ตัดสินบนชุดวัดผลลับโดย `hw_checker` (ต้อง ≥ 0.850 และดีกว่า Baseline ≥ 0.050) · บน validation ของเรา โมเดลที่เทรนได้ 0.998 และดีกว่า Baseline 0.066

## 2. ชุดวัดผลลับ (C2) · สิ่งที่เราตรวจได้โดยไม่มีเฉลย

| ไฟล์ | รายการ | error | `answer` null | ตอบจาก `8001` / `8002` |
|---|---:|---:|---:|---|
| `baseline_predictions.jsonl` | 200 | 0 | 0 | 99 / 101 |
| `predictions.jsonl` | 200 | 0 | 0 | 99 / 101 |

หมวดของ 2 โมเดลต่างกัน 22 จาก 200 ข้อความ · อ่านทุกข้อความแล้ว โมเดลที่เทรนตอบหมวดตามความหมายของ Bitext ในทุกข้อ ส่วน Baseline สับสนเป็นกลุ่ม: ร้องเรียน (`FEEDBACK/complaint`) → `REFUND` · ค่าธรรมเนียมยกเลิก (`CANCEL/check_cancellation_fee`) → `REFUND`/`PAYMENT`/`SUBSCRIPTION` · ระยะเวลาส่ง (`DELIVERY/delivery_period`) → `ORDER/track_order` · วิธีจัดส่ง (`DELIVERY/delivery_options`) → `SHIPPING` · ซื้อสินค้าที่สะกดผิด ("earn") → `FEEDBACK`/`ACCOUNT` ซึ่งตรงกับกลุ่มที่ Baseline ผิดบน validation (FEEDBACK→REFUND 15 · DELIVERY→ORDER 10 · CANCEL→REFUND 5)

### รายการของชุดวัดผลลับที่ดูด้วยตาแล้วโมเดลที่เทรนอาจตอบผิด (8 รายการ · จัดกลุ่มตามสาเหตุ)

ไม่มีเฉลยของชุดลับ จึงเลือกจากรายการที่หมวดหรือเจตนาอยู่บนรอยต่อเดียวกับข้อที่โมเดลผิดจริงบน validation · ข้อความเต็มไม่ใส่ในไฟล์นี้ (เป็น input ของชุดลับ) อ้างด้วย `id`

| กลุ่มสาเหตุ | id | คำตอบของโมเดลที่เทรน | เหตุผลที่สงสัย |
|---|---|---|---|
| A · รอยต่อ `DELIVERY/delivery_period` กับ `ORDER/track_order` (ถามว่า "ของจะมาถึงเมื่อไร") | `40ba2355` · `904809b4` · `217e6eac` · `58ae0b20` | `DELIVERY/delivery_period` | ข้อเดียวที่ผิดหมวดบน validation (แถว 25118) คือรูปแบบนี้: เฉลย `ORDER/track_order` แต่โมเดลตอบ `DELIVERY/delivery_period` · ประโยคที่มีคำว่า purchase/order + arrive อาจเป็น `ORDER` ในเฉลย |
| B · เจตนาใน `ACCOUNT`: สมัครไม่ได้ (`registration_problems`) กับเปิดบัญชี (`create_account`) | `4b81770c` · `78ed297e` | `ACCOUNT/create_account` | ข้อความบอกว่า "มีปัญหากับการเปิดบัญชี" ซึ่งใกล้ `registration_problems` · หมวดถูกแน่ (`ACCOUNT`) ผิดได้เฉพาะ `intent` |
| C · เจตนาใน `CONTACT`: ฝ่ายบริการลูกค้า กับ คนจริง | `6701cb44` · `c9dbfdea` | `CONTACT/contact_customer_service` | Baseline ตอบ `contact_human_agent` · ทั้ง 2 เจตนาอยู่หมวดเดียวกัน ผิดได้เฉพาะ `intent` |

## 3. ข้อที่โมเดลที่เทรนผิดบน validation (2 จาก 800)

| แถว | เฉลย | คำตอบ | สาเหตุ |
|---|---|---|---|
| 22978 | `SHIPPING/set_up_shipping_address` | `answer` null (`json_invalid: Unterminated string`) | คำตอบยาว 103 token (ไม่ชน `max_tokens`) แต่ปิด object ด้วย `'}` โดยไม่มี `"` ปิดสตริง `reply` · เป้าหมายตอนเทรนตัด `reply` ที่ 300 ตัวอักษร (ตัดกลางประโยค) โมเดลจึงเรียนรู้ว่าจบ reply ได้ทุกตำแหน่ง และครั้งนี้จบหลังเครื่องหมาย `'` ที่อยู่ในข้อความ · นับเป็นคำตอบผิด (FN ของ `SHIPPING`) |
| 25118 | `ORDER/track_order` | `DELIVERY/delivery_period` | ถามเรื่อง ETA ของ delivery ครั้งล่าสุด · คำว่า delivery ดึงไปหมวด `DELIVERY` (กลุ่ม A ด้านบน) |

แนวแก้ถ้าเทรนรอบหน้า: ตัด `reply` ของเป้าหมายที่ขอบประโยคแทนการตัดที่ 300 ตัวอักษรพอดี · เพิ่มตัวอย่าง ORDER ที่มีคำว่า delivery/arrive · ฝั่งแปลงคำตอบไม่ซ่อมสตริงให้ (ตามข้อตกลงของ `answer`) จึงไม่แก้ที่ตัวแปลง

## 4. Overfitting

| ช่วง | ค่าเฉลี่ย `train_loss` (จาก `train-log.csv`) | `val_loss` (จาก `val-log.csv`) | `val_metric` |
|---|---:|---:|---:|
| step 1–49 (epoch < 0.1) | 1.1666 (49 step) | — | — |
| step 450–499 (ท้าย epoch 1) | 0.4876 (50 step) | 0.47853 | 1.0 |
| step 950–1000 (ท้าย epoch 2) | 0.4096 (51 step) | 0.45154 | 1.0 |

- `val_loss` ลดลงจาก 0.47853 (epoch 1) เป็น 0.45154 (epoch 2) ไม่กลับขึ้น · ช่องว่างระหว่าง `train_loss` ท้าย epoch 2 กับ `val_loss` ราว 0.04 · ไม่พบ Overfitting ใน 2 epoch
- `val_metric` (macro F1 จากการ generate 24 token บน validation 200 แถวคงที่) เป็น 1.0 ทั้ง 2 epoch จึงใช้ `val_loss` ตัดสิน (กติกาเลือก checkpoint: `val_metric` สูงสุด แล้ว `val_loss` ต่ำสุด) → `checkpoint-1000`
- ตัวกันเวลาไม่ทำงาน: เทรนครบ 1,000 step ใน 1,080 วินาที · ช่วง `train` ทั้งหมด 1,107 วินาที (เพดาน 60 นาที)
