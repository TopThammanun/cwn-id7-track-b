# System Design Document · ข้อ 5 SupportTriage (แทร็ก B)

> **ระบบ:** SupportTriage — เว็บ Next.js + PostgreSQL บนเครื่องเรา · Dispatcher เรียก vLLM (`Qwen/Qwen3-4B-Instruct-2507` + LoRA `triage`) 2 GPU หลัง NGINX บนเครื่องที่เช่า · คำตอบร่างสตรีมถึงเบราว์เซอร์ด้วย SSE
> **ค่าประจำข้อ:** เลขผู้สอบ `7` · ป้ายเครื่อง `hw-7b-rt7t0a` · `nonce = rt7t0axiapsj` · `SEED = 2785623519` · พอร์ต upstream `8001` (GPU 0) · `8002` (GPU 1)
> **อ้างอิง:** [REQUIREMENTS.md](REQUIREMENTS.md) · [USER-STORIES.md](USER-STORIES.md) · [TEST-DATA.md](TEST-DATA.md) · โจทย์กลาง `05_Final_Homework/README.md` · โจทย์ `05_Final_Homework/problems/05_supporttriage.md`

---

## 1. ภาพรวมระบบ

ระบบมี 2 ฝั่งที่คุยกันด้วย HTTP โดยตรง **ไม่มีโบรกเกอร์ข้อความ** · คิวงานคือตาราง `items` ใน PostgreSQL (Outbox) · เครื่องที่เช่าเรียกกลับมาหาเครื่องเราไม่ได้ Dispatcher จึงเป็นฝ่ายเรียก NGINX เสมอ · กติกาสถานะคิดที่เว็บเท่านั้น ฝั่ง GPU ส่งกลับแค่ข้อความที่โมเดลตอบและ `logprobs`

| ส่วน | อยู่ที่ | เทคโนโลยี | หน้าที่ |
|---|---|---|---|
| `web` | เครื่องเรา พอร์ต **3430** | Next.js 15 App Router + TypeScript · `pg` (ไม่ใช้ ORM) · `output: 'standalone'` | หน้าเว็บทั้งหมด · ตรวจสิทธิ์และขนาดชุด · คิดสถานะ (`lib/rules.ts`) · SSE คำตอบร่าง · รายงาน · `/telemetry` |
| Dispatcher | ใน Node process เดียวกับ `web` (เริ่มจาก `instrumentation.ts` · `register()` เมื่อ `NEXT_RUNTIME === 'nodejs'`) | async worker `DISPATCH_CONCURRENCY` ตัว (ค่าเริ่ม **32** ทั้งใน `lib/dispatcher.ts` · `docker-compose.yml` · `.env.example`) · pool ของ `pg` 40 connection (`lib/db.ts`) | หยิบงานตาม G4 · เรียก NGINX แบบสตรีม · ลองซ้ำ G5 · บันทึกผล · ส่งร่างเข้า event bus |
| `db` | เครื่องเรา | `postgres:16-alpine` | บัญชี · session · ชุด · รายการ (Outbox) · ประวัติแก้ผล · สถานะ Dispatcher · สถิติ upstream |
| `nginx` | โหมดจำลอง: container `nginx:1.27-alpine` บนเครื่องเรา (template `hw/app/nginx/templates/default.conf.template`) · โหมด GPU: เครื่องที่เช่า (`hw/app/ai/serve/nginx*.conf`) | NGINX พอร์ต **8080** | ตรวจ `Authorization: Bearer` · `least_conn` + `zone` · `proxy_buffering off` · Passive Failover · แนบ `X-Request-Id` · `X-Upstream` · ล็อก `hw` |
| `mock-ai-0` · `mock-ai-1` | container ที่ใช้ `network_mode: "service:nginx"` | Node HTTP server แบบ OpenAI-compatible | ฟังที่ `127.0.0.1:8001` และ `127.0.0.1:8002` (ที่อยู่เดียวกับฝั่ง GPU) · ตอบจากส่วนนำ `[[CATEGORY:conf_pct:reply_len]]` |
| vLLM × 2 | เครื่องที่เช่า | vLLM OpenAI server 1 replica ต่อ GPU | GPU 0 `127.0.0.1:8001` (`CUDA_VISIBLE_DEVICES=0`) · GPU 1 `127.0.0.1:8002` (`CUDA_VISIBLE_DEVICES=1`) · เสิร์ฟทั้ง base และ LoRA `triage` |

### 1.1 โครงไฟล์ของแอป (`hw/app/`)

```text
hw/app/
├── docker-compose.yml        services: web · db · nginx · mock-ai-0 · mock-ai-1
├── .env.example              ค่าโหมดจำลอง (ส่วนที่ 1 ของหัวข้อ 10)
├── web/
│   ├── start.mjs             ใช้ db/schema.sql (idempotent) → seed 4 บัญชี (scrypt) → เริ่ม server.js
│   ├── db/schema.sql
│   ├── instrumentation.ts    เริ่ม Dispatcher ใน process เดียวกับเว็บ
│   ├── lib/rules.ts          กติกา R1–R4 · G7 · G1 · G2 (splitLines) · G3 · G6 · G8 · BUG_MODE (แหล่งเดียว)
│   ├── lib/dispatcher.ts     picker (G4) · worker (G5) · คืน PROCESSING เป็น QUEUED ตอนเริ่ม · ร่างล่าสุดต่อรายการ
│   ├── lib/ai.ts             client สตรีมไป NGINX · ถอดร่าง reply · ตัวแปลงคำตอบ (parseAnswer)
│   ├── lib/prompt.ts         SYSTEM_PROMPT ที่สร้างจาก ai/common/prompt.py (ตรวจความตรงด้วย ai/tests/test_prompt_parity.py)
│   ├── lib/telemetry.ts      upstream_stats จาก X-Upstream · กติกา up/down
│   ├── lib/bus.ts            event bus ใน process (globalThis) · เลข generation ของ reset
│   ├── app/api/batches/route.ts          POST ส่งชุด (G1 · G2 · G3 · G6)
│   ├── app/api/items/[id]/stream/route.ts SSE คำตอบร่าง (event ชื่อ snapshot · attempt · draft · done · ping)
│   └── app/(pages)           /login /submit /results /items/[id] /report /telemetry
├── nginx/templates/          default.conf.template ของโหมดจำลอง (image nginx แทนค่า ${AI_API_KEY} จาก env ตอนเริ่ม container)
├── mock-ai/                  ตัวประมวลผลจำลอง (สตรีม SSE แบบ OpenAI)
├── logs/                     nginx_access.log · nginx_error.log ของโหมดจำลอง (mount ไป /var/log/hw ใน container)
├── dashboard/                Live Training Dashboard (server.mjs · --demo ใช้ข้อมูลสาธิต)
└── ai/                       common/ (prompt · parse · rules) · train/ · serve/ (cluster.sh · nginx*.conf) · eval/ · loadgen/ (รันบนเครื่องที่เช่า) · tests/ (python -m pytest ซ้อมแบบออฟไลน์)
```

---

## 2. Architecture Diagram (Mermaid 1/4)

```mermaid
flowchart LR
    subgraph LOCAL["เครื่องเรา · docker compose"]
        B["เบราว์เซอร์ · staff1 staff2 reviewer1 admin1"]
        subgraph WEBSVC["service web · Node.js process เดียว · พอร์ต 3430"]
            W["Next.js 15 · หน้าเว็บ + API + lib/rules.ts"]
            D["Dispatcher 32 workers · picker G4 · ลอง 3 ครั้ง G5"]
            BUS["event bus ใน process · globalThis"]
        end
        PG[("service db · PostgreSQL 16 · items เป็น Outbox")]
    end
    subgraph MOCK["โหมดจำลอง AI_MODE=mock · compose เดียวกัน"]
        MN["service nginx :8080 · template · Bearer key · least_conn + zone · proxy_buffering off"]
        M0["mock-ai-0 · 127.0.0.1:8001"]
        M1["mock-ai-1 · 127.0.0.1:8002"]
    end
    subgraph GPU["เครื่องที่เช่า 1 โหนด × 2 GPU · AI_MODE=gpu"]
        GN["NGINX :8080 · ตรวจ Bearer key · least_conn · max_fails=1 fail_timeout=30s"]
        V0["vLLM GPU 0 · 127.0.0.1:8001 · base + LoRA triage"]
        V1["vLLM GPU 1 · 127.0.0.1:8002 · base + LoRA triage"]
    end
    B -->|"HTTP + cookie hw_session"| W
    W -->|"SSE /api/items/ID/stream"| B
    W <-->|"SQL"| PG
    D <-->|"picker dispatcher_state FOR UPDATE + SKIP LOCKED"| PG
    D -->|"attempt · draft reply + ttftMs · done"| BUS
    BUS -->|"subscribe ตาม item id"| W
    D -->|"POST /v1/chat/completions stream"| MN
    D -->|"POST /v1/chat/completions + Bearer key"| GN
    MN -->|"least_conn"| M0
    MN -->|"least_conn"| M1
    GN -->|"least_conn"| V0
    GN -->|"least_conn"| V1
```

- Dispatcher เรียก `AI_BASE_URL` ที่ตั้งใน `.env` เพียงที่เดียว · โหมดจำลองชี้ `http://nginx:8080` · โหมด GPU ชี้ที่อยู่สาธารณะของพอร์ต 8080 บนเครื่องที่เช่า (เปลี่ยนทุกครั้งที่เช่า)
- `mock-ai-*` ใช้ `network_mode: "service:nginx"` (network namespace ของ `nginx`) จึงอยู่ที่ `127.0.0.1:8001` และ `127.0.0.1:8002` เหมือนฝั่ง GPU ทุกตัวอักษร · ค่า `X-Upstream` ที่หน้า `/telemetry` จึงเหมือนกันทั้ง 2 โหมด · ไฟล์ NGINX แยกกัน: โหมดจำลองใช้ template ใน `hw/app/nginx/templates/` · โหมด GPU ใช้ `hw/app/ai/serve/nginx*.conf` (หัวข้อ 12)
- ผลข้างเคียงของ `network_mode`: เมื่อ restart หรือ recreate `nginx` ต้อง recreate mock ทั้งคู่ด้วย (`docker compose up -d --force-recreate nginx mock-ai-0 mock-ai-1`) เพราะ namespace เดิมหายไป

---

## 3. Entity-Relationship Diagram (Mermaid 2/4)

ตารางทั้งหมดอยู่ใน `web/db/schema.sql` (สร้างแบบ `CREATE TABLE IF NOT EXISTS` รันซ้ำได้) · แทร็ก B ไม่ใช้ตาราง `item_blobs` (มีเฉพาะแทร็ก A)

```mermaid
erDiagram
    USERS ||--o{ SESSIONS : "has"
    USERS ||--o{ BATCHES : "submits"
    BATCHES ||--|{ ITEMS : "contains"
    ITEMS ||--o{ OVERRIDES : "history"
    USERS ||--o{ OVERRIDES : "made by"

    USERS {
        int id PK
        text username UK
        text password_hash "scrypt"
        text role "staff, reviewer, admin"
        text unit "U1, U2 or null"
    }
    SESSIONS {
        text token PK "random 32 bytes"
        int user_id FK
        timestamptz created_at
    }
    BATCHES {
        bigint id PK
        int user_id FK
        text unit
        boolean urgent
        int item_count "1 to 30"
        timestamptz created_at
    }
    ITEMS {
        bigserial id PK "acceptance order"
        bigint batch_id FK
        text unit
        boolean urgent
        text item_name
        int position "data-item, line number from 1"
        text filename "null in track B"
        text content_text "message line as submitted"
        text status "QUEUED to ERROR"
        text original_status "first final status"
        bigint seq "first pick number"
        int attempts "0 to 3"
        text upstream "X-Upstream as received"
        text request_id "X-Request-Id"
        jsonb raw "text, logprobs, completion_tokens"
        jsonb answer "category, intent, conf_pct, reply_len"
        text reasons "rules that set the status"
        text error
        text reply "draft reply text"
        int ttft_ms
        timestamptz received_at
        date submit_date "Asia Bangkok calendar day"
        timestamptz picked_at
        timestamptz finished_at
        boolean overridden
    }
    OVERRIDES {
        bigint id PK
        bigint item_id FK
        text from_status
        text to_status
        text reason "10 code points or more"
        int user_id FK
        text username
        timestamptz created_at
    }
    DISPATCHER_STATE {
        int id PK "always 1"
        boolean paused
        bigint seq_counter
        int urgent_streak
    }
    UPSTREAM_STATS {
        text upstream PK "127.0.0.1:8001 or 8002"
        bigint resp_count
        timestamptz last_resp_at "last HTTP answer"
        timestamptz last_ok_at
        timestamptz last_fail_at
        text last_result "ok or fail"
    }
```

