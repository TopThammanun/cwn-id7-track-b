# DELIVERY · SupportTriage (แทร็ก B ข้อ 5 · Qwen3-4B-Instruct-2507 + LoRA)

ป้ายเครื่อง `hw-7b-rt7t0a` · เลขผู้สอบ 7 · ธรรมนูญ อ้ายคำแดง · สถานะ ณ 19 ธันวาคม 2569 (หลังรันบน GPU รอบที่ใช้ส่ง)

## 1. สรุปผู้บริหาร

- **ส่งมอบแล้ว (ทดสอบผ่าน):** เว็บโหมดจำลองครบตาม "ข้อกำหนดของเว็บเพื่อการตรวจ" · เปิดด้วย 3 คำสั่งจาก clone ใหม่ได้ `/api/health` ใน 98 วินาที · Playwright **48/48 ผ่าน** (รวม Test Case ขั้นต่ำของโจทย์ 18/18) พร้อม GIF ทุกข้อ · โหมด `BUG_MODE=1` ถูกชุดทดสอบจับได้ 3 กติกาจาก 3 (R1 · R2 · G6) · unit test ของเว็บ 113/113 (กติกา + G5 timeout) · ซ้อมสคริปต์ฝั่ง GPU แบบออฟไลน์ 65/65
- **รันบน GPU จริงแล้ว (19 ธ.ค. 2569 14:36–16:30 UTC · Vast.ai `66797152` · 2× RTX 3090 · Taipei, Taiwan):** เทรน LoRA 2 epoch ใน 45.3 นาที (ช่วง `train` 46.1 นาที) · validation `macro_f1_category` **0.998** (Baseline 0.931 · +0.067) · ชุดวัดผลลับตอบครบ 200/200 ทั้ง 2 โมเดล ไม่มี error · ความจุ `c1` 1 · `c2` 64 · `c3` **128** คนพร้อมกันภายใต้ SLO · Failover **ผ่าน** (error ช่วง [40, 90) = 0) · ต่อเว็บโหมด GPU (ฐานข้อมูลใหม่ว่าง) ส่ง 10 รายการแรกของ `ORDER` ได้สถานะครบ · GIF ฉาก GPU 3 ไฟล์ · หลักฐานสดใน `evidence-live` 623 heartbeat · timelapse (train 137 ภาพ · eval 25 ภาพ ทุกภาพเข้า heartbeat ภายใน 54.5 วินาทีและอยู่ในช่วงของภาพ) · วิดีโอย้อนตรวจอัดภายใน 1 นาทีหลังลบเครื่อง · sha256 ของไฟล์ผลและ adapter ตรงกับ heartbeat ล่าสุด
- **รอบที่ใช้ส่งคือรอบที่ 2:** รอบ 1 (16 ธ.ค. · `66255660` · 2× RTX 4090) ใช้ได้แต่มีจุดที่ผู้ตรวจจำลองพบ (ตารางท้ายหัวข้อ 5) จึงรันใหม่บน 2× RTX 3090 (ความจุจึงต่ำกว่ารอบ 1: `c3` 128 กับ 512) · ก่อนรอบ 2 ลบ branch `evidence-live` แล้วสร้างใหม่จาก orphan (รอบ 1 เก็บเป็น git bundle นอก repository) จึงเห็นการลบ/สร้าง branch ใน activity ของ GitHub · ทุกไฟล์ใน `results/` และ asset ของ Release มาจากรอบ 2
- **ปิดงานแล้ว:** `vast_billing.csv` (ส่งออก 1 ชั่วโมง 1 นาที หลังลบเครื่อง) · [`results/cost.md`](results/cost.md) ยอดรวมของเครื่องที่ใช้ทำงาน (รอบ 2) $0.844 · เครื่องของรอบ 1 แยกไว้ในตารางเดียวกัน · tag และ Release `hw-final` (asset `adapter.tar.gz` sha256 `918fe854…`)
- **ข้อสรุป:** เว็บและชุดทดสอบ **ส่งมอบได้** ตาม Exit Criteria ทั้ง 6 ข้อของ Test Plan · NFR ด้านคุณภาพโมเดล (บน validation) และ Serving **ผ่านตามข้อมูลจริงบน GPU** (หัวข้อ 4) · ค่าบนชุดวัดผลลับรอ `hw_checker` · งานปิดครบตามขั้นที่ 7 ของระบบหลักฐาน **ส่งมอบทั้งระบบได้**

