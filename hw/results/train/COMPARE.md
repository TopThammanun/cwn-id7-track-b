# COMPARE · SupportTriage (แทร็ก B · `hw-7b-rt7t0a`)

Baseline = `Qwen/Qwen3-4B-Instruct-2507` (ไม่เทรน) · โมเดลที่เทรน = LoRA `triage` (r 16 · 2 epoch · `checkpoint-1000`) บนเครื่อง 2× RTX 3090 (Vast.ai `66797152` · Taipei, Taiwan) · prompt ชุดเดียวกัน (`prompt.md` sha256 `5967c0c5…`) · `temperature` 0 · `max_tokens` 256 · ทุกคำขอผ่าน NGINX `127.0.0.1:8080` (ระบบแบบที่ 3)

## 1. ตัวชี้วัดบน validation ของตัวเอง (M3)

validation 800 แถวตาม `split.json` · คำนวณจาก `val_predictions.jsonl` ด้วยสูตรข้อ 6 ของโจทย์ (เศษส่วนแม่นยำ ปัดครั้งเดียว) · ไฟล์ตัวเลข `val-summary.json`

| ตัวชี้วัด | Baseline | โมเดลที่เทรน | ต่าง |
|---|---:|---:|---:|
| `macro_f1_category` (หลัก) | 0.931 | **0.998** | +0.067 |
| `acc_intent` | 84.3 | **99.8** | +15.5 |
| `json_valid_pct` | 100.0 | 99.9 | -0.1 |
| M (แถว) · intent ถูก · JSON ใช้ได้ | 800 · 674 · 800 | 800 · 798 · 799 | |

F1 รายหมวด (TP / FP / FN จาก `val-summary.json`)

| หมวด | Baseline F1 | (TP/FP/FN) | เทรนแล้ว F1 | (TP/FP/FN) |
|---|---:|---|---:|---|
| `ACCOUNT` | 0.9885 | 172/3/1 | 1.0000 | 173/0/0 |
| `CANCEL` | 0.8095 | 17/0/8 | 1.0000 | 25/0/0 |
| `CONTACT` | 0.9748 | 58/3/0 | 1.0000 | 58/0/0 |
| `DELIVERY` | 0.8704 | 47/1/13 | 0.9917 | 60/1/0 |
| `FEEDBACK` | 0.8320 | 52/5/16 | 1.0000 | 68/0/0 |
| `INVOICE` | 0.9926 | 67/0/1 | 1.0000 | 68/0/0 |
| `ORDER` | 0.9160 | 109/11/9 | 0.9957 | 117/0/1 |
| `PAYMENT` | 0.9748 | 58/3/0 | 1.0000 | 58/0/0 |
| `REFUND` | 0.9010 | 91/20/0 | 1.0000 | 91/0/0 |
| `SHIPPING` | 0.9796 | 48/2/0 | 0.9895 | 47/0/1 |
| `SUBSCRIPTION` | 1.0000 | 33/0/0 | 1.0000 | 33/0/0 |

เกณฑ์ของโจทย์ (ข้อ 7) ตัดสินบนชุดวัดผลลับโดย `hw_checker` (ต้อง ≥ 0.850 และดีกว่า Baseline ≥ 0.050) · บน validation ของเรา โมเดลที่เทรนได้ 0.998 และดีกว่า Baseline 0.067

## 2. ชุดวัดผลลับ (C2) · สิ่งที่เราตรวจได้โดยไม่มีเฉลย

| ไฟล์ | รายการ | error | `answer` null | ตอบจาก `8001` / `8002` |
|---|---:|---:|---:|---|
| `baseline_predictions.jsonl` | 200 | 0 | 0 | 101 / 99 |
| `predictions.jsonl` | 200 | 0 | 0 | 100 / 100 |

หมวดของ 2 โมเดลต่างกัน 23 จาก 200 ข้อความ

### รายการของชุดวัดผลลับที่ดูด้วยตาแล้วโมเดลที่เทรนอาจตอบผิด (8 รายการ · จัดกลุ่มตามสาเหตุ · M4b)

ไม่มีเฉลยของชุดลับ จึงเลือกจากรายการที่หมวดหรือเจตนาอยู่บนรอยต่อเดียวกับข้อที่โมเดลผิดจริงบน validation (หัวข้อ 3) แล้วอ่านข้อความทุกข้อ · ข้อความเต็มไม่ใส่ในไฟล์นี้ (เป็น input ของชุดลับ) อ้างด้วย `id` · คำตอบของโมเดลที่เทรนรอบนี้ตรงกับรอบ 1 ทั้ง 200 ข้อ (หมวดและเจตนา)