| ตาราง | หมายเหตุการใช้งาน |
|---|---|
| `items` | **Outbox** = แถว `status = 'QUEUED'` · `id` (bigserial) คือลำดับที่รับ ใช้เรียง FIFO · `position` = ลำดับบรรทัดในชุด (เริ่ม 1) · `item_name` = เลขเดียวกันเป็นข้อความ ใช้เป็น `data-item` · `content_text` เก็บบรรทัดหลังตัดช่องว่างหัวท้ายรวมส่วนนำ (ถ้ามี) · `seq` ตั้งเฉพาะตอนหยิบครั้งแรก (`seq IS NULL`) · `attempts` เก็บก่อนเรียกแต่ละครั้ง · `reasons` = กติกาที่ทำให้ได้สถานะนั้น · `status` เปลี่ยนได้ด้วยการแก้ผล `original_status` ไม่เปลี่ยน · `received_at` = `clock_timestamp()` · `submit_date = (now() AT TIME ZONE 'Asia/Bangkok')::date` เป็นค่า DEFAULT ตอน INSERT · ดัชนี `(urgent, id) WHERE status = 'QUEUED'` · `(urgent) WHERE status IN ('QUEUED','PROCESSING')` · `(unit, id DESC)` · `(submit_date, unit)` |
| `overrides` | append-only (ไม่มี UPDATE/DELETE) เก็บป้ายก่อนแก้ ป้ายใหม่ เหตุผล (หลังตัดช่องว่าง) ผู้แก้ เวลา |
| `dispatcher_state` | 1 แถว (`id = 1`) · ใช้ `SELECT … FOR UPDATE` เป็นจุดล็อกของ picker และ reset · เก็บ `paused` · `seq_counter` · `urgent_streak` |
| `upstream_stats` | 1 แถวต่อ upstream · อัปเดตจาก `X-Upstream` ของทุกครั้งที่ลอง · `resp_count` = จำนวนคำตอบ HTTP (ไม่นับ 502/504) · `last_resp_at` = เวลาคำตอบ HTTP ล่าสุด · `last_ok_at` = เวลาคำตอบ `200` ล่าสุด · `last_result` ∈ `ok` `fail` · ใช้คิด `data-state` และ `data-count` (หัวข้อ 7.6) |
| `sessions` | token สุ่ม 32 ไบต์ใน cookie `hw_session` (HttpOnly · SameSite=Lax) |

---

## 4. Sequence Diagram ของ 1 ชุด รวมการสตรีมและการลองซ้ำ (Mermaid 3/4)

```mermaid
sequenceDiagram
    actor S as เจ้าหน้าที่ staff1
    participant W as เว็บ Next.js :3430
    participant DB as PostgreSQL items
    participant D as Dispatcher worker
    participant BUS as event bus
    participant N as NGINX :8080
    participant AI as mock-ai หรือ vLLM
    S->>W: POST /api/batches text + urgent
    W->>W: ตรวจสิทธิ์ G12 แล้วตรวจ G1 G2 G3
    W->>DB: BEGIN · pg_advisory_xact_lock(42) · นับ P ตาม G6
    alt ผ่านทุกข้อ
        W->>DB: INSERT batches + items สถานะ QUEUED แล้ว COMMIT
        W-->>S: 201 Created
    else ผิด G1 G2 G3
        W-->>S: 400 แสดงใน submit-error
    else ชุดปกติและ P + n เกิน 200
        W->>DB: ROLLBACK
        W-->>S: 429 + Retry-After
    end
    S->>W: เปิด /items/ID แล้วต่อ GET /api/items/ID/stream
    W-->>S: event snapshot · status reply ttftMs
    D->>DB: picker tx · FOR UPDATE dispatcher_state · SKIP LOCKED
    DB-->>D: รายการเป็น PROCESSING · seq ใหม่เฉพาะการหยิบครั้งแรก
    loop ครั้งที่ k = attempts+1 ถึง 3 หยุดเมื่อสำเร็จ
        D->>DB: attempts = k ก่อนเรียก
        D->>BUS: attempt k
        BUS-->>W: event attempt
        W-->>S: event attempt · ล้างร่างเดิม
        D->>N: POST /v1/chat/completions · Bearer key · X-Attempt k
        N->>AI: least_conn เลือก 8001 หรือ 8002
        alt HTTP 200 จบด้วย DONE และเป็น JSON object เดียว
            AI-->>N: SSE chunk ทีละส่วน
            N-->>D: chunk + X-Request-Id + X-Upstream
            D->>BUS: draft · reply ที่ยาวขึ้น + ttftMs
            BUS-->>W: draft ของ item ID
            W-->>S: event draft · reply-draft ยาวขึ้น
            AI-->>N: usage chunk แล้ว data DONE
            N-->>D: จบสตรีม
            D->>DB: upsert upstream_stats จาก X-Upstream
            D->>D: answer + conf_pct จาก logprobs แล้ว rules R1 ถึง R4 + G7
            D->>DB: UPDATE status · original_status · answer · raw · reply · ttft_ms · upstream · request_id
            D->>BUS: done + สถานะสุดท้าย
        else ไม่ใช่ 200 · ต่อไม่ได้ · เกิน 60 วินาที · สตรีมขาด · แปลงไม่ได้
            N-->>D: ครั้งนี้ล้มเหลว
            D->>DB: upsert upstream_stats · บันทึก error
            D->>D: รอ 300 ms ถ้า k น้อยกว่า 3
        end
    end
    opt ล้มเหลวครบ 3 ครั้ง
        D->>DB: UPDATE status และ original_status เป็น ERROR · answer null
        D->>BUS: done + ERROR
    end
    W-->>S: event done · item-status แสดงสถานะสุดท้าย
```

---

## 5. State Diagram ของ 1 รายการ รวมการแก้ผล (Mermaid 4/4)

```mermaid
stateDiagram-v2
    [*] --> QUEUED : รับทั้งชุดเมื่อผ่าน G1 G2 G3 G6
    QUEUED --> PROCESSING : picker หยิบตาม G4 ได้ seq เมื่อหยิบครั้งแรก
    PROCESSING --> QUEUED : web เริ่มใหม่ seq และ attempts คงเดิม
    PROCESSING --> PROCESSING : ครั้งที่ 1 หรือ 2 ล้มเหลว รอ 300 ms แล้วลองใหม่
    PROCESSING --> ERROR : ล้มเหลวครบ 3 ครั้ง answer เป็น null
    PROCESSING --> INVALID : R4 L ต่ำกว่า 5 หรือหมวดนอก 11 หมวด
    PROCESSING --> ALERT : R1 หมวดเงิน conf_pct ≥ 75
    PROCESSING --> WARN : R1 หมวดเงินต่ำกว่า 75 หรือ R2 หรือ R3
    PROCESSING --> OK : หมวดอื่น conf_pct ≥ 60 และ reply_len ≥ 20
    state OVERRIDE <<choice>>
    OK --> OVERRIDE : หัวหน้ากะแก้ผล
    WARN --> OVERRIDE : หัวหน้ากะแก้ผล
    ALERT --> OVERRIDE : หัวหน้ากะแก้ผล
    INVALID --> OVERRIDE : หัวหน้ากะแก้ผล
    ERROR --> [*] : แก้ผลไม่ได้ 409 ส่งข้อความใหม่แทน
    OVERRIDE --> OK : เหตุผล ≥ 10 ตัวอักษร
    OVERRIDE --> WARN : เหตุผล ≥ 10 ตัวอักษร
    OVERRIDE --> ALERT : เหตุผล ≥ 10 ตัวอักษร
    OVERRIDE --> INVALID : เหตุผล ≥ 10 ตัวอักษร
    note right of PROCESSING : ระหว่างนี้คำตอบร่างสตรีมไปที่ reply-draft
    note left of QUEUED : ชุดที่ถูกปฏิเสธไม่มีแถวใดเกิดขึ้น
```

- สถานะสุดท้าย = `OK` · `WARN` · `ALERT` · `INVALID` · `ERROR` · การแก้ผลเปลี่ยน `status` เท่านั้น `original_status` คงค่าแรกที่ระบบคิด และทุกครั้งเพิ่ม 1 แถวใน `overrides`
- แก้ผลได้เฉพาะรายการที่สถานะปัจจุบันเป็น `OK` `WARN` `ALERT` `INVALID` · **`ERROR` แก้ไม่ได้** (API ตอบ `409` · ไม่มีปุ่ม `override-open` ในแถว `ERROR`) · `QUEUED`/`PROCESSING` ก็ได้ `409`
- รายการ `ERROR` ไม่ถูกส่งซ้ำโดยอัตโนมัติอีก · เจ้าหน้าที่ส่งบรรทัดนั้นใหม่ได้ ซึ่งเป็นรายการใหม่ (`id` · `seq` ใหม่ `attempts` เริ่มนับใหม่)
- `PROCESSING --> QUEUED` เกิดตอน Dispatcher เริ่มทำงาน (web เริ่มใหม่): รายการที่ค้าง `PROCESSING` กลับเข้า Outbox · `seq` เดิมคงอยู่ · `attempts` ที่เก็บไว้ก่อนเรียกแต่ละครั้งทำให้งบ 3 ครั้งนับต่อจากเดิม

---

## 6. API Contract · Dispatcher ↔ NGINX

ใช้ OpenAI-compatible Chat Completions ของ vLLM ชุดเดียวกันทั้งโหมด GPU และโหมดจำลอง

### 6.1 Endpoint ที่ NGINX เปิดบนพอร์ต 8080

| Method · Path | ต้องมี key | ใช้โดย | หน้าที่ |
|---|---|---|---|
| `POST /v1/chat/completions` | `Authorization: Bearer <AI_API_KEY>` (ไม่มีหรือผิด → `401` จาก NGINX ไม่ส่งต่อ upstream) | Dispatcher · `ai/eval` · `ai/loadgen` | ส่งข้อความลูกค้า 1 ข้อความ ได้คำตอบเป็นสตรีม SSE |
| `GET /v1/models` | ต้องมี | สคริปต์บนเครื่องที่เช่า | ตรวจว่า replica เสิร์ฟทั้ง `Qwen/Qwen3-4B-Instruct-2507` และ `triage` |

### 6.2 Request headers

| Header | ค่า | หมายเหตุ |
|---|---|---|
| `Authorization` | `Bearer <AI_API_KEY>` | อ่านจาก `.env` ฝั่ง server เท่านั้น ไม่ส่งให้เบราว์เซอร์ |
| `Content-Type` | `application/json` | |
| `Accept` | `text/event-stream` | |
| `X-Attempt` | `1` · `2` · `3` | ครั้งที่ลองของรายการนั้น · mock ใช้ตัดสิน `fail2` · vLLM ไม่สนใจ |

### 6.3 Request body

```json
{"model": "triage",
 "messages": [{"role": "system", "content": "<SYSTEM_PROMPT>"},
              {"role": "user", "content": "[[REFUND:75:120]] refund please"}],
 "stream": true, "temperature": 0, "max_tokens": 256, "logprobs": true, "top_logprobs": 1,
 "stream_options": {"include_usage": true}}
```

- `model`: ค่า `AI_MODEL` ใน `.env` · โมเดลที่เทรน = `triage` (ชื่อ LoRA ที่ vLLM เสิร์ฟ) · Baseline = `Qwen/Qwen3-4B-Instruct-2507` (ใช้ตอนวัดผลบนเครื่องที่เช่า)
- `SYSTEM_PROMPT`: ข้อความเดียวกับ `hw/app/ai/common/prompt.py` (`SYSTEM_PROMPT` · `build_messages(text)`) ที่ใช้เทรน Baseline วัดผล และยิงโหลด · มีรายชื่อ 11 หมวด 27 เจตนา และสั่งให้ตอบ JSON 1 ก้อน `{"category": ..., "intent": ..., "reply": ...}` ตามลำดับนี้ **ไม่ขอให้โมเดลพิมพ์ความมั่นใจ** และสั่งว่าห้ามมี markdown/code fence/ข้อความนอก JSON · เว็บใช้สำเนาที่ตรงกันทุกตัวอักษรใน `web/lib/prompt.ts` (`ai/tests/test_prompt_parity.py` ล้มถ้า 2 ไฟล์ต่างกัน) และบันทึกใน `results/train/prompt.md`
- `user.content`: `items.content_text` ตามที่รับ (บรรทัดหลังตัดช่องว่างหัวท้าย) · โหมดจำลองจึงมีส่วนนำให้ mock อ่าน · ข้อความจริงในโหมด GPU ไม่มีส่วนนำ

### 6.4 Response headers (NGINX แนบด้วย `always`)

| Header | ค่า |
|---|---|
| `Content-Type` | `text/event-stream` (สำเร็จ) |
| `X-Request-Id` | `$request_id` 32 ตัวอักษรฐาน 16 · ตรงกับช่องแรกของ `nginx_access.log` |
| `X-Upstream` | `$upstream_addr` เช่น `127.0.0.1:8001` · ถ้า NGINX ลองตัวแรกไม่ได้แล้วไปอีกตัวจะเป็น `127.0.0.1:8002, 127.0.0.1:8001` · เว็บเก็บตามที่ได้รับใน `items.upstream` |

### 6.5 รูปแบบสตรีม (HTTP 200)

แต่ละ event คือบรรทัด `data: <JSON>` ตามด้วยบรรทัดว่าง · chunk จริงมี `id` · `object: "chat.completion.chunk"` · `created` · `model` ด้วย (ตัดออกในตัวอย่าง) · vLLM ส่ง 1 token ต่อ chunk และมี `logprobs.content` ของ token นั้น