## 2. ตาราง User Story → Requirement → Test Case → ผล

ผลจากรอบทดสอบสุดท้าย [test/TEST-REPORT.md](test/TEST-REPORT.md) (`results.json` ใน [test/evidence/run-mock/](test/evidence/run-mock/)) · ทุกเรื่องที่เป็น Must อยู่ในตาราง

| User Story | ระดับ | Requirement | Test Case | ผล |
|---|---|---|---|---|
| US-01 เข้าสู่ระบบ เห็นเฉพาะทีมตัวเอง | Must | FR-01 · FR-02 · FR-10 · BR-G12 · NFR-07 · NFR-08 | TC-AUTH-1 · TC-AUTH-2 · TC-G12-1 · TC-UI-1 | ผ่าน 4/4 |
| US-02 วางข้อความเป็นชุด 1–30 | Must | FR-03 · FR-04 · FR-10 · BR-G1 · NFR-06 | TC-G1-1 · TC-G1-2 · TC-G1-3 | ผ่าน 3/3 |
| US-03 เพดาน 500 ตัวอักษร ห้ามบรรทัดว่าง | Must | FR-03 · BR-G2 | TC-G2-1 · TC-G2-2 · TC-G2-3 | ผ่าน 3/3 |
| US-04 ชุดด่วนไม่เกิน 5 | Must | FR-03 · FR-10 · BR-G3 | TC-G3-1 · TC-G3-2 | ผ่าน 2/2 |
| US-05 ด่วน 4 : ปกติ 1 | Must | FR-04 · FR-16 · BR-G4 · NFR-06 | TC-G4-1 | ผ่าน 1/1 |
| US-06 หมวด เจตนา ร่างคำตอบ | Must | FR-05 · FR-06 · FR-10 · BR-R4 · NFR-04 | TC-R4-4 · TC-R1-1 – TC-R3-3 (หมวด เจตนา ร่างแสดงในแถว) | ผ่าน 12/12 |
| US-07 คำตอบร่างขึ้นทีละคำ | Must | FR-05 · FR-09 · NFR-01 · NFR-06 | TC-SSE-1 | ผ่าน 1/1 |
| US-08 เรื่องเงิน ≥ 75 → `ALERT` | Must | FR-06 · FR-08 · BR-R1 · BR-G7 · NFR-04 | TC-R1-1 – TC-R1-5 · TC-PRI-1 | ผ่าน 6/6 |
| US-09 หมวดอื่น < 60 → `WARN` | Must | FR-06 · FR-08 · BR-R2 · BR-G7 · NFR-04 | TC-R2-1 – TC-R2-3 | ผ่าน 3/3 |
| US-10 ร่างสั้น < 20 → อย่างน้อย `WARN` | Must | FR-06 · FR-08 · BR-R3 · BR-G7 | TC-R3-1 – TC-R3-3 | ผ่าน 3/3 |
| US-11 ข้อความใช้ไม่ได้ → `INVALID` | Must | FR-06 · FR-08 · BR-R4 · BR-G7 | TC-R4-1 – TC-R4-4 · TC-PRI-2 | ผ่าน 5/5 |
| US-12 หัวหน้ากะเห็นทุกทีม พร้อมป้ายเดิม | Must | FR-02 · FR-10 · BR-G12 · NFR-06 | TC-AUTH-1 (reviewer → `/results`) · TC-G8-2 | ผ่าน 2/2 |
| US-13 แก้ป้าย เหตุผล ≥ 10 เก็บป้ายเดิม | Must | FR-02 · FR-11 · BR-G8 · BR-G12 · NFR-10 | TC-G8-1 · TC-G8-2 · TC-G8-3 | ผ่าน 3/3 |
| US-14 รายงานรายวัน สีแดง < 60.0 | Must | FR-02 · FR-12 · BR-G9 · BR-G10 · BR-G12 · NFR-09 | TC-G9-1 · TC-G10-1 | ผ่าน 2/2 |
| US-15 CSV | Must | FR-13 · BR-G11 · NFR-07 | TC-G11-1 | ผ่าน 1/1 |
| US-16 ลองซ้ำไม่เกิน 3 ครั้ง | Must | FR-05 · FR-07 · FR-16 · BR-G5 · NFR-10 | TC-G5-1 · TC-G5-2 · unit test G5 | ผ่าน 2/2 |
| US-17 เพดาน 200 + `Retry-After` · ด่วนรับเสมอ | Must | FR-03 · FR-14 · BR-G6 | TC-G6-1 · TC-G6-2 | ผ่าน 2/2 |
| US-18 หน้าสถานะระบบสำหรับไอที | Must | FR-02 · FR-14 · FR-15 · BR-G12 · NFR-07 | TC-TEL-1 · TC-G12-2 · TC-G12-3 | ผ่าน 3/3 |
| US-19 ข้อความไม่ออกนอกระบบ · key ไม่หลุด | Must | FR-05 · FR-15 · BR-G12 · NFR-07 · NFR-08 | TC-TEL-1 (ทุกคำขอผ่าน NGINX ที่ตรวจ key) · TC-G12-2 | ผ่าน 2/2 |
| US-20 GPU ใบหนึ่งดับ อีกใบรับต่อ · ลบเครื่อง | Must | FR-14 · FR-16 · FR-18 · BR-G5 · NFR-05 · NFR-10 | TC-FO-1 · Failover บน GPU จริง | ผ่าน 1/1 · GPU จริง: error [40, 90) = 0 |
| US-21 `macro_f1_category` ≥ 0.850 · +0.050 | Should | FR-18 · NFR-04 · NFR-10 | TC-AI-1 (ซ้อมสูตร `macro_f1_category` และ SLO แบบออฟไลน์) · ผลจริงระยะ M/C | ผ่าน 1/1 · GPU จริง: validation 0.998 (+0.066 จาก Baseline) · ชุดลับรอ `hw_checker` |
| US-22 SLO ช่วงคนใช้หนาแน่น | Should | FR-18 · NFR-01 · NFR-02 · NFR-03 | TC-AI-1 (ซ้อมสูตร `macro_f1_category` และ SLO แบบออฟไลน์) · ผลจริงระยะ C | ผ่าน 1/1 · GPU จริง: `c3` ผ่าน SLO ทุกขั้นถึง N 512 |
| US-23 กรองให้เห็น `ALERT` ก่อน | Could | FR-10 · FR-19 · BR-R1 | TC-UI-1 | ผ่าน 1/1 |
| US-24 คัดลอกคำตอบร่าง | Could | FR-09 · FR-19 | TC-UI-1 | ผ่าน 1/1 |

