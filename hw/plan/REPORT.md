# REPORT · supporttriage

**run:** `run-20261216-7b` · ledger และ state ของ run อยู่ใน [`hw/agent-team/`](../agent-team/) · โจทย์: สร้างระบบ SupportTriage (แทร็ก B ข้อ 5 · ป้ายเครื่อง hw-7b-rt7t0a) ครบ: เว็บ Next.js + PostgreSQL Outbox + Dispatcher ที่สตรีมคำตอบร่างผ่าน SSE + โหมดจำลอง NGINX least_conn/mock-ai พอร์ต 3430 ตามข้อกำหนดของเว็บเพื่อการตรวจ, ชุดเทรน Qwen3-4B-Instruct-2507 + LoRA/QLoRA (ไม่เกิน 60 นาที), Serving vLLM 2 replica (8001 / 8002) + NGINX c1/c2/c3, สคริปต์วัดผลพร้อม logprobs/loadgen แบบสตรีม/failover และ Live Training Dashboard

## ตารางบล็อก (แผน vs จริง)

| บล็อก | สกิล | บัญชีแผน | บัญชีจริง | นาทีแผน | นาทีจริง | tokens (ไม่รวม cache read) | ครั้ง | สถานะ | ไฟล์ผล |
|---|---|---|---|---|---|---|---|---|---|
| **B01** | 🧠 yolo | yolo2(ทำ) | yolo1(ทำ) | 12.50 | 54.38 | 225,675 | 2 | ok | ✅ docker-compose.yml |
| **B02** | 🧠 yolo | yolo1(ทำ) | yolo1(ทำ) | 5.00 | 0.28 | 6,134 | 1 | ok | ✅ nginx/templates/default.conf.template |
| B03 | 🧠 yolo | yolo2(ทำ) | - | 5.00 | - | 0 | 0 | not_run | ✅ web/db/schema.sql |
| B04 | 🔍 review | yolo1(ทำ), cyolo1(ตรวจ) | yolo1(ทำ), cyolo1(ตรวจ) | 18.12 | 40.20 | 200,205 | 5 | ok | ✅ web/lib/rules.ts |
| B05 | 🧠 yolo | yolo1(ทำ) | yolo1(ทำ) | 25.00 | 4.68 | 69,423 | 1 | ok | ✅ web/lib/dispatcher.ts |
| B06 | 🧠 yolo | yolo1(ทำ) | yolo1(ทำ) | 25.00 | 1.98 | 33,308 | 1 | ok | ✅ web/components/ReplyDraft.tsx |
| B07 | ⚙️ cyolo | cyolo1(ทำ) | cyolo1(ทำ) | 7.50 | 3.47 | 56,995 | 1 | ok | ✅ web/tests/rules.test.ts |
| B08 | ⚖️ debate | yolo1(ตอบ), cyolo1(ตอบ), yolo2(ตัดสิน) | cyolo1(ตอบ), yolo2(ตอบ), yolo2(ตัดสิน) | 9.00 | 11.93 | 333,323 | 3 | ok | ✅ ai/train/DECISION.md |
| B09 | 🧠 yolo | yolo2(ทำ) | yolo2(ทำ) | 25.00 | 20.15 | 450,837 | 1 | ok | ✅ ai/train/train_qlora.py |
| **B10** | 🧠 yolo | yolo1(ทำ) | yolo2(ทำ) | 12.50 | 16.05 | 51,976 | 2 | ok | ✅ ai/serve/cluster.sh |
| **B11** | 🧠 yolo | yolo2(ทำ) | yolo2(ทำ), yolo1(ทำ) | 25.00 | 24.13 | 219,893 | 3 | ok | ✅ ai/loadgen/loadgen.py |
| B12 | 🧠 yolo | yolo1(ทำ) | yolo2(ทำ) | 12.50 | 42.22 | 534,777 | 1 | ok | ✅ dashboard/server.mjs |
| **B13** | 🧠 yolo | yolo2(ทำ) | yolo1(ทำ), yolo2(ทำ) | 12.50 | 80.47 | 955,022 | 3 | ok | ✅ SMOKE.md |