```text
data: {"choices":[{"index":0,"delta":{"role":"assistant","content":""},"logprobs":null,"finish_reason":null}]}

data: {"choices":[{"index":0,"delta":{"content":"{\""},"logprobs":{"content":[{"token":"{\"","logprob":-0.0001,"top_logprobs":[{"token":"{\"","logprob":-0.0001}]}]},"finish_reason":null}]}

data: {"choices":[{"index":0,"delta":{"content":"category"},"logprobs":{"content":[{"token":"category","logprob":0.0,"top_logprobs":[{"token":"category","logprob":0.0}]}]},"finish_reason":null}]}

data: {"choices":[{"index":0,"delta":{"content":"\":"},"logprobs":{"content":[{"token":"\":","logprob":0.0,"top_logprobs":[{"token":"\":","logprob":0.0}]}]},"finish_reason":null}]}

data: {"choices":[{"index":0,"delta":{"content":" \""},"logprobs":{"content":[{"token":" \"","logprob":0.0,"top_logprobs":[{"token":" \"","logprob":0.0}]}]},"finish_reason":null}]}

data: {"choices":[{"index":0,"delta":{"content":"REF"},"logprobs":{"content":[{"token":"REF","logprob":-0.0213,"top_logprobs":[{"token":"REF","logprob":-0.0213}]}]},"finish_reason":null}]}

data: {"choices":[{"index":0,"delta":{"content":"UND"},"logprobs":{"content":[{"token":"UND","logprob":-0.0009,"top_logprobs":[{"token":"UND","logprob":-0.0009}]}]},"finish_reason":null}]}

data: {"choices":[{"index":0,"delta":{"content":"\","},"logprobs":{"content":[{"token":"\",","logprob":0.0,"top_logprobs":[{"token":"\",","logprob":0.0}]}]},"finish_reason":null}]}

… token ของ " \"intent\": \"get_refund\", \"reply\": \"" และของคำตอบร่างทีละ token …

data: {"choices":[{"index":0,"delta":{"content":"\"}"},"logprobs":{"content":[{"token":"\"}","logprob":0.0,"top_logprobs":[{"token":"\"}","logprob":0.0}]}]},"finish_reason":"stop"}]}

data: {"choices":[],"usage":{"prompt_tokens":412,"completion_tokens":58,"total_tokens":470}}

data: [DONE]
```

- chunk แรกที่ `content` ว่าง (ประกาศ role) **ไม่นับ** เป็นเวลาคำแรก
- chunk ก่อนสุดท้ายเป็น **usage chunk** (`choices: []`) เพราะส่ง `stream_options.include_usage: true` · ใช้ค่า `completion_tokens`
- บรรทัด `data: [DONE]` คือจุดจบสตรีมที่สมบูรณ์ · ปิดการเชื่อมต่อก่อนบรรทัดนี้ = สตรีมขาด

### 6.6 การแปลงสตรีมเป็นผล (`web/lib/ai.ts` · `chat()` และ `parseAnswer()`)

1. **เวลา:** `t_send` = `Date.now()` ก่อนเรียก `fetch` · `t_first` = เวลาที่ได้ chunk แรกที่ `delta.content` ไม่ว่าง · `ttft_ms = max(1, t_first − t_send)` (จำนวนเต็ม ms) · ส่งไปกับ event `draft` ทุกครั้ง
2. **ข้อความ:** อ่านเฉพาะบรรทัดที่ขึ้นต้น `data:` (บรรทัด `data:` ที่ JSON เสียถูกข้าม) · ต่อ `delta.content` ทุก chunk ตามลำดับเป็น `text` · ระหว่างทางหา `"reply"\s*:\s*"` แล้วถอดสตริง JSON ที่ตามมาจนถึงเครื่องหมายคำพูดปิดหรือจนสุดข้อความที่มี (รองรับ `\"` `\\` `\/` `\b` `\f` `\n` `\r` `\t` `\uXXXX`) · ส่ง `{reply, ttftMs}` เข้า event bus (event `draft`) **เฉพาะเมื่อร่างเปลี่ยน** (chunk ก่อนถึงค่า `reply` ไม่ทำให้เกิด `draft`)
3. **logprobs พร้อมช่วงตัวอักษร:** ต่อ `logprobs.content[]` (`token` · `logprob`) ตามลำดับ · ช่วง `[start, end)` ของแต่ละ token คิดจากผลรวมความยาวของ token ก่อนหน้า
4. **แปลง JSON เมื่อได้ `data: [DONE]`:** `JSON.parse(text.trim())` — **ทั้งข้อความต้องเป็น JSON object เดียว** (ไม่ตัด code fence · ไม่ตัดข้อความก่อน/หลัง · array หรือค่าอื่นไม่รับ) และ `category` · `intent` · `reply` ต้องเป็น string ทั้ง 3 ช่อง · ไม่ได้ = **แปลงไม่ได้** (ครั้งนั้นล้มเหลว) · กติกาเดียวกับ `hw/app/ai/common/parse.py` · สตรีมปิดก่อนถึง `[DONE]` = สตรีมขาด (ล้มเหลว)
5. **`answer`:**
   - `category` = `upper(trim(category))` (ค่านอก 11 หมวดเก็บตามจริง ให้ R4 ตัดสิน ไม่ถือว่าล้มเหลว)
   - `intent` = `lower(trim(intent))`
   - `conf_pct` = `floor(exp(Σ logprob) × 100)` แล้วจำกัดในช่วง 0–100 · **ไม่บวกค่าเผื่อ (epsilon)** · Σ คิดจากทุก token ที่ช่วง `[start, end)` **ทับ** ช่วงตัวอักษรของค่า `category` (ตัวอักษรหลัง `"category"\s*:\s*"` ตัวแรกในข้อความ จนถึงเครื่องหมายคำพูดถัดไป) · **ไม่มี token logprob ใดทับช่วงนี้** (ไม่มี logprobs หรือค่าว่าง) = แปลงไม่ได้ → ครั้งนั้นล้มเหลว
   - `reply_len` = จำนวน code point ของ `trim(reply)` (`[...reply.trim()].length`)
6. **`raw`:** `{"text": <ข้อความเต็ม>, "logprobs": [{"token", "logprob"} ของ token ที่ทับค่า category ตามลำดับ], "completion_tokens": <จาก usage chunk หรือจำนวน token ถ้าไม่มี usage>}` ตาม schema แทร็ก B ของ `predictions.jsonl` · `reply` เก็บเป็นค่าที่ถอดแล้ว (ไม่ตัดช่องว่าง)

**ตัวอย่างคิด `conf_pct` จากสตรีมใน 6.5:** ข้อความต้นคือ `{"category": "REFUND", …` · ค่า `REFUND` อยู่ที่ตัวอักษร `[14, 20)` · token และช่วง: `{"` `[0,2)` · `category` `[2,10)` · `":` `[10,12)` · ` "` `[12,14)` · `REF` `[14,17)` · `UND` `[17,20)` · `",` `[20,22)` · token ที่ทับคือ `REF` และ `UND` · Σ logprob = −0.0213 + (−0.0009) = −0.0222 · exp = 0.97804 · ×100 = 97.80 → **`conf_pct` = 97** · ถ้า tokenizer รวมเครื่องหมายคำพูดกับค่าเป็น token เดียว เช่น ` "REF` `[12,17)` token นั้นก็ทับช่วง จึงถูกนับด้วย

### 6.7 สิ่งที่นับว่า "ครั้งนี้ล้มเหลว" และ timeout

| เหตุ | ตัวอย่าง | ผล |
|---|---|---|
| ต่อ NGINX ไม่ได้ | `ECONNREFUSED` · DNS · connection reset | ล้มเหลว · ไม่มี `X-Upstream` |
| HTTP ไม่ใช่ 200 | `401` (key ผิด) · `500` (`poison` · `fail2`) · `502` · `503` · `504` | ล้มเหลว · เก็บ `X-Request-Id` · `X-Upstream` ของครั้งนั้น |
| เกินเวลา | ไม่ถึง `data: [DONE]` ภายใน **60,000 ms** นับจาก `t_send` (`AbortController`) | ล้มเหลว |
| สตรีมขาด | การเชื่อมต่อปิดก่อน `data: [DONE]` | ล้มเหลว |
| คำตอบแปลงไม่ได้ | JSON เสีย · ข้อความทั้งหมดไม่ใช่ JSON object เดียว (เช่น มี code fence หรือข้อความนอก `{…}`) · ขาดช่อง · ช่องไม่ใช่ string · ไม่มี token logprob ทับค่า `category` | ล้มเหลว (`answer = null` ถ้าเป็นครั้งสุดท้าย) |
| **ไม่ใช่** ความล้มเหลว | `category` นอก 11 หมวด · `reply` สั้น · `conf_pct` ต่ำ | สำเร็จ แล้วให้ R1–R4 ตัดสิน |

| ค่าเวลา | ค่า | ที่ตั้ง |
|---|---|---|
| timeout ต่อครั้งของ Dispatcher | 60 วินาที (ถึง `[DONE]` · `AbortController`) | `lib/ai.ts` |
| รอก่อนลองครั้งถัดไป | 300 ms | `lib/dispatcher.ts` |
| NGINX `proxy_connect_timeout` | 2 วินาที (ต่อ upstream ไม่ได้รีบไปตัวถัดไป) | ทั้ง 2 โหมด |
| NGINX `proxy_read_timeout` · `proxy_send_timeout` | โหมดจำลอง **65 วินาที** (ยาวกว่า 60 วินาทีของ Dispatcher) · โหมด GPU 120 วินาที | `nginx/templates/default.conf.template` · `ai/serve/nginx*.conf` |
| NGINX `max_fails` · `fail_timeout` | `1` · `30s` | ทั้ง 2 โหมด |
| NGINX `proxy_next_upstream_tries` | ไม่ตั้ง (โหมดจำลอง) · `2` (โหมด GPU) | `ai/serve/nginx*.conf` |

### 6.8 ตัวประมวลผลจำลอง (mock) ตอบตาม contract เดียวกัน

- อ่าน `content` ของข้อความ `role: "user"` ตัวสุดท้าย · ตัดช่องว่างหัวท้าย · จับส่วนนำด้วย regex `^\[\[([^:\]]+):(\d+):(\d+)\]\]` → `CATEGORY` (ตามที่พิมพ์) · `conf_pct` (เกิน 100 ใช้ 100) · `reply_len` · ไม่ตรง = `ORDER` · `90` · `120` · (ฝั่งเว็บตัดส่วนนำก่อนคิด L และเพดาน 500 ด้วย regex ที่กว้างกว่า `^\[\[[^\]]*\]\] ?` · หัวข้อ 7.4)
- **รอ `MOCK_DELAY_MS` (200 ms) ก่อนทุกคำตอบ** รวมคำตอบ 500 · แล้วจึงตัดสิน: มีคำว่า `poison` (ไม่สนตัวพิมพ์) ที่ใดในข้อความ → HTTP 500 ทุกครั้ง · มีคำว่า `fail2` → HTTP 500 เมื่อ header `X-Attempt` ≤ 2 · ครั้งที่ 3 ตอบปกติ (ไม่ต้องจำสถานะในตัว mock)
- `intent` = เจตนาแรกของหมวด (`CATEGORY` ตัวพิมพ์ใหญ่) ตามตารางในหัวข้อ 10 ส่วนที่ 3 · หมวดนอก 11 หมวด → `unknown`
- สตรีม: chunk เปิด (`role: assistant` · `content` ว่าง · ไม่มี logprobs) → `{"category": "` (logprob −0.0001) → token ค่าหมวด 1 token ที่มี `logprob = ln((conf_pct + 0.5) / 100)` (ทำให้ ⌊exp × 100⌋ = `conf_pct` พอดี · `conf_pct` 100 → `logprob` 0) → `", "intent": "<intent>", "reply": "` (−0.0002) → ตัวอักษร `x` จำนวน `reply_len` ตัว แบ่ง chunk ละ 10 ตัว รอ 100 ms ก่อนแต่ละ chunk (−0.01) → `"}` (−0.0001) → chunk ปิด (`delta` ว่าง · `finish_reason: "stop"`) → usage chunk (เมื่อขอ `include_usage` · `completion_tokens` = จำนวนชิ้นของคำตอบ) → `data: [DONE]` · token อื่นนอกจากค่าหมวดจึงมี logprob −0.0001 ถึง −0.01 และไม่ทับค่าหมวด
- ส่ง `logprobs` เฉพาะเมื่อคำขอมี `logprobs: true` · รองรับ `stream: false` (คืนก้อนเดียว) · `GET /health` และ `GET /v1/models` ตอบ `200`
- ตัวอย่าง `[[REFUND:75:120]] refund please` → ข้อความเต็ม `{"category": "REFUND", "intent": "check_refund_policy", "reply": "xxx…x"}` (x 120 ตัว) · logprob ของ `REFUND` = ln(0.755) = −0.281038 → `conf_pct` 75 · ร่างยาวขึ้น 12 ครั้ง (10, 20, …, 120) · ใช้เวลาราว 200 + 12 × 100 ≈ 1.4 วินาที

---

## 7. การออกแบบ Outbox และ Dispatcher (G3 · G4 · G5 · G6)

### 7.1 รับชุด `POST /api/batches` (G1 · G2 · G3 · **G6**)

