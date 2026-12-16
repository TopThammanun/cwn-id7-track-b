# DECISION · แทร็ก B (SupportTriage · Qwen3-4B) · บล็อก B08 Debate

ผู้ตัดสิน: Claude (Opus 5.5) · 2026-12-16 · ตัดสินจากสเปกและตัวเลข ไม่ได้รันเทรน

## คำถาม (Q-B)

เลือก LoRA (base bf16) หรือ QLoRA (4-bit NF4) พร้อม `lora_rank` · `epochs` · effective batch · learning rate · จำนวน GPU (1 หรือ 2) ให้จบในช่วง `train` 60 นาทีและถึงเป้า

ข้อมูลจากโจทย์: `Qwen/Qwen3-4B-Instruct-2507` · ชุดเทรน 8,000 แถว / validation 800 แถว · คำตอบเป้าหมายเป็น JSON `{category, intent, reply ≤ 300 ตัวอักษร}` · `max_tokens` 256 · `macro_f1_category` ≥ 0.850 และสูงกว่าโมเดลตั้งต้น ≥ 0.050 · เสิร์ฟด้วย vLLM + adapter

## เทียบคำตอบ

| ค่า | คำตอบ A (Codex) | คำตอบ B (Claude) | ค่าปัจจุบันใน `train_qlora.py` / `run_train.sh` | **ตัดสิน** |
|---|---|---|---|---|
| method | LoRA (bf16) | LoRA (bf16) | `lora` (bf16 · มี `--method qlora` สำรอง) | **LoRA bf16** |
| `lora_rank` | 16 | 16 (alpha 32 · dropout 0.05 · 7 projection) | 16 · alpha 32 · dropout 0.05 · q k v o gate up down | **16** (alpha 32) |
| `epochs` | 2 | 2 | 2 (ตัวกันเวลา 55 นาทีนับจาก PHASE=train) | **2** |
| effective batch | 32 (4/GPU × 2 × accum 4) | 32 (8/GPU × 2 × accum 2) | 16 (8/GPU × 2 × accum 1) | **16** |
| optimizer steps (2 epoch) | 500 | 500 | 1,000 | **1,000** |
| learning rate | 1e-4 | 2e-4 cosine · warm-up 20 | 2e-4 · warm-up 20 · cosine ลงถึง 10% | **2e-4** |
| gpus | 2 (DDP) | 2 (DDP) | 2 (DDP ผ่าน `torchrun`) | **2** |
| token ต่อแถวที่ใช้ประเมิน | 320 | ~330 | ~425 | **~425** |
| ประเมินเวลา | 42.7 นาที (สมมติ 2,000 tok/s) | 15–20 นาที (2×4090) · 27–41 นาที (2×3090) | 2×4090 ≈ 35 นาทีรวมวัด · 2×3090 ตัวกันเวลาหยุดที่ราว 1.5 epoch | 2×4090 ≈ 27–33 นาที · 2×3090 อาจหยุดที่ราว 1.6–1.9 epoch |

## การตัดสิน

**method = LoRA (base bf16) · `lora_rank=16` (alpha 32 · dropout 0.05 · q/k/v/o/gate/up/down) · `epochs=2` · effective batch 16 (8 ต่อ GPU × 2 GPU × accum 1) · `lr=2e-4` (warm-up 20 step · cosine ลงถึง 10%) · `gpus=2` (DDP ผ่าน `run_train.sh`)**

## เหตุผล

1. **ขนาดโมเดลและ GPU memory:** โมเดล 4.02B พารามิเตอร์ใน bf16 ใช้ราว 8 GB ส่วน LoRA r16 บน 7 projection × 36 ชั้นมี 33.0M พารามิเตอร์ (0.8%) เก็บเป็น fp32 รวม grad และ AdamW ราว 0.5 GB เมื่อรวม activation (ใช้ gradient checkpointing) กับ logits (vocab 151,936 × ราว 450 token × 8 แถว เป็น fp32 ราว 2.2 GB) peak จะอยู่ราว 15–17 GB ต่อ GPU ซึ่งไม่ถึง 24 GB QLoRA ประหยัดได้อีกราว 5.5 GB แต่เราไม่ต้องการหน่วยความจำส่วนนั้น และต้อง dequantize ทุกชั้นทุก step จึงช้าลง 30–50% ในงบเวลาที่ตึงอยู่แล้ว อีกทั้ง adapter ที่เทรนบน NF4 จะถูกเสิร์ฟบน base bf16 ใน vLLM ซึ่งไม่ตรงกับตอนเทรน
2. **จำนวน token และเพดาน 60 นาที:** system prompt ต้องมีรายชื่อ 11 หมวดและ 27 เจตนา (ราว 1,250 ตัวอักษร หรือราว 300 token) เมื่อรวมข้อความลูกค้า (6–92 ตัวอักษร) และ JSON เป้าหมาย (reply ≤ 300 ตัวอักษร ราว 100 token) จะได้ราว 425 token ต่อแถว คิดเป็น 3.4M token ต่อ epoch หรือ 6.8M token สำหรับ 2 epoch ทั้ง Codex (320) และ Claude (330) ประเมินต่ำไปราว 30%
   - งานคำนวณรวมราว 6 × 4.0B × 6.8M ≈ 1.6×10^17 FLOP (รวม recompute ของ gradient checkpointing) แบ่งให้ 2 GPU
   - 2×4090: เทรนราว 20–27 นาที บวก validation 2 รอบราว 3–4 นาที และโหลดโมเดลราว 1–2 นาที รวมราว 27–33 นาที
   - 2×3090: ใช้ราว 40–55 นาที ตัวกันเวลา (55 นาทีนับจาก PHASE=train โดยกันเวลาไว้สำหรับ final val และ pack) จึงอาจหยุดที่ราว 1.6–1.9 epoch
   - 1 GPU ใช้เวลาเป็น 2 เท่า จึงต้องใช้ 2 GPU
   - เลือก `epochs=2` เพราะ M4c ต้องอ้าง train/val loss อย่างน้อย 2 epoch และ Bitext เป็นข้อความแบบแม่แบบที่อิ่มตัวใน 1–2 epoch