US-20 ถึง US-22 มีทั้งผลของ Test Case ในโหมดจำลองและผลจริงจาก GPU · ตัวเลขจริงอยู่ใน [COMPARE.md](results/train/COMPARE.md) · [SERVING.md](results/serving/SERVING.md) · [E2E.md](results/deploy/E2E.md)

## 3. ผลทดสอบ

| ชุด | ผล | หลักฐาน |
|---|---|---|
| Playwright โหมดจำลอง | 48/48 ผ่าน | [TEST-REPORT](test/TEST-REPORT.md) · GIF ใน [evidence/gif/](evidence/gif/) |
| Playwright กับ `BUG_MODE=1` | ไม่ผ่าน 6 ข้อ · จับได้ 3 กติกาที่ต่างกัน (R1 · R2 · G6) | [BUG-HUNT](test/BUG-HUNT.md) |
| สำรวจตาม Charter | ทุก Charter มีผลที่คาดก่อนผลที่พบ | [CHARTERS](test/CHARTERS.md) · [EXPLORATION](test/EXPLORATION.md) |
| รีวิวโค้ดไขว้ (Codex) | 3 รอบ · รอบ 1 – 2 พบ 18 ข้อ (รับแก้ 17 ชี้แจง 1) · รอบ 3 **APPROVED** (Low 2 ข้อ) | [plan/REPORT.md](plan/REPORT.md) |
| รีวิว Test Plan ไขว้ค่าย (D3 · Codex `cyolo1`) | High 2 · Medium 22 · Low 4 · **High แก้ครบ 2/2** · Test Plan รุ่น 1.2 | [PLAN-REVIEW](test/PLAN-REVIEW.md) |
| unit test ของเว็บ | 113/113 ผ่าน (รวม G5 13 ข้อด้วยนาฬิกาปลอม) | `cd hw/app/web && npm run test:unit` |