```ts
// app/api/batches/route.ts (ย่อ) · body JSON {"text": string, "urgent": bool} หรือ form (text · urgent)
if (typeof body.text !== 'string') return reject(400, 'text ต้องเป็นข้อความ');   // ต้องเป็นสตริง JSON
const split = splitLines(body.text);   // lib/rules.ts (ลำดับการตรวจ):
//   CRLF และ CR เดี่ยว → LF · ตัด "\n" ตัวเดียวท้ายข้อความ (Enter หลังข้อความสุดท้าย) · กล่องว่าง/มีแต่ช่องว่าง → G1
//   split("\n") · เกิน 30 บรรทัด → G1 · ทีละบรรทัด: L = code point หลังตัดช่องว่าง + ส่วนนำ ^\[\[[^\]]*\]\] ? + ช่องว่าง
//   L = 0 (บรรทัดว่างหรือมีแต่ช่องว่างหรือมีแต่ส่วนนำ) หรือ L > 500 → G2 · ผ่านแล้วเก็บบรรทัดหลังตัดช่องว่างหัวท้าย
if ('error' in split) return reject(400, split.error);       // ข้อความระบุกติกาและเลขบรรทัด
if (urgent && n > 5) return reject(400, 'ชุดด่วนส่งได้ไม่เกิน 5 ข้อความ ... (G3)');
const result = await tx(async (c) => {
  await c.query('SELECT pg_advisory_xact_lock(42)');          // ล็อกเดียวของทุกการส่งชุด
  if (!urgent) {                                              // ชุดด่วนข้าม G6 ทั้งการนับและการปฏิเสธ
    const P = count(*) FROM items WHERE NOT urgent AND status IN ('QUEUED','PROCESSING');
    if (overPendingLimit(P, n))                               // lib/rules.ts: P + n > 200
      return { rejected: true, retry: retryAfterSeconds(P, n) };   // max(60, ceil((P + n − 200) / 8) × 60)
  }
  INSERT INTO batches (user_id, unit, urgent, item_count) ... RETURNING id;
  INSERT INTO items (batch_id, unit, urgent, item_name, position, content_text)
  SELECT $1, $2, $3, (t.ord)::text, t.ord, t.line
    FROM unnest($4::text[]) WITH ORDINALITY AS t(line, ord) ORDER BY t.ord;   // id เพิ่มตามลำดับบรรทัด = FIFO
});                                     // status 'QUEUED' · attempts 0 · received_at · submit_date มาจาก DEFAULT
// rejected → 429 + header Retry-After (ไม่มีแถวใดถูก INSERT) · สำเร็จ → ปลุก Dispatcher แล้วตอบ 201 {batchId, items, urgent}
```

- **G1 · G2 · G3** ตรวจก่อนเปิดธุรกรรม ผิดข้อใดตอบ `400` ทั้งชุด · ข้อความใน `submit-error` บอกกติกาและเลขบรรทัด · ไม่มีการเขียนฐานข้อมูล
- **G3:** `urgent && n > 5` → ปฏิเสธ · 5 รับ · 6 ปฏิเสธ · ชุดด่วนที่รับแล้วทุกแถวมี `urgent = true` (`data-urgent="true"`)
- **G6:** ตรวจและ INSERT อยู่ใน **ธุรกรรมเดียวที่ถือ `pg_advisory_xact_lock(42)`** จึงไม่มี 2 คำขอที่อ่าน P เดียวกันแล้วรับเกิน 200 พร้อมกัน · P นับรายการปกติทุกหน่วยงานที่ `QUEUED` + `PROCESSING` (picker เปลี่ยน `QUEUED → PROCESSING` ไม่เปลี่ยน P · ได้สถานะสุดท้ายแล้ว P ลดลง) · ตอบ `429` พร้อม header `Retry-After: <วินาที>` และ `submit-error` แสดง "คิวงานปกติเต็ม: ค้างอยู่ P ข้อความ + ชุดนี้ n ข้อความ เกิน 200 · ลองใหม่ใน N วินาที (G6)" (หน้า `/submit` ต่อท้ายค่า `Retry-After`)
- ค่าคงที่ 30 · 500 · 5 · 200 · 8 · 60 อยู่ใน `lib/rules.ts` ที่เดียว หน้า `/submit` ไม่ตรวจซ้ำฝั่งเบราว์เซอร์ (ให้ API เป็นผู้ตัดสินเสมอ)

### 7.2 Picker ตามลำดับ 4 : 1 (**G4**)

ทุก worker หยิบงานผ่านธุรกรรมสั้นนี้ (`pickNext()` ใน `lib/dispatcher.ts`) · การล็อกแถว `dispatcher_state` ทำให้ picker ทำงานทีละตัว ค่า `seq_counter` และ `urgent_streak` จึงถูกต้องแม้มี 32 worker

```sql
BEGIN;
SELECT paused, urgent_streak
  FROM dispatcher_state WHERE id = 1 FOR UPDATE;               -- จุด serialize ของ picker ทุกตัว
-- paused = true → COMMIT แล้ว worker รอสูงสุด 250 ms (หรือจนมีชุดใหม่ปลุก)
SELECT DISTINCT ON (urgent) id, urgent
  FROM items WHERE status = 'QUEUED'
 ORDER BY urgent, id;                                          -- คำสั่งเดียว (snapshot เดียว): หัวคิวด่วน 1 แถว + หัวคิวปกติ 1 แถว
-- ไม่มีทั้งคู่ → COMMIT แล้วรอ
-- take_urgent = มีด่วน AND (urgent_streak < 4 OR ไม่มีปกติ) · $id = หัวคิวของกลุ่มที่เลือก
SELECT seq FROM items
 WHERE id = $id AND status = 'QUEUED'
   FOR UPDATE SKIP LOCKED;                                     -- ไม่ได้แถว → COMMIT แล้ววนใหม่
-- เฉพาะเมื่อ seq IS NULL (หยิบครั้งแรก):
UPDATE dispatcher_state
   SET seq_counter = seq_counter + 1,
       urgent_streak = $take_urgent ? urgent_streak + 1 : 0
 WHERE id = 1 RETURNING seq_counter;                           -- = seq ใหม่
UPDATE items SET status = 'PROCESSING', seq = $seq, picked_at = now()
 WHERE id = $id RETURNING id, content_text, urgent, seq, attempts;
COMMIT;                                                        -- เลข generation อ่านขณะถือ lock แล้วติดไปกับงาน
```

| สถานการณ์ | `urgent_streak` ก่อนหยิบ | ปกติรออยู่ | หยิบ |
|---|---|---|---|
| ด่วนติดกัน 3 | 3 | ใช่ | **ด่วน** (3 < 4) → streak 4 |
| ด่วนติดกัน 4 | 4 | ใช่ | **ปกติ** → streak 0 |
| ไม่มีปกติรอ | ≥ 4 | ไม่ | **ด่วน** ต่อได้ไม่จำกัด |
| ไม่มีด่วนรอ | ใด ๆ | ใช่ | ปกติ → streak 0 |

- ในกลุ่มเดียวกันเรียง `ORDER BY id` = ลำดับที่รับ (ชุดที่ส่งก่อน บรรทัดบนก่อน)
- `seq` = `data-seq` · `seq_counter` และ `urgent_streak` เปลี่ยน **เฉพาะการหยิบครั้งแรก** ของรายการ (`seq IS NULL`) · รายการที่ถูกคืนเข้า Outbox ตอน web เริ่มใหม่ถูกหยิบอีกครั้งด้วย `seq` เดิม · G5 ลองซ้ำใน worker เดิมจึงไม่หยิบใหม่
- ผลกับชุดของ V9 (ปกติ 10 · ด่วน 5 + 5 ส่งระหว่างหยุด): `data-seq` 1–20 = ด่วน 4 · ปกติ 1 · ด่วน 4 · ปกติ 1 · ด่วน 2 · ปกติ 8 (รายละเอียดใน [TEST-DATA.md](TEST-DATA.md) TD-G4-1)

### 7.3 Worker และการลองซ้ำแบบ inline (**G5**)

```ts
// lib/dispatcher.ts (ย่อ) · มี DISPATCH_CONCURRENCY ตัว (ค่าเริ่ม 32)
// startDispatcher(): UPDATE items SET status = 'QUEUED' WHERE status = 'PROCESSING' ครั้งเดียว แล้วเริ่ม worker
for (;;) {
  const item = await pickNext();                       // §7.2 · ติดเลข generation มาด้วย
  if (!item) { await waitForWork(250); continue; }     // รอ 250 ms หรือจนมีชุดใหม่ปลุก
  for (let k = item.attempts + 1; k <= 3; k++) {       // งบ 3 ครั้งนับต่อจากก่อน restart · ไม่มีครั้งที่ 4
    await q('UPDATE items SET attempts = $2 WHERE id = $1', [item.id, k]);   // เก็บก่อนเรียก
    bus.emit(`item:${id}`, { type: 'attempt', attempt: k });
    const r = await chat(item.content_text, k, (reply, ttftMs) =>            // §6 · X-Attempt: k · 60 s
      bus.emit(`item:${id}`, { type: 'draft', reply, ttftMs }));
    await recordUpstream(r.upstream, r.httpStatus, item.gen);                // §7.6 · ทุกครั้งที่ลอง
    if (r.ok) { storeSuccess(...); bus.emit(`item:${id}`, { type: 'done', status, reply, ttftMs }); return; }
    UPDATE items SET upstream, request_id, error = 'attempt k: ...', ttft_ms;
    if (k < 3) await sleep(300);
  }
  UPDATE items SET status = 'ERROR', original_status = 'ERROR', answer = NULL, finished_at = now(), error;
  bus.emit(`item:${id}`, { type: 'done', status: 'ERROR', reply: null, ttftMs: null });
}
```

- ลองซ้ำ **ใน worker เดิมต่อเนื่อง** ไม่คืนรายการเข้าคิว · `attempts` = ครั้งล่าสุดที่เริ่ม (1–3) · `fail2` จบด้วย `attempts = 3` ผลปกติ · `poison` จบด้วย `ERROR` `attempts = 3` และ NGINX เห็นคำขอของรายการนั้น 3 ครั้งพอดี
- `X-Request-Id` · `X-Upstream` ที่เก็บในแถวเป็นของครั้งล่าสุด · รายการอื่นในชุดทำงานใน worker อื่นจึงไม่ถูกหน่วง
- งบ 3 ครั้งอยู่รอดการ restart ของ web: ตอนเริ่ม Dispatcher แถวที่ค้าง `PROCESSING` จาก process เก่าถูกตั้งกลับเป็น `QUEUED` (`seq` และ `attempts` เดิมคงไว้) · เมื่อถูกหยิบอีกครั้ง loop เริ่มที่ `attempts + 1` · ถ้าใช้ครบ 3 ไปแล้วจบที่ `ERROR` ทันทีโดยไม่เรียกอีก
- ร่างล่าสุดของรายการที่กำลังทำเก็บใน `Map` บน `globalThis` (ลบเมื่อจบ) ให้ SSE ที่เพิ่งต่อเข้ามาส่งเป็น `snapshot` ได้ · งานที่หยิบก่อน reset ถือเลข generation เก่า สถิติของมันจึงไม่ถูกนับใน `upstream_stats` และ UPDATE ของมันไม่โดนแถวใหม่ (id ไม่ถูก restart)

### 7.4 บันทึกผลและคิดสถานะ (`lib/rules.ts`)

```ts
// lib/rules.ts (ย่อ) · ไม่แสดงสาขาของ BUG_MODE (ดู BUGS-SECRET.md)
const MOCK_PREFIX = /^\[\[[^\]]*\]\] ?/;
export const customerText = (line: string) => line.trim().replace(MOCK_PREFIX, '').trim();
export function evaluate(a: Answer, text: string): { status: FinalStatus; reasons: string[] } {
  const L = codePoints(customerText(text));                 // code point หลังตัดส่วนนำและช่องว่างหัวท้าย
  const known = CATEGORIES.includes(a.category);            // 11 หมวด
  const money = MONEY_CATEGORIES.includes(a.category);      // CANCEL · REFUND · PAYMENT
  const hits = [];
  if (L < 5) hits.push(['INVALID', `R4 L=${L}`]);
  if (!known) hits.push(['INVALID', `R4 category ${a.category}`]);
  if (money) hits.push([a.conf_pct >= 75 ? 'ALERT' : 'WARN', 'R1 ...']);
  else if (known) hits.push([a.conf_pct < 60 ? 'WARN' : 'OK', 'R2 ...']);   // R2 ใช้กับ 8 หมวดอื่นเท่านั้น
  if (a.reply_len < 20) hits.push(['WARN', 'R3 ...']);
  return maxBySeverity(hits);   // G7: INVALID > ALERT > WARN > OK · reasons = กติกาที่ให้สถานะนั้น
}
```

- `storeSuccess`: `UPDATE items SET status = $s, original_status = $s, raw, answer, reasons, upstream, request_id, reply, ttft_ms, error = NULL, finished_at = now()` · ฟังก์ชันเดียวกันทั้งโหมดจำลองและโหมด GPU
- `customerText` ใช้ทั้งตอนตรวจ G2 (`splitLines`) และตอนคิด L · regex ของเว็บ `^\[\[[^\]]*\]\] ?` ตัดส่วนนำรูปใดก็ได้ที่อยู่ใน `[[…]]` ตามด้วยช่องว่าง 1 ตัว (กว้างกว่า regex ที่ mock ใช้อ่านค่าในหัวข้อ 6.8)

### 7.5 เส้นทางสตรีมคำตอบร่าง: Dispatcher → event bus → SSE → `reply-draft`

