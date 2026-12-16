# 14 · Claude (yolo1) · ระยะ M · C · E บน GPU จริง และการตรวจจำลองก่อนส่ง · แทร็ก B

คำตอบของ AI ต่อคำสั่งในหัวข้อ 16 ของ [`PROMPTS.md`](../../PROMPTS.md) · สรุปจากรายงานที่ส่งให้พนักงานหลังงานแต่ละช่วง (ตัวเลขทั้งหมดอยู่ในไฟล์ผลดิบของ `results/` และ branch `evidence-live`)

## 1. เช่าเครื่องและรันตาม runbook (16 ธ.ค. 2569 · 17:20–18:46 UTC)

- เครื่อง: Vast.ai `66255660` · 2× RTX 4090 · ตรวจตำแหน่งของ IP แล้วอยู่ Ho Chi Minh City (ไม่ใช่จีน ตามที่อาจารย์สั่ง) · ป้ายเครื่อง `hw-7b-rt7t0a`
- เปิด `recorder.py` เป็นงานแรก (sha256 ตรงกับของผู้สอน) · heartbeat 584 บรรทัด · push ทุก ~10 นาที
- `setup`: ติดตั้ง vLLM 0.35.0 · ดาวน์โหลด Qwen3-4B-Instruct-2507 · `prepare_data.py` (train 8,000 · val 800 · ไม่มีข้อความซ้ำกับชุดลับ) · ซ้อม 3 step บน GPU จริงก่อนเริ่มช่วง `train`
- `train`: LoRA r 16 · DDP 2 GPU · 1,000 step ใน 18 นาที · `val_loss` 0.479 → 0.452 · เลือก `checkpoint-1000`
- `eval`: validation 800 แถว × 2 โมเดล และชุดวัดผลลับ 200 ข้อความ × 2 โมเดล ผ่าน NGINX แบบที่ 3 · ไม่มี error
- `serve`: ต่อเว็บโหมด GPU ส่ง 10 รายการแรกของ `ORDER` ได้สถานะครบ · อัด `gpu-e2e.gif`
- `load`: ความจุ `c1` 2 · `c2` 256 · `c3` 512 (ทุกขั้นของ `c3` ผ่าน SLO) · อัด `gpu-load.gif`
- `failover`: 256 ผู้ใช้ · หยุด `8002` ที่วินาที 30.0 · error [0, 30) · [30, 40) · [40, 90) = 0 · 129 · 0 → ผ่าน · อัด `gpu-failover.gif`
- `teardown`: เก็บผลกลับ (sha256 ตรงกับ heartbeat ทุกไฟล์) · ปิด recorder ด้วย SIGTERM (`final_push=ok`) · ลบเครื่อง · `instances_empty.txt`

## 2. ปัญหาที่พบและการตัดสินใจ

| ปัญหา | ทำอย่างไร |
|---|---|
| เทรน step แรกล้ม `Failed to find C compiler` (image `-runtime` ไม่มี gcc ที่ Triton ต้องใช้) | ติดตั้ง `build-essential` แล้วซ้อมใหม่ผ่าน · เพิ่มในขั้นติดตั้งของ runbook |
| พนักงานยังไม่ได้ล็อกอิน Vast.ai ตอนเทรน | ช่อง 1 ของ timelapse จึงเป็นหน้าที่ยังไม่ล็อกอิน · บันทึกไว้ใน DELIVERY ตามจริง |
| วิดีโอย้อนตรวจรอบแรกเห็นเลขท้ายบัตร และหน้า Instances ไม่ว่าง (เครื่องแทร็ก A ยังเช่าอยู่) | เบลอเลขท้ายบัตร · หลังลบเครื่องแทร็ก A อัดใหม่ให้หน้า Instances ว่าง (เกินกรอบ 60 นาที บอกไว้ใน commit และ DELIVERY) · เพิ่มกฎเบลอเลขท้ายบัตรใน `dashboard/lib/blur.mjs` |
| ปุ่ม Export All ของหน้า Billing เปิดเมนู Export CSV / Export PDF | แก้ `backcheck.mjs --export-billing` ให้กดเมนู CSV |

## 3. การตรวจจำลองก่อนส่ง

- คำนวณซ้ำจากข้อมูลดิบ: โซ่ hash ของ heartbeat · เวลา push ฝั่ง server · ช่วง `train` · ทุก `request_id` ใน `predictions.jsonl` `baseline_predictions.jsonl` `loadgen_raw.jsonl` พบใน `nginx_access.log` 1 : 1 · `summary.json` ตรงกับที่คำนวณซ้ำทุกค่า · Failover สอดคล้องกับ `nginx_error.log` และ heartbeat
- เปิดเว็บจาก clone ใหม่ของ GitHub ด้วย 3 คำสั่ง: `/api/health` ตอบใน 85 วินาที · Test Case ของเว็บผ่าน 45/45
- ผู้ตรวจจำลอง (Claude sub-agent ที่ไม่เห็นบทสนทนาเดิม) พบตัวเลขในเอกสารไม่ตรงผลดิบ 2 จุดและคำที่ค้างจากรุ่นก่อน: แก้ใน DELIVERY · BUGS-SECRET · USER-STORIES · REQUIREMENTS · REPORT แล้ว · จุดที่อยู่ในไฟล์ของ `results/` ซึ่ง sha256 ถูกบันทึกใน heartbeat ไม่แก้ไฟล์ แต่บันทึกค่าที่ถูกไว้ใน DELIVERY หัวข้อ 5
- สิ่งที่แก้ไม่ได้หลังลบเครื่อง (บอกไว้ใน DELIVERY): แถวที่ 11 ใน `gpu-e2e.gif` ที่ค้างจากโหมดจำลอง · ช่อง 1 ของ timelapse