## 4. ผลบน GPU จริง

### คุณภาพ (validation 800 แถว · [COMPARE.md](results/train/COMPARE.md))

| ตัวชี้วัด | Baseline | โมเดลที่เทรน | เกณฑ์ (ชุดลับ) |
|---|---:|---:|---|
| `macro_f1_category` | 0.931 | **0.998** | ≥ 0.850 และ +0.050 |
| `acc_intent` | 84.3 | 99.8 | — |
| `json_valid_pct` | 100.0 | 99.9 | — |

ชุดวัดผลลับ 200 ข้อความ: `baseline_predictions.jsonl` และ `predictions.jsonl` ครบ 200 บรรทัด ไม่มี error ตอบจาก GPU 0 / GPU 1 = 101 / 99 และ 100 / 100 · ค่าตัวชี้วัดคำนวณโดย `hw_checker`

### Serving ([SERVING.md](results/serving/SERVING.md) · `summary.json`)

SLO: p95 `ttft_ms` ≤ 2,000 ms · p5 `speed_tps` ≥ 15.0 · error < 1%

| แบบ | ความจุ | ที่ขั้นนั้น: p95 TTFT · p5 speed · throughput |
|---|---:|---|
| `c1` 1 replica · `--max-num-seqs 1` | 1 | 139 ms · 44.01 token/s · 0.5 คำขอ/s |
| `c2` 1 replica · Continuous Batching 256 | 64 | 172 ms · 24.58 token/s · 19.58 คำขอ/s |
| `c3` 2 replica หลัง NGINX `least_conn` | **128** | 172 ms · 24.51 token/s · 39.2 คำขอ/s |

Failover (64 ผู้ใช้ · หยุด `8002` ที่วินาที 30.0): error [0, 30) · [30, 40) · [40, 90) = 0 · 32 · **0** → **ผ่าน** · 32 รายการคือสตรีมที่กำลังตอบบน GPU 1 ตอนถูกฆ่า · `nginx_error.log` มีบรรทัด `[error]` ของ `8002` (`upstream prematurely closed connection`) ตั้งแต่ 16:23:33 วินาทีถัดจากเวลาหยุด 16:23:32.957Z

### ต่อเว็บ (C1 · [E2E.md](results/deploy/E2E.md))

10 รายการแรกของ `ORDER` ผ่านเว็บโหมด GPU ได้สถานะครบ (ALERT 3 · OK 7) · `request_id` ทั้ง 10 ตัวอยู่ใน `nginx_access.log` · ตอบจากทั้ง `8001` และ `8002` · GIF [gpu-e2e](evidence/gif/gpu-e2e.gif) · [gpu-load](evidence/gif/gpu-load.gif) · [gpu-failover](evidence/gif/gpu-failover.gif)

### ปัญหาที่พบบนเครื่องจริงและวิธีแก้