1. **Dispatcher** (§6.6 · §7.3) ส่งเข้า event bus ที่ชื่อ `item:<id>`: `{type: 'attempt', attempt}` ตอนเริ่มแต่ละครั้ง · `{type: 'draft', reply, ttftMs}` ทุกครั้งที่ร่างเปลี่ยน · `{type: 'done', status, reply, ttftMs}` ตอนจบ (`ERROR` ส่ง `reply: null`)
2. **event bus** (`lib/bus.ts`): `EventEmitter` ที่เก็บใน `globalThis.__hwBus` (route handler กับ Dispatcher อยู่ใน Node process เดียวกันจึงเห็น object เดียวกัน) · ร่างล่าสุดของรายการที่กำลังทำเก็บใน `Map` ของ `lib/dispatcher.ts` (`draftOf(id)`)
3. **`GET /api/items/<id>/stream`** (route handler `runtime = 'nodejs'` · `dynamic = 'force-dynamic'`)
   - ตรวจสิทธิ์: staff ต้องเป็นหน่วยงานเดียวกับรายการ (รายการของอีกหน่วยงาน → `403` · id ที่ไม่มี → `404`) · reviewer ได้ทุกรายการ · admin → `403` · ไม่มี session → `401`
   - header: `Content-Type: text/event-stream; charset=utf-8` · `Cache-Control: no-cache, no-transform` · `Connection: keep-alive` · `X-Accel-Buffering: no`
   - ทุก event เป็น **event มีชื่อ** รูป `event: <ชื่อ>\ndata: <JSON>\n\n`: subscribe ก่อน แล้วอ่านรายการซ้ำ ส่ง `snapshot` `{status, reply, ttftMs}` (ร่างจาก `draftOf` ถ้ากำลังทำ ไม่เช่นนั้นจากฐานข้อมูล) · ถ้ารายการมีสถานะสุดท้ายแล้วส่ง `done` ทันทีแล้วปิด · ระหว่างทำส่ง `attempt` `{attempt}` · `draft` `{reply, ttftMs}` · `done` `{status, reply, ttftMs}` แล้วปิด · ส่ง `ping` `{}` ทุก 15 วินาที · ยกเลิก subscribe เมื่อเบราว์เซอร์ตัดการเชื่อมต่อ

   ```text
   event: snapshot
   data: {"status":"QUEUED","reply":"","ttftMs":null}

   event: attempt
   data: {"attempt":1}

   event: draft
   data: {"reply":"xxxxxxxxxx","ttftMs":204}

   event: draft
   data: {"reply":"xxxxxxxxxxxxxxxxxxxx","ttftMs":204}

   event: done
   data: {"status":"OK","reply":"xxxx…x","ttftMs":204}
   ```

4. **หน้า `/items/<id>`** (client component `ReplyDraft`) เปิด `EventSource('/api/items/<id>/stream')` เฉพาะเมื่อสถานะตอนโหลดหน้ายังไม่ใช่สถานะสุดท้าย · `snapshot` ตั้งสถานะ ร่าง และ TTFT · `attempt` ตั้ง `PROCESSING` และล้างร่าง (ร่างของครั้งที่ล้มหายไป) · `draft` ตั้ง `textContent` ของ `data-testid="reply-draft"` = `reply` และ `data-ttft-ms` · `done` ปิด `EventSource` ตั้งสถานะสุดท้ายแล้วรีเฟรชหน้า · `data-testid="item-status"` มี `data-status` ตาม event
5. **ปุ่มคัดลอก:** `data-testid="reply-copy"` ใช้ได้เมื่อสถานะเป็นสถานะสุดท้ายและมีร่าง · กดแล้วคัดลอกร่างทั้งข้อความด้วย `navigator.clipboard.writeText` และแสดง `data-testid="reply-copied"`
6. **ค่าที่เก็บถาวร:** ตอนจบ `items.reply` และ `items.ttft_ms` ถูกบันทึก เปิดหน้าหลังจบจึงเห็นร่างเต็มและ `data-ttft-ms` เดิม (ไม่เปิด SSE)
7. **ผลที่ตรวจได้ (TC-SSE-1):** mock ส่งร่าง chunk ละ 10 ตัวห่างกัน 100 ms · `reply_len` 120 → `reply-draft` ยาวขึ้น 12 ครั้งก่อน `item-status` เป็น `OK` · `data-ttft-ms` ≈ `MOCK_DELAY_MS` (200) ขึ้นไป

### 7.6 สถานะ upstream สำหรับ `/telemetry`

- `recordUpstream()` ใน `lib/telemetry.ts` รับ `X-Upstream` ของทุกครั้งที่ลอง · แยกด้วย `,` (และ ` : `) แล้ว **ใช้เฉพาะค่ารูป `host:port`** (ค่าอื่น เช่น ชื่อกลุ่ม upstream ที่ NGINX ใส่เมื่อไม่มีตัวให้ลอง ถูกข้าม)
- **ทุกที่อยู่ยกเว้นตัวสุดท้าย** = NGINX ต่อไม่ได้แล้วข้ามไป → `last_fail_at = now()` · `last_result = 'fail'` (ไม่นับคำตอบ)
- **ตัวสุดท้าย:** HTTP `200` → `resp_count + 1` · `last_resp_at` · `last_ok_at = now()` · `last_result = 'ok'` · HTTP สถานะอื่นที่ไม่ใช่ `502`/`504` (เช่น `500` ของ `poison`/`fail2`) → upstream ตอบจริงจึง `resp_count + 1` · `last_resp_at = now()` แต่ `last_fail_at = now()` · `last_result = 'fail'` · `502`/`504` (NGINX ต่อไม่ได้หรือหมดเวลา) → `last_result = 'fail'` **ไม่นับ** คำตอบ
- ไม่มี `X-Upstream` (เช่น `401` จาก NGINX เอง หรือต่อ NGINX ไม่ได้) หรืองานที่หยิบก่อน reset (generation เก่า) → ไม่เปลี่ยน `upstream_stats`
- `data-count` = `resp_count` ตั้งแต่ reset
- `data-state = "down"` เมื่อผลล่าสุดล้ม (`last_result = 'fail'`) **หรือ** upstream นี้ไม่มีคำตอบ HTTP ใน 30 วินาทีล่าสุด (`last_resp_at` ว่างหรือเก่ากว่า now − 30 s) ขณะที่ upstream อื่นอย่างน้อย 1 ตัวมี · นอกนั้น `up`
- upstream ที่ตั้งใน env `UPSTREAMS=127.0.0.1:8001,127.0.0.1:8002` แสดงเสมอ (ยังไม่มีคำตอบ = `data-count="0"` · `up`) · รวมกับที่อยู่อื่นใน `upstream_stats` · เรียงตามชื่อ
- `telemetry-pending` = `SELECT count(*) FROM items WHERE NOT urgent AND status IN ('QUEUED','PROCESSING')` (ค่าเดียวกับ P ของ G6) · หน้า `/telemetry` เรียก `GET /api/telemetry` ใหม่ **ทุก 1 วินาที**

### 7.7 Reset · หยุด/เปิด · การเริ่มระบบ

- `POST /api/test/reset`: ธุรกรรมเดียวตามลำดับ ① `SELECT pg_advisory_xact_lock(42)` (กันการรับชุดพร้อมกัน) ② `SELECT 1 FROM dispatcher_state WHERE id = 1 FOR UPDATE` (picker ทุกตัวรอ · ลำดับ lock เดียวกับ picker และ API แก้ผล จึงไม่เกิด deadlock) ③ เพิ่มเลข generation ในหน่วยความจำ (`globalThis.__hwGeneration`) ④ `TRUNCATE items, batches, overrides, upstream_stats` (**ไม่** restart id ทำให้ worker ที่ค้างอยู่ UPDATE แถวเก่าไม่โดนแถวใหม่) ⑤ `dispatcher_state` → `paused = false` · `seq_counter = 0` · `urgent_streak = 0` · บัญชีผู้ใช้คงเดิม · รายการแรกหลัง reset ได้ `data-seq = 1`
- `POST /api/test/dispatcher {"paused": true|false}` ตั้ง `dispatcher_state.paused` (body ที่ `paused` ไม่ใช่ boolean → `400` · picker อ่านในธุรกรรมที่ล็อกแถวเดียวกัน จึงมีผลกับการหยิบครั้งถัดไปทันที · งานที่หยิบไปแล้วทำต่อจนจบ · `false` ปลุก worker ทันที)
- API ทดสอบทั้ง 2 ตัว: `ENABLE_TEST_API` ไม่ใช่ `1` → `404` · `X-Test-Key` ไม่ตรง `TEST_KEY` → `403`
- `start.mjs` ใช้ `schema.sql` (idempotent) และ seed 4 บัญชี (ถ้ายังไม่มี) ก่อนเริ่ม `server.js` · `GET /api/health` ตอบ `200 {"status":"ok"}` เมื่อ query ฐานข้อมูลได้

---

## 8. การแก้ผลและรายงาน

### 8.1 การแก้ผล (G8)

- `POST /api/items/<id>/override` body `{"status": "OK|WARN|ALERT|INVALID", "reason": "..."}` · ไม่มี session → `401` · ไม่ใช่ reviewer → `403` · body ไม่ใช่ JSON หรือ `status`/`reason` ไม่ใช่สตริง JSON → `400` · `status` นอก 4 ค่า → `400` · `reason` หลังตัดช่องว่างน้อยกว่า 10 code point → `400` (`override-error`) · ไม่พบรายการ → `404` · รายการยัง `QUEUED`/`PROCESSING` → `409` · **รายการ `ERROR` → `409`** (ไม่มีผลของโมเดลให้ตัดสิน ให้ส่งข้อความใหม่)
- ธุรกรรมเดียว: `SELECT status FROM items WHERE id = $1 FOR UPDATE` → `INSERT INTO overrides (item_id, from_status, to_status, reason, user_id, username)` ด้วย `from_status` = `items.status` ปัจจุบัน · `reason` เก็บหลังตัดช่องว่าง · `created_at = now()` แล้ว `UPDATE items SET status = $new, overridden = true` · **ไม่แตะ `original_status`**
- หน้า `/results` ของ reviewer มี `override-open` เฉพาะแถวที่สถานะเป็น `OK` `WARN` `ALERT` `INVALID` (ไม่มีในแถว `ERROR` · `QUEUED` · `PROCESSING`) · กล่องโต้ตอบ `override-dialog` มี `override-status` (select 4 ค่า) · `override-reason` · `override-submit` · `override-error` · หลังสำเร็จ `data-status` เปลี่ยน `data-original-status` เท่าเดิม · ประวัติแสดงที่ `/items/<id>`

### 8.2 รายงานรายวัน (G9 · G10)

```sql
SELECT unit,
       count(*) FILTER (WHERE status IN ('OK','WARN','ALERT','INVALID','ERROR')) AS total,
       count(*) FILTER (WHERE status = 'OK')      AS ok,
       count(*) FILTER (WHERE status = 'WARN')    AS warn,
       count(*) FILTER (WHERE status = 'ALERT')   AS alert,
       count(*) FILTER (WHERE status = 'INVALID') AS invalid,
       count(*) FILTER (WHERE status = 'ERROR')   AS error
  FROM items WHERE submit_date = $1::date GROUP BY unit;     -- เติม U1 · U2 ที่ไม่มีแถวด้วย 0
```

- ใช้ `status` ปัจจุบัน (หลังแก้ผล) · `total` นับเฉพาะสถานะสุดท้าย (รายการที่ยัง `QUEUED`/`PROCESSING` ไม่นับ)
- d = ok + warn + alert · d = 0 → `ok_rate = "NA"` · นอกนั้น `tenths = ⌊(2·1000·ok + d) ÷ (2·d)⌋` (ปัดครึ่งขึ้นด้วยเลขจำนวนเต็ม ไม่มีทศนิยมลอย) · แสดง `⌊tenths/10⌋.(tenths mod 10)` เช่น `599` → `59.9`
- `data-alert = "red"` เมื่อ `tenths < 600` · `NA` → `none`
- `report-date` เริ่มที่วันนี้ตาม Asia/Bangkok (`Intl.DateTimeFormat('en-CA', {timeZone: 'Asia/Bangkok'})`) · เปลี่ยนวันแล้วโหลดข้อมูลวันนั้น · หน้า `/report` เรียก `GET /api/report?date=...` ใหม่ **ทุก 2 วินาที**
- `GET /api/report` และ `GET /api/report/csv` (reviewer): ไม่มี `date` หรือว่าง → วันนี้ตาม Asia/Bangkok · `date` ต้องเป็น `YYYY-MM-DD` ที่เป็นวันจริงในปฏิทิน ไม่เช่นนั้น `400` (เช่น `2026-02-30` · `abc`)

### 8.3 CSV (G11)

`GET /api/report/csv?date=YYYY-MM-DD` (reviewer) · `Content-Type: text/csv; charset=utf-8` · `Content-Disposition: attachment; filename="supporttriage-report-YYYY-MM-DD.csv"` · ไม่มี BOM · คิดจากฟังก์ชันเดียวกับหน้า `/report` จึงตรงกับ `report-row` ทุกช่อง

```text
date,unit,total,ok,warn,alert,invalid,error,ok_rate
2026-12-18,U1,2,0,0,0,1,1,NA
2026-12-18,U2,7,3,1,1,1,1,60.0
```

---

## 9. เส้นทางของเว็บ

