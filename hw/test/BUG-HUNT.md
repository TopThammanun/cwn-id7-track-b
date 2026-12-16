# BUG-HUNT · SupportTriage (แทร็ก B ข้อ 5)

รันชุดทดสอบ Playwright ชุดเดียวกับ [TEST-REPORT.md](TEST-REPORT.md) (47 Test Case ไม่แก้สักบรรทัด) กับเว็บที่เปิด `BUG_MODE=1` แล้วสรุปว่าจับบั๊กที่ฝังไว้ได้กี่ข้อจาก 3

**ผล: จับได้ 3 จาก 3** · Test Case ไม่ผ่าน 5 ข้อ จาก 47

## วิธีรัน

```bash
cd hw/app && sed -i 's/^BUG_MODE=0/BUG_MODE=1/' .env && docker compose up -d web      # เปลี่ยนเฉพาะ BUG_MODE
cd ../test/e2e && OUTPUT_DIR=test-results-bug RESULTS_FILE=results/bughunt.json npx playwright test
cd ../../app && sed -i 's/^BUG_MODE=1/BUG_MODE=0/' .env && docker compose up -d web      # คืนค่า
```

- วันเวลา: 16 ธันวาคม 2569 ราว 11:41–11:46 UTC · commit `8367f22` (โค้ดเดียวกับรอบ TEST-REPORT)
- ผลดิบ: [evidence/bughunt/results.json](evidence/bughunt/results.json) · ตาราง: [evidence/bughunt/summary.md](evidence/bughunt/summary.md) · GIF ของทุกข้อที่ไม่ผ่าน: [evidence/bughunt/gif/](evidence/bughunt/gif/)

## ความโปร่งใสเรื่อง "ยังไม่เปิดดู BUGS-SECRET.md"

ชุดทดสอบนี้เขียนโดยทีม AI เดียวกับที่ฝังบั๊ก (yolo1 เป็นผู้กำหนดบั๊ก 3 ข้อในสัญญากลางของทีม และเป็นผู้เขียนชุด Playwright) **การล่าบั๊กครั้งนี้จึงไม่ใช่การทดสอบแบบไม่รู้คำตอบ** สิ่งที่ทำเพื่อให้ผลยังมีความหมาย:

- Test Case มาจากตารางค่าขอบในไฟล์โจทย์หัวข้อ 5 และ 9 กับกติกากลาง G1–G12 ตาม [TEST-PLAN.md](TEST-PLAN.md) ไม่ได้เพิ่มหรือปรับข้อใดเพื่อรอบนี้
- การจับคู่ "Test Case ที่ไม่ผ่าน → กติกาที่ผิด" ด้านล่างทำจากข้อความ Expected/Received ของ Playwright ก่อน แล้วจึงเทียบกับ [BUGS-SECRET.md](../docs/BUGS-SECRET.md) ในขั้นสุดท้าย

## Test Case ที่ไม่ผ่าน และกติกาที่ผิด

| Test Case | Expected | Received | วิเคราะห์จากผล | กติกาที่ผิด |
|---|---|---|---|---|
| **TC-R1-2** `[[REFUND:75:120]] refund please` | `ALERT` | `WARN` | เรื่องเงินที่ `conf_pct` = 75 ต้องจัดการทันที (≥ 75) แต่ได้ "ต้องดู" · TC-R1-1 (74) และ TC-R1-3 (76) ผ่าน → ผิดเฉพาะที่เส้นพอดี | **R1 ที่ conf 75** |
| TC-R1-4 `[[CANCEL:75:120]] …` · TC-R1-5 `[[PAYMENT:75:120]] …` | `ALERT` | `WARN` | อาการเดียวกันในหมวดเรื่องเงินอีก 2 หมวด → ผิดที่เส้นของ R1 ทั้งกลุ่ม ไม่ใช่เฉพาะ REFUND | R1 ที่ conf 75 (ข้อเดียวกัน) |
| **TC-R2-2** `[[ORDER:60:120]] where is it` | `OK` | `WARN` | หมวดอื่นที่ `conf_pct` = 60 ต้องปกติ (< 60 จึงต้องดู) · TC-R2-1 (59) และ TC-R2-3 (61) ผ่าน | **R2 ที่ conf 60** |
| **TC-G6-1** งานปกติค้าง 199 + ชุดใหม่ 1 (P + n = 200) | HTTP 201 | HTTP 429 | ชุดที่ทำให้ P + n = 200 พอดีต้องถูกรับ แต่ถูกปฏิเสธ | **G6 ที่ P + n = 200** |

เทียบกับ [BUGS-SECRET.md](../docs/BUGS-SECRET.md): บั๊กที่ฝังคือ R1 (conf 75 → `WARN`) · R2 (conf 60 → `WARN`) · G6 (P + n = 200 → 429) **ตรงทั้ง 3 ข้อ**

Test Case ที่จับบั๊กได้: **TC-R1-2 · TC-R1-4 · TC-R1-5 · TC-R2-2 · TC-G6-1** · TC-SSE-1 และ Test Case กลุ่ม G อื่นยังผ่านเพราะใช้ข้อความที่ไม่มีส่วนนำ (`ORDER` ความมั่นใจ 90) ซึ่งไม่อยู่บนเส้นค่าขอบใด

## ข้อที่จับไม่ได้

ไม่มี (จับได้ครบ 3)