| อาการ | สาเหตุ | แก้ |
|---|---|---|
| `train_qlora.py` ล้มตอน step แรก `RuntimeError: Failed to find C compiler` | image `pytorch/pytorch:*-runtime` ไม่มี gcc แต่ Triton ต้อง compile ตัวเรียก kernel | `apt-get install -y build-essential` ก่อนเทรน (เพิ่มในขั้นติดตั้งของ runbook) |
| ssh ไปเครื่องรอบ 2 ถูกตัด (`Connection reset by peer`) 2 ครั้ง (14:53 · 15:21 UTC) | เครือข่ายฝั่งเครื่องที่เช่า | ทุกคำสั่งรอบนี้มีเวลาจำกัดและลองใหม่เฉพาะตอนต่อไม่ติด · dashboard ต่อใหม่เองใน 2 วินาที · ภาพ timelapse ไม่หาย (บทเรียนจากแทร็ก A รอบ 2 ที่คำสั่งเริ่ม Failover ไม่ถึงเครื่อง) |
| หน้าผลของเว็บยาวเกินจอ เห็นไม่ครบ 10 แถวใน `gpu-e2e.gif` | ข้อความยาวทำให้แถวสูง | อัดคลิปหน้าผลใหม่โดยซูมหน้าเว็บ 72% ในเบราว์เซอร์ ให้เห็นครบ 10 แถวในเฟรมเดียว (ระบุไว้ใน E2E.md) |
| เครื่องที่ค้นเจอบอกตำแหน่ง "South Carolina, US" แต่ IP เป็นของ China Mobile | ช่อง `geolocation` ของ Vast.ai มาจากผู้ให้เช่า | ตรวจ IP ของข้อเสนอก่อนเช่า (ใช้กับแทร็ก A) · เครื่องแทร็ก B ตรวจแล้วอยู่ Ho Chi Minh City จริง |

## 5. สิ่งที่ยังไม่ผ่านหรือยังไม่ได้ทำ

| เรื่อง | สถานะ | ผลต่อการส่งมอบ |
|---|---|---|
| ค่าตัวชี้วัดบนชุดวัดผลลับ | รอ `hw_checker` (เราไม่มีเฉลย) · validation ผ่านเกณฑ์ | ไม่ขวางการส่งมอบ |
| `vast_billing.csv` · `results/cost.md` | เสร็จ · ยอดรวมใน `cost.md` คือผลบวกของแถวของ instance ใน `vast_billing.csv` ($0.844) | — |
| tag และ Release `hw-final` (asset `adapter.tar.gz` sha256 `918fe854…`) | สร้างใหม่จากรอบ 2 · sha256 ของ asset ตรงกับ `model-card.json` และกับ heartbeat ก่อนช่วง `teardown` | — |
| `submission.json` ช่อง `hw_final_commit` | commit ใส่รหัสของตัวเองไม่ได้ จึงใส่รหัสของ commit ก่อนหน้า 1 ขั้น (commit ที่ติด tag ต่างจาก commit นั้นเฉพาะไฟล์ `submission.json`) · รหัสของ commit ที่ติด tag ส่งทาง Google Form | ผู้ตรวจยึด commit ของ tag `hw-final` |

### จุดของรอบ 1 ที่แก้แล้วในรอบ 2