| ประเภท | Method · Path | ผู้ใช้ | ผล |
|---|---|---|---|
| หน้า | `/` | ทุกคน | พาไปหน้าแรกตามบทบาท หรือ `/login` |
| หน้า | `/login` | ทุกคน | ฟอร์มเข้าสู่ระบบ |
| หน้า | `/submit` | staff | ส่งชุดข้อความ |
| หน้า | `/results` | staff (หน่วยงานตัวเอง) · reviewer (ทั้งหมด) | ตารางผล · แก้ผล (reviewer) |
| หน้า | `/items/<id>` | staff (หน่วยงานตัวเอง · ของอีกหน่วยงาน → `/login?denied=1`) · reviewer | ข้อความลูกค้า หมวด เจตนา ความมั่นใจ `reply-draft` สตรีม · ปุ่ม `reply-copy` · ประวัติการแก้ป้าย |
| หน้า | `/report` | reviewer | รายงานรายวัน + CSV |
| หน้า | `/telemetry` | admin | คิวค้างและสถานะ upstream |
| API | `GET /api/health` | ทุกคน | `200 {"status":"ok"}` |
| API | `POST /api/auth/login` · `POST /api/auth/logout` | ทุกคน · ผู้ที่ล็อกอิน | สร้าง/ลบ session |
| API | `POST /api/batches` | staff | `201` · `400` · `401` · `403` · `429` + `Retry-After` |
| API | `GET /api/items` | staff (หน่วยงานตัวเอง) · reviewer | รายการสำหรับ `/results` (หน้าเรียกทุก 1 วินาที) |
| API | `GET /api/items/<id>/stream` | staff (หน่วยงานตัวเอง) · reviewer | SSE `text/event-stream` (event `snapshot` · `attempt` · `draft` · `done` · `ping`) · รายการของอีกหน่วยงาน → `403` · ไม่พบ → `404` |
| API | `POST /api/items/<id>/override` | reviewer | `200` · `400` · `401` · `403` · `404` · `409` (ยังไม่เสร็จ หรือ `ERROR`) |
| API | `GET /api/report?date=` · `GET /api/report/csv?date=` | reviewer | JSON · `text/csv` · ไม่มี `date` = วันนี้ · วันที่ผิด → `400` |
| API | `GET /api/telemetry` | admin | JSON ของ `/telemetry` (หน้าเรียกทุก 1 วินาที) |
| API | `POST /api/test/reset` · `POST /api/test/dispatcher` | header `X-Test-Key: hw-test-key` เมื่อ `ENABLE_TEST_API=1` | หัวข้อ 7.7 · ปิดอยู่หรือ key ผิด → `404`/`403` |

หน้าที่ผู้ใช้ไม่มีสิทธิ์ → `redirect('/login?denied=1')` · API → `401` (ไม่มี session) หรือ `403` (บทบาทผิด)

---

## 10. ข้อกำหนดของเว็บเพื่อการตรวจ (ครบ 5 ส่วน)

> ยกมาจาก README หัวข้อ "ข้อกำหนดของเว็บเพื่อการตรวจ" แล้วใส่ค่าจริงของ SupportTriage · ชุดทดสอบ Playwright ของผู้สอนรันกับเว็บโหมดจำลองใน GitHub Actions

### ส่วนที่ 1 · การเปิดระบบ

```bash
cd hw/app
cp .env.example .env
docker compose up -d --build
```

- หลังคำสั่งที่ 3 จบ `GET http://127.0.0.1:3430/api/health` ตอบ `200` พร้อม `{"status":"ok"}` ภายใน **600 วินาที** โดยไม่ต้องแก้ไฟล์ใด
- ค่าใน `hw/app/.env.example` (โหมดจำลอง)

| ตัวแปร | ค่า | หมายเหตุ |
|---|---|---|
| `AI_MODE` | `mock` | บังคับโดย README |
| `ENABLE_TEST_API` | `1` | บังคับ |
| `TEST_KEY` | `hw-test-key` | บังคับ |
| `BUG_MODE` | `0` | บังคับ · `1` เปิดบั๊ก 3 ข้อ |
| `MOCK_DELAY_MS` | `200` | บังคับ |
| `STUDENT_TAG` | `hw-7b-rt7t0a` | บังคับ |
| `AI_BASE_URL` | `http://nginx:8080` | โหมด GPU เปลี่ยนเป็นที่อยู่ของเครื่องที่เช่า |
| `AI_API_KEY` | `mock-local-key` (ค่าตัวอย่างสำหรับโหมดจำลองเท่านั้น) | ส่งเข้า container `nginx` เป็น env แล้วแทนค่าใน template · key จริงใส่ใน `.env` ที่ไม่ commit |
| `AI_MODEL` | `triage` | ชื่อ LoRA ที่ vLLM เสิร์ฟ (Baseline = `Qwen/Qwen3-4B-Instruct-2507`) |
| `UPSTREAMS` | `127.0.0.1:8001,127.0.0.1:8002` | แถวของ `/telemetry` |
| `VAST_INSTANCE_ID` | ว่าง | โหมด GPU แสดงใน `build-stamp` |
| `DISPATCH_CONCURRENCY` | `32` | จำนวน worker |
| `POSTGRES_PASSWORD` | `hw-local-db` | รหัสผ่านฐานข้อมูลในเครื่อง |

- service ใน `docker-compose.yml`: **`web` · `db` · `nginx` · `mock-ai-0` · `mock-ai-1`** (Dispatcher อยู่ใน process ของ `web` จึงไม่มี service เพิ่ม)
- NGINX โหมดจำลอง (`nginx:1.27-alpine` + template) ใช้ `least_conn` + `zone ai_backend 64k` + Failover (`proxy_next_upstream error timeout non_idempotent` · `max_fails=1 fail_timeout=30s` · `proxy_connect_timeout 2s` · `proxy_read_timeout 65s` · `proxy_buffering off`) และ `log_format hw` ที่ช่องสุดท้ายเป็น `hw-7b-rt7t0a` เขียนล็อกที่ `hw/app/logs/nginx_access.log` (mount ออกมานอก container) · ถ้า restart `nginx` ต้อง recreate `mock-ai-0` `mock-ai-1` ด้วย
- ชุด 30 ข้อความได้สถานะสุดท้ายครบภายใน **60 วินาที** (32 worker หยิบทั้ง 30 ข้อความพร้อมกัน · mock ใช้ราว 1.4 วินาทีต่อข้อความที่ `reply_len` 120 → ราว 2 วินาที)

### ส่วนที่ 2 · บัญชีทดสอบ

รหัสผ่านทุกบัญชี **`Hw-test-pass`** (seed ตอนเริ่ม container · คงอยู่หลัง reset · ใช้ได้เฉพาะโหมดจำลอง)

| ชื่อผู้ใช้ | บทบาท | หน่วยงาน | ในเรื่องนี้คือ | หน้าแรกหลังล็อกอิน |
|---|---|---|---|---|
| `staff1` | ผู้ส่งงาน | `U1` | เจ้าหน้าที่ทีมอีเมล | `/submit` |
| `staff2` | ผู้ส่งงาน | `U2` | เจ้าหน้าที่ทีมแชต | `/submit` |
| `reviewer1` | ผู้ตรวจทาน | ทุกหน่วยงาน | หัวหน้ากะ | `/results` |
| `admin1` | ผู้ดูแลระบบ | — | เจ้าหน้าที่ไอที | `/telemetry` |

### ส่วนที่ 3 · ตัวประมวลผลจำลองและ API สำหรับทดสอบ

- `mock-ai-0` (`127.0.0.1:8001`) และ `mock-ai-1` (`127.0.0.1:8002`) ใช้ API contract เดียวกับ vLLM (หัวข้อ 6) · ใช้เวลา `MOCK_DELAY_MS` ก่อน chunk แรก แล้วสตรีมร่าง chunk ละ 10 ตัวห่าง 100 ms
- **รูปแบบจำลอง:** ข้อความขึ้นต้นด้วย `[[<CATEGORY>:<conf_pct>:<reply_len>]]` ตามด้วยช่องว่าง 1 ตัวและข้อความ เช่น `[[REFUND:90:120]] I want my money back` · mock อ่านด้วย `^\[\[([^:\]]+):(\d+):(\d+)\]\]` · ไม่มีส่วนนำ = `ORDER` · `90` · `120` · เว็บตัดส่วนนำ `^\[\[[^\]]*\]\] ?` (และช่องว่างที่ตามมา 1 ตัว) ก่อนคิด L และเพดาน 500 ตัวอักษร · `reply` = ตัวอักษร `x` จำนวน `reply_len` ตัว · `conf_pct` มาจาก logprob ของ token หมวด = ln((`conf_pct` + 0.5) ÷ 100) · token อื่นมี logprob −0.0001 ถึง −0.01
- **`intent` ในโหมดจำลอง** = เจตนาแรกของหมวด

| `category` | `intent` ของ mock | | `category` | `intent` ของ mock |
|---|---|---|---|---|
| `ACCOUNT` | `create_account` | | `PAYMENT` | `check_payment_methods` |
| `ORDER` | `cancel_order` | | `FEEDBACK` | `complaint` |
| `REFUND` | `check_refund_policy` | | `DELIVERY` | `delivery_options` |
| `CONTACT` | `contact_customer_service` | | `SHIPPING` | `change_shipping_address` |
| `INVOICE` | `check_invoice` | | `SUBSCRIPTION` | `newsletter_subscription` |
| `CANCEL` | `check_cancellation_fee` | | นอก 11 หมวด (เช่น `BILLING`) | `unknown` |

- ข้อความที่มีคำว่า `poison` → HTTP 500 ทุกครั้ง · มีคำว่า `fail2` → HTTP 500 ใน 2 ครั้งแรก (`X-Attempt` 1 · 2) แล้วตอบปกติครั้งที่ 3
- API ทดสอบ (เปิดเมื่อ `ENABLE_TEST_API=1` · ต้องมี header `X-Test-Key: hw-test-key`)

| API | ผล |
|---|---|
| `POST /api/test/reset` | ล้างรายการ ผล ประวัติแก้ผล สถิติ upstream (รายงานจึงว่าง) · คงบัญชีผู้ใช้ · Dispatcher ทำงาน · `data-seq` เริ่มใหม่ที่ 1 |
| `POST /api/test/dispatcher` body `{"paused": true}` หรือ `{"paused": false}` | หยุดหรือเปิด Dispatcher (ใช้ทดสอบ G4 · G6 · TC-SSE-1) |

### ส่วนที่ 4 · หน้าเว็บและ `data-testid`

| หน้า | เส้นทาง | `data-testid` |
|---|---|---|
| เข้าสู่ระบบ | `/login` | `login-username` · `login-password` · `login-submit` · `login-error` |
| ส่งงาน | `/submit` | **`submit-text`** (textarea 1 บรรทัดต่อ 1 ข้อความ · แทร็ก B ไม่มี `submit-files`) · `submit-urgent` (checkbox) · `submit-send` · `submit-error` · ของเรา: `submit-success` |
| ผล | `/results` | `result-row` (1 แถวต่อ 1 รายการ) · ในแถวมี `override-open` (เฉพาะ reviewer และเฉพาะแถว `OK` `WARN` `ALERT` `INVALID`) · ของเรา: `result-open` (ลิงก์ไป `/items/<id>`) · `result-filter` (select กรองสถานะ: ทั้งหมด (ค่าเริ่มต้น) · `ALERT` · `WARN` · `OK` · `INVALID` · `ERROR` · รอ/กำลังประมวลผล) |
| แก้ผล | กล่องโต้ตอบ | `override-status` (select: `OK` · `WARN` · `ALERT` · `INVALID`) · `override-reason` · `override-submit` · `override-error` · ของเรา: `override-dialog` |
| รายละเอียดรายการ (แทร็ก B) | `/items/<id>` | **`reply-draft`** (ข้อความร่างที่ยาวขึ้นระหว่างสตรีม · แอตทริบิวต์ `data-ttft-ms`) · ของเรา: `item-status` (แอตทริบิวต์ `data-status`) · `reply-copy` (ปุ่มคัดลอกร่างทั้งข้อความ ใช้ได้เมื่อได้สถานะสุดท้าย) · `reply-copied` (ข้อความ "คัดลอกแล้ว") |
| รายงานรายวัน | `/report` | `report-date` (input type=date) · `report-row` (1 แถวต่อหน่วยงาน) · `report-export-csv` |
| สถานะระบบ | `/telemetry` | `telemetry-pending` · `upstream-row` (1 แถวต่อ upstream) |
| ทุกหน้า | ท้ายหน้า | `build-stamp`: `hw-7b-rt7t0a` · `AI_MODE` · รหัส commit แบบสั้น · เวลา UTC ของเซิร์ฟเวอร์ · โหมด GPU เพิ่ม instance id ของ Vast.ai |

| องค์ประกอบ | แอตทริบิวต์ |
|---|---|
| `result-row` | `data-item` (ลำดับของข้อความในชุด เริ่มที่ 1) · `data-unit` · `data-urgent` (`true`/`false`) · `data-status` · `data-original-status` · `data-seq` (เลขลำดับที่หยิบครั้งแรก เริ่ม 1 เพิ่มทีละ 1 ทั้งระบบ · ว่างเมื่อยังไม่ถูกหยิบ) · `data-attempts` (0–3) · `data-upstream` · `data-request-id` · ของเรา: `data-id` (id ของรายการ) |
| `reply-draft` | `data-ttft-ms` (จำนวนเต็ม ≥ 1 · ว่างจนกว่าจะได้ chunk แรก) |
| `item-status` | `data-status` (`QUEUED` · `PROCESSING` · สถานะสุดท้าย) |
| `report-row` | `data-unit` · `data-ok-rate` (เช่น `60.0` หรือ `NA`) · `data-alert` (`red`/`none`) · `data-total` · `data-n-ok` · `data-n-warn` · `data-n-alert` · `data-n-invalid` · `data-n-error` |
| `upstream-row` | `data-upstream` (ค่าเดียวกับ `X-Upstream` เช่น `127.0.0.1:8001`) · `data-state` (`up`/`down`) · `data-count` (จำนวนคำตอบตั้งแต่ reset) |