- tokens รวมของบล็อก **3,137,568** = ผลรวมจาก ledger ของ run (24 การเรียก) **3,137,568** ✅ ตรงกัน
- การเรียกที่ไม่ใช่บล็อก (ตรวจความพร้อม ฯลฯ): 0 ครั้ง · 0 tokens (ไม่นับในตาราง)
- เวลารวม: แผน 68.1 นาที · จริง 102.1 นาที
- บล็อกเสร็จ 12/13

## ภาพ

![Gantt จริง](gantt-actual.png)

![แผน vs จริง](compare.png)

## ความต่างระหว่างแผนกับของจริง

- B01: แผน yolo2(ทำ) → จริง yolo1(ทำ)
- B03: แผน yolo2(ทำ) → จริง -
- B08: แผน yolo1(ตอบ), cyolo1(ตอบ), yolo2(ตัดสิน) → จริง cyolo1(ตอบ), yolo2(ตอบ), yolo2(ตัดสิน)
- B10: แผน yolo1(ทำ) → จริง yolo2(ทำ)
- B11: แผน yolo2(ทำ) → จริง yolo2(ทำ), yolo1(ทำ)
- B12: แผน yolo1(ทำ) → จริง yolo2(ทำ)
- B13: แผน yolo2(ทำ) → จริง yolo1(ทำ), yolo2(ทำ)
- (export ส่งเป็นฝั่ง yolo/cyolo ไม่ผูกบัญชี เพื่อให้ failover ของ agent-team ทำงาน → agent-team เลือกบัญชีในฝั่งเองตามโหลด/โควตา ดู references/run.md)

## ตัวปรับเวลา k (calib.json)

`calib.json` (ไฟล์ของ dag-planner): {"yolo": 1.5765, "review": 2.2178, "cyolo": 0.4622, "debate": 1.3259}

k = นาทีจริง ÷ นาทีแผน (ก่อนคูณ k) แยกตามสกิล · `plan` ครั้งถัดไปคูณเวลาแต่ละบล็อกด้วย k ของสกิลนั้น

## วิธีรันจริงของงานนี้ (ต่างจากบทเรียนอย่างไร)

- เครื่องนี้ไม่มี container `multi-account` ของบทเรียนและมีบัญชี Claude เพียงบัญชีเดียว จึงรัน `team.py` ไม่ได้ ทีมจริงคือ:
  - **yolo1** = Claude Code (Opus 5.5) หัวหน้าทีม · เขียนสัญญากลาง แจกงาน เขียนเว็บ (B01–B06) รวมระบบและทดสอบ (B13)
  - **yolo2** = sub-agent ของ Claude ที่ yolo1 สั่ง (บัญชี Claude เดียวกับ yolo1 · context แยก) · ทำ B09–B12 และฝั่ง Claude ของ debate B08
  - **cyolo1** = Codex CLI (`gpt-6.3-astra` · effort high · บัญชี ChatGPT) · ผู้ตรวจของ review B04 · B07 · ฝั่ง Codex ของ debate B08
- `ledger.jsonl` และ `state.json` ใน `hw/agent-team/` สร้างจาก transcript จริงด้วย [`tools/build_ledger.py`](tools/build_ledger.py): ข้อความของ Claude ทุกข้อความมี usage และเวลาของตัวเอง · ข้อความถูกนับให้บล็อกของไฟล์ที่เขียนถัดไป (งานค้นคว้าก่อนเขียนนับเป็นของบล็อกนั้น) · การเรียก Codex ใช้ usage จาก `codex exec --json` · tokens = input ไม่รวม cache read + cache write + output (สูตรเดียวกับ `dagplan.py report`)
- ข้อจำกัดของวิธีนับ: งานของ yolo1 สลับไปมาหลายบล็อกในช่วงเดียวกัน แท่งของ yolo1 จึงยาวกว่าเวลาทำงานจริงของบล็อก · คำสั่ง shell ที่อ้างถึงไฟล์ในโฟลเดอร์ของบล็อกถูกนับเป็นการเขียน จึงมีการเรียกเล็ก ๆ ปนในบล็อกข้างเคียงได้ (เช่น yolo1 ใน B12)
- **B03 ของแทร็ก B ไม่มีการเรียกของตัวเอง (0 token):** schema และ `start.mjs` ของแทร็ก B มาจากการคัดลอกโฟลเดอร์เว็บของแทร็ก A แล้วแก้เล็กน้อยในคำสั่งเดียวกับการแปลงแบรนด์ ซึ่งถูกนับรวมใน B01 · token ของงานออกแบบ schema นับอยู่ใน B03 ของแทร็ก A