3. **effective batch 16 ไม่ใช่ 32:** เวลาเท่ากัน เพราะ micro-batch ต่อ GPU เป็น 8 เท่ากันทั้งสองแบบ ต่างกันแค่ all-reduce ของ gradient LoRA (33M × fp32 ≈ 132 MB) ที่เกิดทุก step ใช้ราว 30–70 ms เทียบกับ compute ราว 1.3–3 s ต่อ step จึงต่างไม่ถึง 5% แต่ batch 16 ได้ optimizer step 1,000 ครั้งแทน 500 จากจำนวน token เท่ากัน จึงเรียนรู้ได้มากกว่าต่อนาที ซึ่งสำคัญเมื่อรันอาจถูกตัดเวลาบน 3090 การใช้ batch 16 คู่กับ lr 2e-4 เป็นสูตรมาตรฐานของ QLoRA paper ส่วนหมวดที่เล็กที่สุดคือ CANCEL (ราว 283 แถว) และ SUBSCRIPTION (ราว 297 แถว) ถูกเห็น 2 รอบ ซึ่งพอสำหรับ category
4. **lr 2e-4 ไม่ใช่ 1e-4:** alpha/r = 2 อยู่แล้ว ถ้ารันถูกตัดก่อนครบ 1,000 step การใช้ 1e-4 เสี่ยงเทรนไม่พอ ส่วนความเสี่ยง overfitting คุมได้ด้วย cosine ที่ลดลงเหลือ 10% และการเลือก checkpoint จาก `val_metric` (macro_f1_category บน validation 200 แถวที่ตายตัว)

## ความเสี่ยงหลักและวิธีรับมือ

**ความเสี่ยงหลัก: throughput บน 2×3090 และ NCCL บนการ์ด GeForce (ไม่มี P2P)** อาจทำให้เทรนไม่ครบ 2 epoch หรือ DDP ค้าง

1. เช่า 2× RTX 4090 ตามที่ README แนะนำ (ค้นด้วย `gpu_name=RTX_4090`)
2. หลัง step 20 ให้ดูค่า `step X.XXs` ใน `~/hw/logs/train.log`
   - 2×4090 ควรได้ราว 1.2–1.7 s/step
   - ถ้าเกินราว 2.7 s/step แปลว่า 1,000 step ไม่ทันในเวลาราว 45 นาทีที่มี ให้ปล่อยให้ตัวกันเวลาหยุดเอง สคริปต์จะวัด val ครั้งสุดท้ายแล้ว pack adapter ที่ `val_metric` ดีที่สุด
   - ห้ามหยุดแล้วรันใหม่ เพราะเวลาช่วง `train` นับต่อจากเดิม
   - ถ้าหยุดก่อนครบ 2 epoch `val-log.csv` ยังมี 2 แถว (จบ epoch 1 และจุดที่หยุด) ให้ M4c อ้างได้
3. ถ้า DDP ค้างและ log ไม่ขึ้น `step 1` ภายในราว 2 นาที ให้หยุดแล้วรัน `NCCL_P2P_DISABLE=1 bash train/run_train.sh` (ตัวแปร env นี้ส่งต่อถึง torchrun) หรือ `NPROC=1 bash train/run_train.sh` ตาม README ตัวกันเวลายังนับจากเวลาเริ่มช่วงเดิม

**ความเสี่ยงรอง (Codex ยกมา):** ต้องสูงกว่า base ≥ 0.050 ถ้า base ได้ราว 0.93 ก็ต้องไปให้ถึง 0.98 ทางรับมือคือดู F1 ทีละหมวดบน validation ในช่วง `eval` โดยเฉพาะคู่ที่สับสนง่าย ได้แก่ CANCEL กับ ORDER/`cancel_order` · DELIVERY กับ SHIPPING · CONTACT กับ FEEDBACK และตรวจว่าทุกคำตอบเป็น JSON ที่ parse ได้

## ผู้ชนะ

ผู้ชนะ: Claude · ตรงกับคำตัดสินทุกค่ายกเว้น effective batch (LoRA bf16 · r16/alpha 32 · 2 epoch · lr 2e-4 cosine + warm-up 20 · 8 ต่อ GPU · 2 GPU) และความเสี่ยงที่ยก (throughput/NCCL บน 3090 · ตรวจ s/step ที่ step 20) ตรงกับจุดที่น่าจะพังจริง ส่วน batch 32 ไม่ได้ช่วยเรื่องเวลา จึงคงค่า 16 ตามสคริปต์

เปลี่ยนค่าในสคริปต์: ไม่ต้องเปลี่ยน