- `/results` แสดงทุกรายการที่ผู้ใช้มีสิทธิ์เห็นในหน้าเดียว **ไม่แบ่งหน้า** (≥ 300 แถว) เรียง `id DESC` (รายการใหม่อยู่บน) · เรียก `GET /api/items` ใหม่ **ทุก 1 วินาที** เสมอ · `result-filter` กรองฝั่งเบราว์เซอร์ (ค่าเริ่มต้น "ทั้งหมด" จึงไม่กระทบชุดทดสอบของผู้สอน)
- `/report` เปิดมาเป็นวันนี้ตาม Asia/Bangkok · อ่านค่าใหม่ทุก 2 วินาที · `total` = OK + WARN + ALERT + INVALID + ERROR · `/telemetry` อ่านค่าใหม่ทุก 1 วินาที
- คำขอที่ถูกปฏิเสธแสดงข้อความใน `submit-error` หรือ `override-error` และ **ไม่บันทึกรายการใดในชุดนั้น** · G6 ตอบ HTTP `429` พร้อม `Retry-After` ที่ `POST /api/batches`
- ผู้ใช้ที่ไม่มีสิทธิ์เข้าหน้าใด ถูกพากลับ `/login?denied=1` (รวม `staff` ที่เปิด `/items/<id>` ของอีกหน่วยงาน) · API ตอบ `401` (ไม่มี session) หรือ `403` (บทบาทผิด · `GET /api/items/<id>/stream` ของอีกหน่วยงาน)

### ส่วนที่ 5 · สิ่งที่ชุดทดสอบของผู้สอนตรวจ (หมวด V · 22 คะแนน · K14) และข้อมูลของเราที่ตรงกัน

| รหัส | ทดสอบอะไร | กติกา | ข้อมูลของ SupportTriage ที่คาดว่าจะใช้ (TEST-DATA `TD-…`) | Test Case ที่รันได้ (TEST-PLAN) | คะแนน |
|---|---|---|---|---|---|
| V1 | เปิดระบบ · `/api/health` · ล็อกอิน 4 บัญชี · รหัสผิดเข้าไม่ได้ · รายการปกติได้ `OK` | — | `where is my order` (ไม่มีส่วนนำ) → `OK` (TD-MOCK-1) | TC-ENV-1 · TC-AUTH-1 · TC-AUTH-2 · TC-G1-1 | 1 |
| V2 | R1 ค่าขอบ 3 จุด | R1 | `[[REFUND:74/75/76:120]] refund please` → `WARN` · `ALERT` · `ALERT` (TD-R1-*) | TC-R1-1 ถึง TC-R1-5 | 2 |
| V3 | R2 ค่าขอบ 3 จุด | R2 | `[[ORDER:59/60/61:120]] where is it` → `WARN` · `OK` · `OK` (TD-R2-*) | TC-R2-1 ถึง TC-R2-3 | 2 |
| V4 | R3 ค่าขอบ 3 จุด | R3 | `[[ORDER:90:19/20/21]] where is it` → `WARN` · `OK` · `OK` (TD-R3-*) | TC-R3-1 ถึง TC-R3-3 | 2 |
| V5 | R4 ค่าขอบ 3 จุด | R4 | `help` · `helps` · `help!!` → `INVALID` · `OK` · `OK` (TD-R4-*) | TC-R4-1 ถึง TC-R4-4 | 2 |
| V6 | หลายเงื่อนไขได้สถานะตามลำดับ | G7 | `[[PAYMENT:90:10]] card declined` → `ALERT` · `[[REFUND:90:120]] hi` → `INVALID` (TD-PRI-*) | TC-PRI-1 · TC-PRI-2 | 1 |
| V7 | ขนาดชุด 30/31 · ขนาดรายการพอดีขีดจำกัดและเกิน | G1 · G2 | 30 บรรทัดรับ · 31 ปฏิเสธ · 500 ตัวรับ · 501 ตัวหรือบรรทัดว่างปฏิเสธ (TD-G1-* · TD-G2-*) | TC-G1-1 · TC-G1-2 · TC-G2-1 · TC-G2-2 | 1 |
| V8 | ชุดด่วน 5 รับ · 6 ปฏิเสธ · `data-urgent` ถูก | G3 | ติ๊ก `submit-urgent` 5 / 6 บรรทัด (TD-G3-*) | TC-G3-1 · TC-G3-2 | 1 |
| V9 | หยุด → ปกติ 10 + ด่วน 5 + 5 → เปิด → `data-seq` | G4 | ลำดับ ด่วน 4 · ปกติ 1 · ด่วน 4 · ปกติ 1 · ด่วน 2 · ปกติ 8 (TD-G4-1) | TC-G4-1 | 1 |
| V10 | `fail2` ได้ผลปกติ `data-attempts` 3 · `poison` ได้ `ERROR` 3 · รายการอื่นได้ผลครบ | G5 | ข้อความที่มี `fail2` / `poison` ในชุดเดียวกับข้อความปกติ (TD-G5-1) | TC-G5-1 · TC-G5-2 | 1 |
| V11 | หยุด → ค้าง 200 รับ · ที่ 201 ได้ 429 + `Retry-After: 60` · ด่วนยังรับ | G6 | ปกติ 30 × 6 + 19 + 1 = 200 · อีก 1 → 429 (TD-G6-*) | TC-G6-1 | 1 |
| V12 | สิทธิ์แก้ผล · เหตุผล 9/10/11 · สถานะเดิมยังอยู่ | G8 | `wrong cat` · `wrong cat.` · `wrong label` (TD-G8-*) | TC-G8-1 · TC-G8-2 · TC-G8-3 | 1 |
| V13 | อัตราปกติและสีแดงที่ 59.9/60.0/60.1 · ไม่นับ `INVALID` · เปลี่ยนตามการแก้ผล (1) · CSV ตรง `report-row` (1) | G9 · G10 · G11 | OK/WARN = 82/55 · 81/54 · 83/55 (TD-G9-* · TD-G10-* · TD-G11-1) | TC-G9-1 · TC-G10-1 · TC-G11-1 | 2 |
| V14 | `staff2` ไม่เห็น `U1` · `admin1` ส่งงานและแก้ผลไม่ได้ · `staff1` เปิด `/telemetry` ไม่ได้ | G12 | เมทริกซ์สิทธิ์ (TD-G12-*) | TC-G12-1 · TC-G12-2 · TC-G12-3 · TC-G8-3 · TC-UI-1 | 1 |
| V15 | ส่ง 30 รายการ → `upstream-row` 2 แถว `data-count` > 0 · `nginx_access.log` มี 2 ที่อยู่ | — | `127.0.0.1:8001` และ `127.0.0.1:8002` (TD-LB-1) | TC-TEL-1 | 1 |
| V16 | `docker compose stop mock-ai-1` → รอ 10 วินาที → ส่ง 20 → ไม่มี `ERROR` | — | NGINX ข้ามไป `8001` (`proxy_next_upstream error`) (TD-FO-1) | TC-FO-1 | 1 |
| V17 | `BUG_MODE=1` แล้วชุดทดสอบไม่ผ่าน ≥ 3 กติกา | R1–R4 · G3–G6 | `BUG_MODE` อ่านใน `lib/rules.ts` ทำให้ผิดที่ค่าขอบ 3 กติกาในกลุ่มนี้ | ดู [BUGS-SECRET.md](BUGS-SECRET.md) | 1 |

V2–V5: ถูกครบ 3 จุดได้ 2 · ผิด 1 จุดได้ 1 · ผิดตั้งแต่ 2 จุดได้ 0 · V13 ได้ส่วนละ 1 · ข้ออื่นต้องผ่านทุกเงื่อนไขในแถว

---

## 11. โหมดจำลองเทียบโหมด GPU

| เรื่อง | โหมดจำลอง (`AI_MODE=mock`) | โหมด GPU (`AI_MODE=gpu`) |
|---|---|---|
| ใช้เมื่อ | พัฒนา · ระยะ D · ชุดทดสอบของผู้สอน (หมวด V) | ระยะ C (ขั้น C1 ส่ง 10 รายการแรกของ `ORDER` ผ่านเว็บ · GIF ฉาก GPU) |
| เว็บ + PostgreSQL + Dispatcher | เครื่องเรา | เครื่องเรา (เหมือนเดิมทุกบรรทัด) |
| `AI_BASE_URL` | `http://nginx:8080` | ที่อยู่สาธารณะของพอร์ต 8080 บนเครื่องที่เช่า |
| `AI_API_KEY` | `mock-local-key` ใน `.env.example` · container `nginx` รับเป็น env แล้วแทนค่าใน template | ค่าสุ่มยาวใน `.env` (ไม่ commit) ตรงกับ `/etc/nginx/hw_api_key.conf` บนเครื่องที่เช่า (สร้างด้วย `cluster.sh key` · ไม่ commit) |
| NGINX | container `nginx` (`nginx/templates/default.conf.template`) · ล็อกที่ `hw/app/logs/` | บนเครื่องที่เช่า (`ai/serve/nginx*.conf`) · ล็อกที่ `/root/hw/results/serving/` |
| upstream | `mock-ai-0` → `127.0.0.1:8001` · `mock-ai-1` → `127.0.0.1:8002` | vLLM GPU 0 `127.0.0.1:8001` · GPU 1 `127.0.0.1:8002` |
| คำตอบ | จากส่วนนำ · ร่าง `x` × `reply_len` · logprob ที่ทำให้ได้ `conf_pct` ตามส่วนนำ | Qwen3-4B + LoRA `triage` · logprobs จริง |
| กติกาสถานะ | `lib/rules.ts` | `lib/rules.ts` (ไฟล์เดียวกัน) |
| `build-stamp` | `hw-7b-rt7t0a · mock · <commit> · <UTC>` | `hw-7b-rt7t0a · gpu · <commit> · <UTC> · vast <instance id>` |
| ค่าใช้จ่าย | ไม่มี | ค่าเช่า GPU |

---

## 12. NGINX (2 ไฟล์ · กติกาเดียวกัน)

**โหมดจำลอง** · `hw/app/nginx/templates/default.conf.template` (template ของ image `nginx:1.27-alpine` · image แทนค่า `${AI_API_KEY}` จาก environment ของ container ตอนเริ่ม จึงไม่มี key ในไฟล์ที่ commit)

```nginx
log_format hw '$request_id|$msec|$upstream_addr|$upstream_response_time|$request_time|$status|$request_method|$uri|hw-7b-rt7t0a';

upstream ai_backend {
    zone ai_backend 64k;                                   # ตัวนับ least_conn และสถานะ failover ใช้ร่วมกันทุก worker process
    least_conn;
    server 127.0.0.1:8001 max_fails=1 fail_timeout=30s;    # GPU 0 · mock-ai-0
    server 127.0.0.1:8002 max_fails=1 fail_timeout=30s;    # GPU 1 · mock-ai-1
    keepalive 32;
}

server {
    listen 8080;
    access_log /var/log/hw/nginx_access.log hw;            # mount ออกมาเป็น hw/app/logs/nginx_access.log
    error_log  /var/log/hw/nginx_error.log warn;
    client_max_body_size 32m;
    add_header X-Request-Id $request_id always;
    add_header X-Upstream   $upstream_addr always;

    location = /nginx-health { access_log off; return 200 "ok\n"; }

    location / {
        if ($http_authorization != "Bearer ${AI_API_KEY}") { return 401; }
        proxy_pass http://ai_backend;
        proxy_http_version 1.1;
        proxy_set_header Connection "";
        proxy_set_header X-Request-Id $request_id;
        proxy_buffering off;                               # ส่ง chunk SSE ต่อทันที
        proxy_cache off;
        proxy_connect_timeout 2s;
        proxy_send_timeout 65s;
        proxy_read_timeout 65s;
        proxy_next_upstream error timeout non_idempotent;
    }
}
```

**โหมด GPU** · `hw/app/ai/serve/nginx.conf` (แบบที่ 3) · `nginx_c1.conf` · `nginx_c2.conf` · เริ่มด้วย `serve/cluster.sh` · ต่างจากข้างบนดังนี้: ล็อกที่ `/root/hw/results/serving/nginx_access.log` และ `nginx_error.log` · upstream `ai_backend` ไม่มี `keepalive` · ในบล็อก `server` มี `include /etc/nginx/hw_api_key.conf;` แล้ว `location /` ตรวจ `if ($hw_api_key = "") { return 503; }` และ `if ($http_authorization != "Bearer $hw_api_key") { return 401; }` · `proxy_hide_header X-Request-Id` / `X-Upstream` ของ upstream · `gzip off` · `proxy_send_timeout 120s` · `proxy_read_timeout 120s` · `proxy_next_upstream_tries 2`