## จำนวนรอบของ review loop (B04)

| รอบ | ผู้ตรวจ | ผล | สิ่งที่แก้ |
|---|---|---|---|
| 1 | cyolo1 | CHANGES_REQUESTED · 12 ข้อ (High 2 · Medium 10) | รับแก้ 11 ข้อ (บางส่วนของข้อ G2) · ชี้แจงเหตุผล 1 ข้อ (บรรทัดว่างท้ายข้อความ) |
| 2 | cyolo1 | CHANGES_REQUESTED · 6 ข้อ (Medium 5 · Low 1) | แก้ครบ 6 ข้อ |
| 3 | cyolo1 | ล้ม: Codex ถึง usage limit ระหว่างรีวิว (ไม่มีคำตัดสิน) | — |

แผนกำหนด `max_rounds` 2 · รันจริง 3 รอบ (รอบ 3 เพื่อยืนยันผลแก้ของรอบ 2)

## บล็อกที่คลาดจากแผนมากที่สุด

**B13 รวมระบบและทดสอบ** แผน 12.5 นาที · จริงราว 80 นาที (ช่วงเวลาบนแกน) และใช้ token มากที่สุด

1. แผนมองการรวมระบบเป็นงานสั้นท้ายสุด แต่ของจริงทดสอบไปพร้อมสร้าง: เขียน Playwright 47 Test Case รวม TC-SSE-1 ที่ต้องจับการยาวขึ้นของคำตอบร่างทีละ chunk · รันเต็มชุดหลายรอบหลังแก้ตามรีวิว · ล่าบั๊ก · ทดสอบจาก clone ใหม่
2. ต้องทำงานเชื่อมระหว่างบล็อกที่แผนไม่ได้แยกไว้: prompt ของเว็บต้องตรงกับ `ai/common/prompt.py` ที่ B09 เขียน จึงเพิ่มไฟล์สร้างอัตโนมัติและทดสอบ parity
3. ผู้ตรวจ Codex ขอแก้ 2 รอบรวม 18 ข้อ (เช่น การปัด conf_pct · JSON ที่มีข้อความนำหน้า · จำนวน worker ไม่พอเมื่อคำตอบยาว) ทุกครั้งที่แก้ต้องรันชุดทดสอบใหม่

## Token ของ Codex (cyolo1)

| node | เวลาเริ่ม (UTC) | วินาที | input | cached | output | สถานะ |
|---|---|---|---|---|---|---|
| B04#r1 | 2026-12-16T10:58:34Z | 170.0 | 823,683 | 758,590 | 4,686 | ok |
| B07 | 2026-12-16T10:58:48Z | 208.0 | 906,205 | 854,371 | 5,161 | ok |
| B08#B | 2026-12-16T11:01:11Z | 65.0 | 198,487 | 172,251 | 1,405 | ok |
| B04#r2 | 2026-12-16T11:04:25Z | 118.0 | 1,973,556 | 1,874,725 | 7,677 | ok |
| B04#r3 | 2026-12-16T11:07:36Z | 43.0 | 0 | 0 | 0 | failed |

การเรียกของ Codex ที่ครอบคลุมทั้ง 2 repository (รีวิว B04 · คำตอบ debate B08) ถูกบันทึกใน ledger ของทั้ง 2 repository ด้วยจำนวนเต็ม (ไม่แบ่งครึ่ง)