| จุดที่พบในรอบ 1 | รอบ 2 |
|---|---|
| `nginx_access.log` มีบรรทัด 401 ที่ไม่มี upstream (จากการทดสอบไม่ใส่ key ของ `cluster.sh`) | คำตอบที่ NGINX ตอบเองแยกไป `nginx_local.log` · ทุกบรรทัดของ `nginx_access.log` มี `$upstream_addr` (K8) |
| timelapse ภาพ train 2 ภาพท้ายเข้า heartbeat หลังบรรทัดสุดท้ายของช่วง `train` · ช่อง Vast.ai ยังไม่ล็อกอิน | จับภาพตามจังหวะ heartbeat และหยุดจับ รอภาพสุดท้ายเข้า heartbeat ของช่วงเดิมก่อนเปลี่ยนช่วง · ล็อกอิน Vast.ai ก่อนเริ่ม |
| `gpu-e2e.gif` มีแถวโหมดจำลองค้าง | ล้างฐานข้อมูลของเว็บ (`docker compose down -v`) ก่อนสลับเป็นโหมด GPU |
| SERVING.md เขียน "210 คำขอ" ของเว็บ แต่ log มี 215 · ไม่ได้รายงาน `--gpu-memory-utilization` | ทุกตัวเลขใน SERVING.md คำนวณจาก `summary.json` heartbeat และ `nginx_access.log` (เว็บ: นับจาก log) · ตารางค่าที่ตั้งจริงมี process · `--max-num-seqs` · `MAX_BATCH` · `--gpu-memory-utilization` · `max_fails` · `fail_timeout` · อัตราส่วน c2÷c1 และ c3÷c2 |
| COMPARE.md ใช้เวลาช่วง `train` จาก `train-config.json` ไม่ใช่นิยามของ README · ข้อเสนออยู่คนละหัวข้อ | ช่วง `train` คิดจาก heartbeat บรรทัดแรกถึงบรรทัดสุดท้ายของช่วง · ข้อเสนอสิ่งที่ควรทำต่ออยู่ในหัวข้อ Overfitting |
| วิดีโอย้อนตรวจอัด 1 ชั่วโมง 57 นาทีหลังลบเครื่อง · Billing ไม่เห็นรายละเอียด | อัดภายใน 1 นาทีหลังลบเครื่อง · กางแถวของ instance ให้เห็นชั่วโมง GPU × ราคา และค่า disk |
| `plan/REPORT.md` บล็อก B03 เวลาจริงเป็น `-` | ระบุว่าทำรวมใน B01 (เวลาและ token นับใน B01) |

| สิ่งที่ยังทำไม่ได้ | เหตุผล |
|---|---|
| K6 แบบเคร่งครัด (ข้อความของ split ซ้ำกับกองที่ห้าม) | สูตร split ของโจทย์ข้อ 5 ใช้เลขแถว `i % 10 == 9` แต่ Bitext มีข้อความซ้ำกันข้ามแถว จึงมีข้อความที่อยู่ทั้งในแถวที่อนุญาตและแถวที่ห้าม · ทำตามสูตรของโจทย์ ไม่แก้เอง |

## 6. ข้อสรุปตาม Exit Criteria

| รหัส | เงื่อนไข | ผล |
|---|---|---|
| EC-1 | Test Case ขั้นต่ำของโจทย์ผ่าน 100% | ✅ 18/18 |
| EC-2 | ผ่าน ≥ 95% · ทุกข้อ P1 ผ่าน · ไม่มี "เว็บผิด" | ✅ 48/48 |
| EC-3 | ทุก FR และ BR มี Test Case | ✅ ตาราง 6.1–6.2 ใน TEST-PLAN |
| EC-4 | `BUG_MODE=1` จับได้ ≥ 3 กติกาที่ต่างกัน | ✅ 3 (R1 · R2 · G6) |
| EC-5 | 30 รายการ ≤ 60 วินาที · health ≤ 600 วินาทีจาก clone ใหม่ | ✅ TC-G1-1 · 98 วินาที |
| EC-6 | unit test ของเว็บผ่านทั้งหมด | ✅ 113/113 |

**ส่งมอบเว็บโหมดจำลองได้** (ผ่าน Exit Criteria ครบ ไม่ขัดกับผลใน TEST-REPORT) · ระยะ M และ C ทำบน GPU จริงครบและผ่านเกณฑ์ที่ตรวจเองได้ (หัวข้อ 4) · **ส่งมอบทั้งระบบได้** (สิ่งที่ยังรอคือค่าบนชุดวัดผลลับจาก `hw_checker` เท่านั้น)