| กลุ่มสาเหตุ | id | คำตอบของโมเดลที่เทรน | เหตุผลที่สงสัย |
|---|---|---|---|
| A · รอยต่อ `DELIVERY/delivery_period` กับ `ORDER/track_order` (ถามว่า "ของจะมาถึงเมื่อไร") | `40ba2355` · `904809b4` · `217e6eac` · `58ae0b20` | `DELIVERY/delivery_period` | ข้อที่ผิดหมวดบน validation (แถว 25118) คือรูปแบบนี้: เฉลย `ORDER/track_order` แต่โมเดลตอบ `DELIVERY/delivery_period` · ประโยคที่มีคำว่า purchase/order + arrive อาจเป็น `ORDER` ในเฉลย |
| B · เจตนาใน `ACCOUNT`: สมัครไม่ได้ (`registration_problems`) กับเปิดบัญชี (`create_account`) | `4b81770c` · `78ed297e` | `ACCOUNT/create_account` | ข้อความบอกว่า "มีปัญหากับการเปิดบัญชี" ซึ่งใกล้ `registration_problems` · หมวดถูกแน่ (`ACCOUNT`) ผิดได้เฉพาะ `intent` |
| C · เจตนาใน `CONTACT`: ฝ่ายบริการลูกค้า กับ คนจริง | `6701cb44` · `c9dbfdea` | `CONTACT/contact_customer_service` | Baseline ตอบ `contact_human_agent` · ทั้ง 2 เจตนาอยู่หมวดเดียวกัน ผิดได้เฉพาะ `intent` |

## 3. ข้อที่โมเดลที่เทรนผิดบน validation (2 จาก 800)

| แถว | เฉลย | คำตอบ | สาเหตุ |
|---|---|---|---|
| 22978 | `SHIPPING/set_up_shipping_address` | `answer` null (`json_invalid: Unterminated string`) | คำตอบปิด object ด้วย `'}` โดยไม่มี `"` ปิดสตริง `reply` · เป้าหมายตอนเทรนตัด `reply` ที่ 300 ตัวอักษร (ตัดกลางประโยค) โมเดลจึงเรียนรู้ว่าจบ reply ได้ทุกตำแหน่ง และครั้งนี้จบหลังเครื่องหมาย `'` ที่อยู่ในข้อความ · นับเป็นคำตอบผิด (FN ของ `SHIPPING`) · รอบ 1 ผิดข้อเดียวกันแบบเดียวกัน |
| 25118 | `ORDER/track_order` | `DELIVERY/delivery_period` | ถามเรื่อง ETA ของ delivery ครั้งล่าสุด · คำว่า delivery ดึงไปหมวด `DELIVERY` (กลุ่ม A ในหัวข้อ 2) |

## 4. Overfitting

| epoch | step | ค่าเฉลี่ย `train_loss` ของ epoch นั้น (จาก `train-log.csv`) | `train_loss` 50 step สุดท้ายของ epoch | `val_loss` (จาก `val-log.csv`) | `val_metric` |
|---:|---:|---:|---:|---:|---:|
| 1 | 500 | 0.6028 (500 step) | 0.4902 | 0.47924 | 1.0 |
| 2 | 1000 | 0.4223 (500 step) | 0.4102 | 0.45227 | 1.0 |

- `val_loss` ลดลงจาก 0.47924 (epoch 1) เป็น 0.45227 (epoch 2) · ช่องว่างระหว่าง `train_loss` 50 step สุดท้ายกับ `val_loss` ท้ายสุด +0.0421 · ไม่พบ Overfitting ใน 2 epoch
- `val_metric` (macro F1 จากการ generate บน validation 200 แถวคงที่) ทั้ง 2 epoch = 1.0 / 1.0 · กติกาเลือก checkpoint: best val_metric, then lowest val_loss (validation rows only) → `checkpoint-1000`
- ช่วง `train` ตามนิยามของ README (heartbeat บรรทัดแรกถึงบรรทัดสุดท้ายของช่วง `train`): 2026-12-19T14:52:52.384Z ถึง 2026-12-19T15:39:00.304Z = 2,767.9 วินาที (46.1 นาที · เพดาน 60 นาที) · ในช่วงนี้เทรน 1,000 step ใช้ 2,717.2 วินาที (`train-config.json` · `outcome.train_seconds`) · ตัวกันเวลา (55 นาที) ไม่ทำงาน (`stop_reason` = `completed`)
- สิ่งที่ควรทำต่อ: ไม่ต้องเพิ่ม epoch (`val_loss` ยังลดและ `val_metric` เต็มแล้ว) · ควรตัด `reply` ของเป้าหมายที่ขอบประโยคแทนการตัดที่ 300 ตัวอักษรพอดี (แก้ JSON ไม่ปิดสตริงแบบแถว 22978) · เพิ่มตัวอย่าง `ORDER/track_order` ที่มีคำว่า delivery/arrive ในชุดเทรน (แก้รอยต่อแบบแถว 25118) · ถ้าเวลาเหลือ ลองใช้ validation ส่วนที่ไม่ใช่ 200 แถวคงที่ในการเลือก checkpoint เพราะ `val_metric` เต็มทั้ง 2 epoch จึงแยก checkpoint ไม่ได้