| ค่า | ทำไม |
|---|---|
| `least_conn` + `zone` | คำขอแบบสตรีมยาวไม่เท่ากัน ส่งไป replica ที่มีการเชื่อมต่อค้างน้อยกว่า · `zone` ให้ทุก worker process ของ NGINX เห็นตัวนับและสถานะ failover ชุดเดียวกัน |
| `proxy_buffering off` | ไม่ให้ NGINX เก็บ chunk ไว้ก่อน · TTFT ที่วัดได้จึงเป็นของโมเดลจริง |
| `proxy_next_upstream error timeout non_idempotent` | ต่อ upstream ไม่ได้ (เช่น `mock-ai-1` ถูกหยุด) NGINX ลองอีกตัวทันทีแม้เป็น POST · ไม่รวม `http_500` เพื่อให้ `poison`/`fail2` ส่งถึง Dispatcher และ G5 เป็นผู้ลองซ้ำ |
| `max_fails=1 fail_timeout=30s` | ล้มครั้งเดียวพัก upstream นั้น 30 วินาที (ค่าเริ่มต้นของบทเรียนแทร็ก B) · ต้องรายงานใน `SERVING.md` · ผลต่อชุดทดสอบ: หลัง TC-FO-1 ต้องรอ 30 วินาทีก่อนตรวจการกระจายงานอีกครั้ง |
| key · โหมดจำลอง | `${AI_API_KEY}` ใน template ถูกแทนค่าตอนเริ่ม container จาก `AI_API_KEY` ใน `.env` (ค่าเริ่มต้น `mock-local-key`) |
| key · โหมด GPU | `/etc/nginx/hw_api_key.conf` (`set $hw_api_key "<key>";` · `chmod 600`) สร้างด้วย `bash serve/cluster.sh key` จาก `~/.hw_api_key` · **ไม่ commit** (repository มีแค่ `serve/hw_api_key.conf.example` ที่เป็นตัวยึด) · ไม่มีไฟล์หรือค่าว่าง → `503` |
| `log_format hw` | ช่องสุดท้ายเป็น `hw-7b-rt7t0a` · ไฟล์เดียวต่อเนื่อง ห้ามหมุนไฟล์ · `X-Request-Id` ในไฟล์ผลพบในล็อก 1 : 1 |

แบบที่ 1 (`nginx_c1.conf`) และแบบที่ 2 (`nginx_c2.conf`) มี `server 127.0.0.1:8001` บรรทัดเดียว · แบบที่ 3 (`nginx.conf`) มีทั้ง 2 บรรทัด

---

## 13. ฝั่งเครื่องที่เช่า (`hw/app/ai/`)

| ส่วน | รายละเอียด |
|---|---|
| `common/prompt.py` | `SYSTEM_PROMPT` (11 หมวด · 27 เจตนา · สั่งตอบ JSON `category` → `intent` → `reply`) และ `build_messages(text)` · ใช้ร่วมกันโดย train · eval · loadgen · เขียนลง `results/train/prompt.md` |
| `train/` | Dataset `bitext/Bitext-customer-support-llm-chatbot-training-dataset` split `train` · กองเทรน i mod 10 = 0–7 · กอง validation i mod 10 = 8 · **ห้ามใช้ i mod 10 = 9** · ชุดเทรน 8,000 แถว = `sorted(random.Random(2785623519).sample(กองเทรน, 8000))` · validation 800 แถวด้วยวิธีเดียวกัน · คำตอบเป้าหมาย `{"category", "intent", "reply": response ตัดเหลือ 300 ตัวแรก}` · QLoRA บน `Qwen/Qwen3-4B-Instruct-2507` · ช่วง `train` ≤ 60 นาที · เขียน `train-log.csv` · `val-log.csv` · `train-config.json` ขณะรัน · adapter ใน `results/train/weights/` → Release `adapter.tar.gz` |
| `serve/` | vLLM 1 replica ต่อ GPU: `CUDA_VISIBLE_DEVICES=<g> vllm serve Qwen/Qwen3-4B-Instruct-2507 --port <8001\|8002> --enable-lora --lora-modules triage=<adapter dir> --max-lora-rank <r> --gpu-memory-utilization 0.90 --max-num-seqs <1 หรือ 256>` · `c1` = GPU 0 `--max-num-seqs 1` · `c2` = GPU 0 `--max-num-seqs 256` · `c3` = 2 replica หลัง NGINX |
| `eval/` | ส่งชุดวัดผลลับ 200 ข้อความไป `http://127.0.0.1:8080` ตาม `ORDER = sorted(ids, key=sha256(f"rt7t0axiapsj:{id}"))` · 1 คำขอต่อ 1 ข้อความ · พร้อมกัน 4 · 2 รอบ: `model` = `Qwen/Qwen3-4B-Instruct-2507` → `baseline_predictions.jsonl` · `triage` → `predictions.jsonl` · `answer` และ `conf_pct` คิดด้วยกติกาเดียวกับหัวข้อ 6.6 · ล้มเหลวบันทึก `error` และ `answer = null` ไม่ส่งซ้ำ |
| `tests/` | `python -m pytest` ใน `hw/app/ai` · ซ้อม **แบบออฟไลน์** ไม่ต้องมี GPU: เตรียมข้อมูลและ split · helper ของการเทรน · prompt ตรงกับเว็บ · ตัวแปลงคำตอบ (`common/parse.py`) · กติกา · eval / loadgen แบบสตรีม / summary / failover กับ vLLM ปลอม (`fake_vllm.py`) · ชุดทดสอบเว็บเรียกเป็น TC-AI-1 |
| `loadgen/` | closed-loop think time 0 · `stream: true` · `temperature: 0` · `max_tokens: 256` · `stream_options.include_usage` · ผู้ใช้ `u` คำขอ `j` ใช้ `ORDER[(u + j) % 200]` · ขั้น N = 1, 2, 4, 8, 16, 32, 64, 128, 256, 512 · warm-up 10 + วัด 60 วินาที · เขียน `loadgen_raw.jsonl` (`ttft_ms` · `speed_tps` จาก `t_start` · `t_first` · `t_end` · `completion_tokens` · `stream_broken`) · Failover 90 วินาทีหยุดพอร์ต `8002` ที่วินาทีที่ 30 |

---

## 14. ความปลอดภัยและความเป็นส่วนตัว

| เรื่อง | การออกแบบ |
|---|---|
| ข้อความลูกค้าไม่ออกนอกระบบ | Dispatcher เรียกได้เฉพาะ `AI_BASE_URL` · NGINX upstream ทุกตัวเป็น `127.0.0.1` · ไม่มีการเรียก API ภายนอก · ชุดวัดผลลับอยู่บนเครื่องที่เช่าเท่านั้น commit แค่ `manifest.csv` |
| key ของเครื่องประมวลผล | ทุกคำขอมี `Authorization: Bearer` · NGINX ตอบ `401` ถ้าไม่ตรง · key อยู่ใน `.env` (ไม่ commit · `.gitignore`) · โหมดจำลองแทนค่าใน template ตอนเริ่ม container · โหมด GPU อยู่ใน `/etc/nginx/hw_api_key.conf` บนเครื่องที่เช่า (ไม่ commit) · อ่านเฉพาะใน server code (route handler · Dispatcher) ไม่ใช้ `NEXT_PUBLIC_*` · ไม่แสดงใน `build-stamp` หรือข้อความ error |
| เจ้าหน้าที่ไอทีไม่เห็นข้อความลูกค้า | `admin1` เข้าได้เฉพาะ `/telemetry` ซึ่งแสดงแค่ตัวนับและที่อยู่ upstream · `/results` · `/items/<id>` · SSE · CSV ตอบ `403` หรือพากลับ `/login` |
| แยกทีม | ทุก query ของ staff มี `WHERE unit = $session.unit` · `/items/<id>` ของอีกทีม → `/login?denied=1` · SSE ของอีกทีม → `403` ก่อนส่งข้อมูลใด |
| บัญชีและ session | รหัสผ่านเป็น scrypt hash · cookie `hw_session` HttpOnly · SameSite=Lax · token สุ่ม 32 ไบต์ |
| ป้องกันข้อมูลเสียหาย | ส่งชุดทั้งชุดในธุรกรรมเดียว · `overrides` append-only · `original_status` เขียนครั้งเดียวตอนได้ผล |
| ไม่มีความลับใน repository | ไม่มี `.env` · token · storage state ของ Playwright ในทุก branch · template และ `nginx*.conf` ที่ commit ไม่มี key จริง |

---

## 15. การตีความที่เลือก (ให้โค้ดตรงกับเอกสาร)

| เรื่อง | สิ่งที่เลือก | เหตุผล |
|---|---|---|
| ขึ้นบรรทัดท้ายกล่องข้อความ (G1 · G2) | แปลง CRLF และ CR เดี่ยวเป็น LF · ตัด LF **ตัวเดียว** ท้ายข้อความ · บรรทัดว่างอื่นทุกบรรทัด (รวมบรรทัดที่มีแต่ช่องว่าง หรือมีแต่ส่วนนำ) ปฏิเสธทั้งชุด | Enter หลังข้อความสุดท้ายเป็นนิสัยปกติของผู้ใช้ ไม่ใช่ข้อความที่ 31 · บรรทัดว่างที่เหลือคือข้อความยาว 0 ตัวอักษร (G2) |
| ส่วนนำของโหมดจำลอง | เว็บตัดด้วย `^\[\[[^\]]*\]\] ?` ก่อนคิด L และเพดาน 500 · mock อ่านค่าด้วย `^\[\[([^:\]]+):(\d+):(\d+)\]\]` | ส่วนนำไม่ใช่ข้อความลูกค้า · regex ของเว็บกว้างกว่าเพื่อไม่นับส่วนนำรูปใดก็ตาม |
| ชนิดของ `text` | `POST /api/batches` รับ `text` ที่เป็นสตริง JSON เท่านั้น (อื่นได้ `400`) | กันการส่ง array หรือตัวเลขแล้วแปลงเป็นข้อความโดยไม่ตั้งใจ |
| รูปแบบคำตอบของโมเดล | `JSON.parse(text.trim())` ทั้งข้อความต้องเป็น JSON object เดียว · ไม่ตัด code fence หรือข้อความรอบนอก | prompt สั่งห้ามไว้ชัด · กติกาเดียวกับสคริปต์วัดผล (`common/parse.py`) ผลบนเว็บและใน `predictions.jsonl` จึงตรงกัน |
| `conf_pct` | `floor(exp(Σ logprob) × 100)` ของ token ที่ทับค่า `category` · ไม่บวก epsilon · ไม่มี token ทับค่า = ครั้งนั้นล้มเหลว | ตรงสูตรของโจทย์ · ห้ามเดาความมั่นใจเมื่อไม่มีข้อมูล |
| งบ 3 ครั้งของ G5 เมื่อ web เริ่มใหม่ | เก็บ `attempts` ก่อนเรียกทุกครั้ง · ตอนเริ่มคืน `PROCESSING` เป็น `QUEUED` · loop เริ่มที่ `attempts + 1` | ไม่มีรายการใดถูกส่งเกิน 3 ครั้ง · ไม่มีรายการค้าง `PROCESSING` |
| `data-seq` ของรายการที่ถูกหยิบซ้ำ | `seq_counter` และ `urgent_streak` เปลี่ยนเฉพาะการหยิบครั้งแรก · รายการที่ถูกคืนคง `seq` เดิม | `data-seq` = ลำดับการหยิบครั้งแรกตามนิยามของโจทย์กลาง |
| การอ่านหัวคิวของ G4 | หัวคิวด่วนและปกติอ่านใน `SELECT DISTINCT ON (urgent)` คำสั่งเดียวขณะถือ lock ของ `dispatcher_state` | 2 คำสั่งแยกกันอาจเห็นคนละ snapshot แล้วตัดสิน "มีปกติรอ" ผิด |
| จำนวน worker | `DISPATCH_CONCURRENCY` ค่าเริ่มต้น 32 · pool ฐานข้อมูล 40 | คำขอสตรีมใช้เวลานาน (~1.4 วินาทีใน mock) · 30 ข้อความเริ่มพร้อมกันได้ทั้งหมด |
| เหตุการณ์ SSE | event มีชื่อ `snapshot` · `attempt` · `draft` · `done` · `ping` (ทุก 15 วินาที) | เบราว์เซอร์แยกการล้างร่างของครั้งที่ล้ม (`attempt`) ออกจากร่างที่ยาวขึ้น (`draft`) ได้ |
| สถิติ upstream | นับคำตอบเมื่อ upstream ตอบ HTTP จริง (ไม่ใช่ 502/504) · คำตอบที่ไม่ใช่ 200 เป็น `fail` · `down` เมื่อผลล่าสุดล้ม หรือไม่ตอบ HTTP ใน 30 วินาที (`last_resp_at`) ขณะตัวอื่นตอบ · ใช้เฉพาะค่า `host:port` | `500` ของ `poison` แปลว่าเครื่องยังตอบได้แต่คำขอล้ม · ชื่อกลุ่ม upstream ไม่ใช่ upstream จริง (ผลสำรวจ B-4) |
| เป้าหมายของการแก้ผล | แก้ได้เฉพาะแถว `OK` `WARN` `ALERT` `INVALID` · `ERROR` แก้ไม่ได้ (`409`) · `status`/`reason` ต้องเป็นสตริง JSON | `ERROR` ไม่มีผลของโมเดลให้ตัดสิน และไม่นับในอัตราปกติ |
| วันที่ของรายงาน | ไม่ส่ง `date` → วันนี้ (Asia/Bangkok) · วันที่ไม่จริงหรือรูปแบบผิด → `400` | `2026-02-30` ไม่ถูกเลื่อนเป็นวันอื่นเงียบ ๆ |
| ตัวช่วยบนหน้าเว็บ (FR-19) | `result-filter` กรองฝั่งเบราว์เซอร์ ค่าเริ่มต้น "ทั้งหมด" · `reply-copy` ใช้ได้เมื่อได้สถานะสุดท้ายแล้ว | ไม่เปลี่ยนจำนวน `result-row` ที่ชุดทดสอบของผู้สอนเห็น · ไม่คัดลอกร่างที่ยังไม่จบ |
