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
| Dispatcher | ใน Node process เดียวกับ `web` (เริ่มจาก `instrumentation.ts` · `register()` เมื่อ `NEXT_RUNTIME === 'nodejs'`) | async worker `DISPATCH_CONCURRENCY` ตัว (ค่าเริ่ม 8) | หยิบงานตาม G4 · เรียก NGINX แบบสตรีม · ลองซ้ำ G5 · บันทึกผล · ส่งร่างเข้า event bus |
| `db` | เครื่องเรา | `postgres:16` | บัญชี · session · ชุด · รายการ (Outbox) · ประวัติแก้ผล · สถานะ Dispatcher · สถิติ upstream |
| `nginx` | โหมดจำลอง: container บนเครื่องเรา · โหมด GPU: เครื่องที่เช่า | NGINX พอร์ต **8080** | ตรวจ `Authorization: Bearer` · `least_conn` · `proxy_buffering off` · Passive Failover · แนบ `X-Request-Id` · `X-Upstream` · ล็อก `hw` |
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
│   ├── lib/rules.ts          กติกา R1–R4 · G7 · ค่าคงที่ของ G1–G3 · G6 · G8 · BUG_MODE (แหล่งเดียว)
│   ├── lib/dispatcher/       picker (G4) · worker (G5) · client สตรีมไป NGINX · ตัวแปลงคำตอบ
│   ├── lib/bus.ts            event bus ใน process (globalThis)
│   ├── app/api/batches/route.ts          POST ส่งชุด (G1 · G2 · G3 · G6)
│   ├── app/api/items/[id]/stream/route.ts SSE คำตอบร่าง
│   └── app/(pages)           /login /submit /results /items/[id] /report /telemetry
├── nginx/                    nginx.conf (ไม่มี key) · สคริปต์สร้างไฟล์ include ของ key ตอนเริ่ม container
├── mock-ai/                  ตัวประมวลผลจำลอง (สตรีม SSE)
├── logs/                     nginx_access.log · nginx_error.log ของโหมดจำลอง (mount ออกมานอก container)
├── dashboard/                Live Training Dashboard
└── ai/                       common/prompt.py · train/ · serve/ · eval/ · loadgen/ (รันบนเครื่องที่เช่า)
```

---

## 2. Architecture Diagram (Mermaid 1/4)

```mermaid
flowchart LR
    subgraph LOCAL["เครื่องเรา · docker compose"]
        B["เบราว์เซอร์ · staff1 staff2 reviewer1 admin1"]
        subgraph WEBSVC["service web · Node.js process เดียว · พอร์ต 3430"]
            W["Next.js 15 · หน้าเว็บ + API + lib/rules.ts"]
            D["Dispatcher 8 workers · picker G4 · ลอง 3 ครั้ง G5"]
            BUS["event bus ใน process · globalThis"]
        end
        PG[("service db · PostgreSQL 16 · items เป็น Outbox")]
    end
    subgraph MOCK["โหมดจำลอง AI_MODE=mock · compose เดียวกัน"]
        MN["service nginx :8080 · least_conn · proxy_buffering off"]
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
    D <-->|"picker FOR UPDATE SKIP LOCKED"| PG
    D -->|"reply ที่ยาวขึ้น + ttft_ms"| BUS
    BUS -->|"subscribe ตาม item id"| W
    D -->|"POST /v1/chat/completions stream"| MN
    D -->|"POST /v1/chat/completions + Bearer key"| GN
    MN -->|"least_conn"| M0
    MN -->|"least_conn"| M1
    GN -->|"least_conn"| V0
    GN -->|"least_conn"| V1
```

- Dispatcher เรียก `AI_BASE_URL` ที่ตั้งใน `.env` เพียงที่เดียว · โหมดจำลองชี้ `http://nginx:8080` · โหมด GPU ชี้ที่อยู่สาธารณะของพอร์ต 8080 บนเครื่องที่เช่า (เปลี่ยนทุกครั้งที่เช่า)
- `mock-ai-*` ใช้ network namespace ของ `nginx` จึงอยู่ที่ `127.0.0.1:8001` และ `127.0.0.1:8002` เหมือนฝั่ง GPU ทุกตัวอักษร · `nginx.conf` ชุดเดียวใช้ได้ทั้ง 2 โหมด และค่า `X-Upstream` ที่หน้า `/telemetry` เหมือนกัน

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
        int resp_count
        timestamptz last_ok_at
        timestamptz last_fail_at
        text last_result "ok or fail"
    }
```

| ตาราง | หมายเหตุการใช้งาน |
|---|---|
| `items` | **Outbox** = แถว `status = 'QUEUED'` · `id` (bigserial) คือลำดับที่รับ ใช้เรียง FIFO · `position` = ลำดับบรรทัดในชุด (เริ่ม 1) ใช้เป็น `data-item` · `content_text` เก็บบรรทัดหลังตัดช่องว่างหัวท้ายรวมส่วนนำ (ถ้ามี) · `seq` ตั้งครั้งเดียวตอนหยิบ (`COALESCE`) · `status` เปลี่ยนได้ด้วยการแก้ผล `original_status` ไม่เปลี่ยน · `submit_date = (now() AT TIME ZONE 'Asia/Bangkok')::date` ตอน INSERT · ดัชนี `(status, urgent, id)` และ `(submit_date, unit)` |
| `overrides` | append-only (ไม่มี UPDATE/DELETE) เก็บป้ายก่อนแก้ ป้ายใหม่ เหตุผล ผู้แก้ เวลา |
| `dispatcher_state` | 1 แถว (`id = 1`) · ใช้ `SELECT … FOR UPDATE` เป็นจุดล็อกของ picker · เก็บ `paused` · `seq_counter` · `urgent_streak` |
| `upstream_stats` | 1 แถวต่อ upstream · อัปเดตจาก `X-Upstream` ของทุกคำตอบ · ใช้คิด `data-state` และ `data-count` |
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
    W-->>S: SSE snapshot แรก reply ว่าง
    D->>DB: picker tx · FOR UPDATE dispatcher_state · SKIP LOCKED
    DB-->>D: รายการเป็น PROCESSING ได้ seq
    loop ครั้งที่ k = 1 ถึง 3 หยุดเมื่อสำเร็จ
        D->>DB: attempts = k
        D->>N: POST /v1/chat/completions · Bearer key · X-Attempt k
        N->>AI: least_conn เลือก 8001 หรือ 8002
        alt HTTP 200
            AI-->>N: SSE chunk ทีละส่วน
            N-->>D: chunk + X-Request-Id + X-Upstream
            D->>BUS: reply ที่ยาวขึ้น + ttft_ms
            BUS-->>W: update ของ item ID
            W-->>S: SSE update · reply-draft ยาวขึ้น
            AI-->>N: usage chunk แล้ว data DONE
            N-->>D: จบสตรีม
        else ไม่ใช่ 200 · ต่อไม่ได้ · เกิน 60 วินาที · สตรีมขาด · JSON เสีย
            N-->>D: ครั้งนี้ล้มเหลว
            D->>D: รอ 300 ms
        end
    end
    alt มีครั้งที่สำเร็จ
        D->>D: answer + conf_pct จาก logprobs แล้ว rules R1 ถึง R4 + G7
        D->>DB: UPDATE status · original_status · answer · raw · reply · ttft_ms · upstream · request_id
    else ล้มเหลวครบ 3 ครั้ง
        D->>DB: UPDATE status และ original_status เป็น ERROR · answer null
    end
    D->>DB: upsert upstream_stats จาก X-Upstream
    D->>BUS: done + สถานะสุดท้าย
    W-->>S: event done · item-status แสดงสถานะสุดท้าย
```

---

## 5. State Diagram ของ 1 รายการ รวมการแก้ผล (Mermaid 4/4)

```mermaid
stateDiagram-v2
    [*] --> QUEUED : รับทั้งชุดเมื่อผ่าน G1 G2 G3 G6
    QUEUED --> PROCESSING : picker หยิบตาม G4 ได้ seq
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
    ERROR --> OVERRIDE : หัวหน้ากะแก้ผล
    OVERRIDE --> OK : เหตุผล ≥ 10 ตัวอักษร
    OVERRIDE --> WARN : เหตุผล ≥ 10 ตัวอักษร
    OVERRIDE --> ALERT : เหตุผล ≥ 10 ตัวอักษร
    OVERRIDE --> INVALID : เหตุผล ≥ 10 ตัวอักษร
    note right of PROCESSING : ระหว่างนี้คำตอบร่างสตรีมไปที่ reply-draft
    note left of QUEUED : ชุดที่ถูกปฏิเสธไม่มีแถวใดเกิดขึ้น
```

- สถานะสุดท้าย = `OK` · `WARN` · `ALERT` · `INVALID` · `ERROR` · การแก้ผลเปลี่ยน `status` เท่านั้น `original_status` คงค่าแรกที่ระบบคิด และทุกครั้งเพิ่ม 1 แถวใน `overrides`
- รายการ `ERROR` ไม่ถูกส่งซ้ำโดยอัตโนมัติอีก · เจ้าหน้าที่ส่งบรรทัดนั้นใหม่ได้ ซึ่งเป็นรายการใหม่ (`id` · `seq` ใหม่ `attempts` เริ่มนับใหม่)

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
- `SYSTEM_PROMPT`: ข้อความเดียวกับ `hw/app/ai/common/prompt.py` (`SYSTEM_PROMPT` · `build_messages(text)`) ที่ใช้เทรน Baseline วัดผล และยิงโหลด · มีรายชื่อ 11 หมวด 27 เจตนา และสั่งให้ตอบ JSON 1 ก้อน `{"category": ..., "intent": ..., "reply": ...}` ตามลำดับนี้ **ไม่ขอให้โมเดลพิมพ์ความมั่นใจ** · เว็บใช้สำเนาที่ตรงกันทุกตัวอักษร และบันทึกใน `results/train/prompt.md`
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

### 6.6 การแปลงสตรีมเป็นผล (`web/lib/dispatcher`)

1. **เวลา:** `t_send` = ก่อนเรียก `fetch` · `t_first` = เวลาที่ได้ chunk แรกที่ `delta.content` ไม่ว่าง · `ttft_ms = max(1, round(t_first − t_send))` (จำนวนเต็ม ms) · ส่ง `ttft_ms` เข้า event bus ทันทีที่รู้
2. **ข้อความ:** ต่อ `delta.content` ทุก chunk ตามลำดับเป็น `text` · ระหว่างทางหาตำแหน่ง `"reply"\s*:\s*"` แล้วถอดสตริง JSON ที่ตามมาจนถึงเครื่องหมายคำพูดปิดหรือจนสุดข้อความที่มี (รองรับ `\"` `\\` `\n` `\uXXXX`) · ทุกครั้งที่ร่างยาวขึ้นส่ง `{reply, ttft_ms}` เข้า event bus
3. **logprobs พร้อมช่วงตัวอักษร:** ต่อ `logprobs.content[].token` ตามลำดับ บันทึกช่วง `[start, end)` ของแต่ละ token ในข้อความที่ต่อแล้ว
4. **แปลง JSON เมื่อได้ `[DONE]`:** ตัดช่องว่างหัวท้ายและ code fence ถ้ามี · ใช้ข้อความตั้งแต่ `{` ตัวแรกถึง `}` ตัวสุดท้าย · `JSON.parse` ต้องได้ object ที่ `category` · `intent` · `reply` เป็น string ทั้ง 3 ช่อง · ไม่ได้ = **แปลงไม่ได้** (ครั้งนั้นล้มเหลว)
5. **`answer`:**
   - `category` = `upper(trim(category))` (ค่านอก 11 หมวดเก็บตามจริง ให้ R4 ตัดสิน ไม่ถือว่าล้มเหลว)
   - `intent` = `lower(trim(intent))`
   - `conf_pct` = ⌊exp(Σ logprob ของทุก token ที่ช่วง `[start, end)` **ทับ** ช่วงตัวอักษรของค่า `category`) × 100⌋ แล้วจำกัดในช่วง 0–100 · ช่วงของค่า = ตัวอักษรระหว่างเครื่องหมายคำพูดหลัง `"category":` ตัวแรกในข้อความ · ไม่มี token ใดทับช่วงนี้ (ไม่มี logprobs) = แปลงไม่ได้
   - `reply_len` = จำนวน code point ของ `trim(reply)` (`Array.from(s.trim()).length`)
6. **`raw`:** `{"text": <ข้อความเต็ม>, "logprobs": [{"token", "logprob"} ของ token ที่ทับค่า category ตามลำดับ], "completion_tokens": <จาก usage chunk>}` ตาม schema แทร็ก B ของ `predictions.jsonl`

**ตัวอย่างคิด `conf_pct` จากสตรีมใน 6.5:** ข้อความต้นคือ `{"category": "REFUND", …` · ค่า `REFUND` อยู่ที่ตัวอักษร `[14, 20)` · token และช่วง: `{"` `[0,2)` · `category` `[2,10)` · `":` `[10,12)` · ` "` `[12,14)` · `REF` `[14,17)` · `UND` `[17,20)` · `",` `[20,22)` · token ที่ทับคือ `REF` และ `UND` · Σ logprob = −0.0213 + (−0.0009) = −0.0222 · exp = 0.97804 · ×100 = 97.80 → **`conf_pct` = 97** · ถ้า tokenizer รวมเครื่องหมายคำพูดกับค่าเป็น token เดียว เช่น ` "REF` `[12,17)` token นั้นก็ทับช่วง จึงถูกนับด้วย

### 6.7 สิ่งที่นับว่า "ครั้งนี้ล้มเหลว" และ timeout

| เหตุ | ตัวอย่าง | ผล |
|---|---|---|
| ต่อ NGINX ไม่ได้ | `ECONNREFUSED` · DNS · connection reset | ล้มเหลว · ไม่มี `X-Upstream` |
| HTTP ไม่ใช่ 200 | `401` (key ผิด) · `500` (`poison` · `fail2`) · `502` · `503` · `504` | ล้มเหลว · เก็บ `X-Request-Id` · `X-Upstream` ของครั้งนั้น |
| เกินเวลา | ไม่ถึง `data: [DONE]` ภายใน **60,000 ms** นับจาก `t_send` (`AbortController`) | ล้มเหลว |
| สตรีมขาด | การเชื่อมต่อปิดก่อน `data: [DONE]` | ล้มเหลว |
| คำตอบแปลงไม่ได้ | JSON เสีย · ขาดช่อง · ช่องไม่ใช่ string · ไม่มี logprobs ของค่า `category` | ล้มเหลว (`answer = null` ถ้าเป็นครั้งสุดท้าย) |
| **ไม่ใช่** ความล้มเหลว | `category` นอก 11 หมวด · `reply` สั้น · `conf_pct` ต่ำ | สำเร็จ แล้วให้ R1–R4 ตัดสิน |

| ค่าเวลา | ค่า | ที่ตั้ง |
|---|---|---|
| timeout ต่อครั้งของ Dispatcher | 60 วินาที (ถึง `[DONE]`) | `lib/dispatcher` |
| รอก่อนลองครั้งถัดไป | 300 ms | `lib/dispatcher` |
| NGINX `proxy_connect_timeout` | 2 วินาที (ต่อ upstream ไม่ได้รีบไปตัวถัดไป) | `nginx.conf` |
| NGINX `proxy_read_timeout` | 60 วินาที (ระยะห่างระหว่างการอ่าน 2 ครั้ง) | `nginx.conf` |
| NGINX `max_fails` · `fail_timeout` | `1` · `30s` | `nginx.conf` |

### 6.8 ตัวประมวลผลจำลอง (mock) ตอบตาม contract เดียวกัน

- อ่าน `messages[-1].content` · ตัดช่องว่างหัวท้าย · จับส่วนนำด้วย regex `^\[\[([A-Za-z_]+):([0-9]{1,3}):([0-9]{1,4})\]\]( |$)` → `CATEGORY` · `conf_pct` · `reply_len` · ไม่ตรง = `ORDER` · `90` · `120`
- มีคำว่า `poison` ที่ใดในข้อความ → HTTP 500 ทุกครั้ง · มีคำว่า `fail2` → HTTP 500 เมื่อ header `X-Attempt` ≤ 2 · ครั้งที่ 3 ตอบปกติ (ไม่ต้องจำสถานะในตัว mock)
- `intent` = เจตนาแรกของหมวดตามตารางในหัวข้อ 10 ส่วนที่ 3 · หมวดนอก 11 หมวดใช้ `unknown`
- สตรีม: รอ `MOCK_DELAY_MS` (200 ms) → chunk เปิด (`content` ว่าง) → `{"category": "` → token ค่าหมวด 1 token ที่มี `logprob = ln((conf_pct + 0.5) / 100)` (ทำให้ ⌊exp × 100⌋ = `conf_pct` พอดี · token อื่น `logprob = 0.0`) → `", "intent": "<intent>", "reply": "` → ตัวอักษร `x` จำนวน `reply_len` ตัว แบ่ง chunk ละ 10 ตัว ห่างกัน 100 ms → `"}` (`finish_reason: "stop"`) → usage chunk → `data: [DONE]`
- ตัวอย่าง `[[REFUND:75:120]] refund please` → ข้อความเต็ม `{"category": "REFUND", "intent": "check_refund_policy", "reply": "xxx…x"}` (x 120 ตัว) · logprob ของ `REFUND` = ln(0.755) = −0.281038 → `conf_pct` 75 · ร่างยาวขึ้น 12 ครั้ง (10, 20, …, 120)

---

## 7. การออกแบบ Outbox และ Dispatcher (G3 · G4 · G5 · G6)

### 7.1 รับชุด `POST /api/batches` (G1 · G2 · G3 · **G6**)

```ts
// app/api/batches/route.ts (ย่อ)
const lines = parseLines(body.text);              // CRLF → LF · ตัด "\n" ตัวเดียวท้ายกล่อง · split("\n")
if (lines.length < 1 || lines.length > 30)  return bad(400, 'G1', ...);
for (const [i, raw] of lines.entries()) {
  const L = codePoints(stripMockPrefix(raw.trim()).trim());   // ส่วนนำ + ช่องว่าง 1 ตัวไม่นับ
  if (L < 1 || L > 500) return bad(400, 'G2', `บรรทัดที่ ${i + 1} ยาว ${L} ตัวอักษร`);
}
if (body.urgent && lines.length > 5)        return bad(400, 'G3', ...);
await tx(async (c) => {
  await c.query('SELECT pg_advisory_xact_lock(42)');          // ล็อกเดียวของทุกการส่งชุด
  if (!body.urgent) {                                         // ชุดด่วนข้าม G6 ทั้งการนับและการปฏิเสธ
    const P = await c.one(`SELECT count(*)::int FROM items
                           WHERE NOT urgent AND status IN ('QUEUED','PROCESSING')`);
    if (P + n > 200) {                                        // BUG_MODE=1: P + n >= 200 ถูกปฏิเสธ
      const retryAfter = Math.max(60, Math.ceil((P + n - 200) / 8) * 60);
      throw tooMany(429, retryAfter);                         // ROLLBACK · header Retry-After
    }
  }
  const b = await c.one('INSERT INTO batches (...) VALUES (...) RETURNING id');
  for (let i = 0; i < n; i++)                                 // id เพิ่มตามลำดับบรรทัด = FIFO
    await c.query(`INSERT INTO items (batch_id, unit, urgent, position, content_text, status,
                   attempts, received_at, submit_date)
                   VALUES ($1,$2,$3,$4,$5,'QUEUED',0,now(),(now() AT TIME ZONE 'Asia/Bangkok')::date)`, ...);
});
return created(201, { batch_id, item_ids });
```

- **G1 · G2 · G3** ตรวจก่อนเปิดธุรกรรม ผิดข้อใดตอบ `400` ทั้งชุด · ข้อความใน `submit-error` บอกกติกาและเลขบรรทัด · ไม่มีการเขียนฐานข้อมูล
- **G3:** `urgent && n > 5` → ปฏิเสธ · 5 รับ · 6 ปฏิเสธ · ชุดด่วนที่รับแล้วทุกแถวมี `urgent = true` (`data-urgent="true"`)
- **G6:** ตรวจและ INSERT อยู่ใน **ธุรกรรมเดียวที่ถือ `pg_advisory_xact_lock(42)`** จึงไม่มี 2 คำขอที่อ่าน P เดียวกันแล้วรับเกิน 200 พร้อมกัน · P นับรายการปกติทุกหน่วยงานที่ `QUEUED` + `PROCESSING` (picker เปลี่ยน `QUEUED → PROCESSING` ไม่เปลี่ยน P · ได้สถานะสุดท้ายแล้ว P ลดลง) · ตอบ `429` พร้อม header `Retry-After: <วินาที>` และ `submit-error` แสดง "คิวงานปกติเต็ม ลองใหม่อีก N นาที"
- ค่าคงที่ 30 · 500 · 5 · 200 · 8 · 60 อยู่ใน `lib/rules.ts` ที่เดียว หน้า `/submit` ไม่ตรวจซ้ำฝั่งเบราว์เซอร์ (ให้ API เป็นผู้ตัดสินเสมอ)

### 7.2 Picker ตามลำดับ 4 : 1 (**G4**)

ทุก worker หยิบงานผ่านธุรกรรมสั้นนี้ · การล็อกแถว `dispatcher_state` ทำให้ picker ทำงานทีละตัว ค่า `seq_counter` และ `urgent_streak` จึงถูกต้องแม้มี 8 worker

```sql
BEGIN;
SELECT paused, seq_counter, urgent_streak
  FROM dispatcher_state WHERE id = 1 FOR UPDATE;               -- จุด serialize ของ picker ทุกตัว
-- paused = true → COMMIT แล้ว worker พัก 100 ms
SELECT EXISTS (SELECT 1 FROM items WHERE status = 'QUEUED' AND NOT urgent) AS normal_waiting,
       EXISTS (SELECT 1 FROM items WHERE status = 'QUEUED' AND urgent)     AS urgent_waiting;
-- pick_urgent = urgent_waiting AND (urgent_streak < 4 OR NOT normal_waiting)
SELECT id FROM items
 WHERE status = 'QUEUED' AND urgent = $pick_urgent
 ORDER BY id LIMIT 1
   FOR UPDATE SKIP LOCKED;                                     -- ไม่มีแถว → COMMIT แล้วพัก 100 ms
UPDATE dispatcher_state
   SET seq_counter   = seq_counter + 1,
       urgent_streak = CASE WHEN $pick_urgent THEN urgent_streak + 1 ELSE 0 END
 WHERE id = 1 RETURNING seq_counter;                           -- = seq ใหม่
UPDATE items SET status = 'PROCESSING', seq = COALESCE(seq, $new_seq), picked_at = now()
 WHERE id = $id;
COMMIT;
```

| สถานการณ์ | `urgent_streak` ก่อนหยิบ | ปกติรออยู่ | หยิบ |
|---|---|---|---|
| ด่วนติดกัน 3 | 3 | ใช่ | **ด่วน** (3 < 4) → streak 4 |
| ด่วนติดกัน 4 | 4 | ใช่ | **ปกติ** → streak 0 |
| ไม่มีปกติรอ | ≥ 4 | ไม่ | **ด่วน** ต่อได้ไม่จำกัด |
| ไม่มีด่วนรอ | ใด ๆ | ใช่ | ปกติ → streak 0 |

- ในกลุ่มเดียวกันเรียง `ORDER BY id` = ลำดับที่รับ (ชุดที่ส่งก่อน บรรทัดบนก่อน)
- `seq` = `data-seq` ตั้งครั้งเดียวตอนหยิบครั้งแรก · G5 ลองซ้ำใน worker เดิมจึงไม่ใช้เลขใหม่
- ผลกับชุดของ V9 (ปกติ 10 · ด่วน 5 + 5 ส่งระหว่างหยุด): `data-seq` 1–20 = ด่วน 4 · ปกติ 1 · ด่วน 4 · ปกติ 1 · ด่วน 2 · ปกติ 8 (รายละเอียดใน [TEST-DATA.md](TEST-DATA.md) TC-G4-1)

### 7.3 Worker และการลองซ้ำแบบ inline (**G5**)

```ts
// lib/dispatcher/worker.ts (ย่อ) · มี DISPATCH_CONCURRENCY ตัว (ค่าเริ่ม 8)
for (;;) {
  const item = await pickNext();                      // §7.2
  if (!item) { await sleep(100); continue; }
  const gen = globalThis.__hwGen;                     // reset เพิ่มค่านี้
  let ok: Parsed | null = null, lastErr = '';
  for (let k = 1; k <= 3; k++) {                      // ไม่มีครั้งที่ 4
    await db.query('UPDATE items SET attempts = $2 WHERE id = $1', [item.id, k]);
    bus.publish(item.id, { status: 'PROCESSING', attempts: k, reply: '', ttft_ms: null });
    try { ok = await streamOnce(item, k); break; }    // §6 · X-Attempt: k · AbortController 60 s
    catch (e) { lastErr = String(e); if (k < 3) await sleep(300); }
  }
  if (gen !== globalThis.__hwGen) continue;           // มี reset ระหว่างทาง ทิ้งผลนี้
  if (ok) await storeSuccess(item, ok);               // §7.4
  else    await storeError(item, lastErr);            // status = original_status = 'ERROR' · answer = null
  bus.publish(item.id, { done: true, ... });
}
```

- ลองซ้ำ **ใน worker เดิมต่อเนื่อง** ไม่คืนรายการเข้าคิว · `attempts` = ครั้งล่าสุดที่เริ่ม (1–3) · `fail2` จบด้วย `attempts = 3` ผลปกติ · `poison` จบด้วย `ERROR` `attempts = 3` และ NGINX เห็นคำขอของรายการนั้น 3 ครั้งพอดี
- `X-Request-Id` · `X-Upstream` ที่เก็บในแถวเป็นของครั้งสุดท้าย · รายการอื่นในชุดทำงานใน worker อื่นจึงไม่ถูกหน่วง
- ตอนเริ่ม Dispatcher (process เพิ่งเริ่ม) แถวที่ค้าง `PROCESSING` จาก process เก่าถูกตั้งกลับเป็น `QUEUED` (ค่า `seq` เดิมคงไว้ด้วย `COALESCE`)

### 7.4 บันทึกผลและคิดสถานะ (`lib/rules.ts`)

```ts
const MONEY = new Set(['CANCEL', 'REFUND', 'PAYMENT']);
const CATEGORIES = new Set(['ACCOUNT', 'ORDER', 'REFUND', 'CONTACT', 'INVOICE', 'PAYMENT',
                            'FEEDBACK', 'DELIVERY', 'SHIPPING', 'SUBSCRIPTION', 'CANCEL']);
export function rules(a: Answer, item: { content_text: string }): Status {
  const L = codePoints(stripMockPrefix(item.content_text.trim()).trim());
  if (L < 5 || !CATEGORIES.has(a.category)) return 'INVALID';          // R4 (ชนะทุกอย่าง)
  let s: Status = 'OK';
  if (MONEY.has(a.category)) s = a.conf_pct >= 75 ? 'ALERT' : 'WARN';  // R1  (BUG_MODE=1: > 75)
  else if (a.conf_pct < 60) s = 'WARN';                                // R2  (BUG_MODE=1: <= 60)
  if (a.reply_len < 20) s = maxStatus(s, 'WARN');                      // R3  อย่างน้อย WARN
  return s;                                                            // G7: INVALID > ALERT > WARN > OK
}
```

- `storeSuccess`: `UPDATE items SET status = $s, original_status = $s, answer, raw, reply, ttft_ms, upstream, request_id, error = NULL, finished_at = now()` · ฟังก์ชันเดียวกันทั้งโหมดจำลองและโหมด GPU
- `stripMockPrefix` ใช้ regex เดียวกับ mock (หัวข้อ 6.8) ใช้ทั้งตอนตรวจ G2 และตอนคิด L

### 7.5 เส้นทางสตรีมคำตอบร่าง: Dispatcher → event bus → SSE → `reply-draft`

1. **Dispatcher** (§6.6) ส่ง `{status, attempts, reply, ttft_ms}` เข้า `bus.publish(itemId, …)` ทุกครั้งที่ร่างยาวขึ้นหรือรู้ `ttft_ms` · เริ่มครั้งใหม่ (G5) ส่ง `reply: ''` เพื่อล้างร่างของครั้งที่ล้ม · จบแล้วส่ง `done`
2. **event bus** (`lib/bus.ts`): `EventEmitter` ที่เก็บใน `globalThis.__hwBus` (route handler กับ Dispatcher อยู่ใน Node process เดียวกันจึงเห็น object เดียวกัน) · เก็บ snapshot ล่าสุดของรายการที่กำลังทำไว้ใน `Map`
3. **`GET /api/items/<id>/stream`** (route handler `runtime = 'nodejs'` · `dynamic = 'force-dynamic'`)
   - ตรวจสิทธิ์: staff ต้องเป็นหน่วยงานเดียวกับรายการ · reviewer ได้ทุกรายการ · admin → `403` · ไม่มี session → `401`
   - header: `Content-Type: text/event-stream; charset=utf-8` · `Cache-Control: no-cache, no-transform` · `Connection: keep-alive` · `X-Accel-Buffering: no`
   - ส่ง snapshot แรกจากฐานข้อมูล (+ snapshot ใน bus ถ้ากำลังทำ) แล้ว subscribe ส่งทุก update · ถ้ารายการมีสถานะสุดท้ายแล้วส่ง `event: done` ทันทีแล้วปิด · ส่ง comment `: ping` ทุก 15 วินาที · ยกเลิก subscribe เมื่อเบราว์เซอร์ตัดการเชื่อมต่อ

   ```text
   data: {"id":123,"status":"PROCESSING","attempts":1,"reply":"","ttft_ms":204}

   data: {"id":123,"status":"PROCESSING","attempts":1,"reply":"xxxxxxxxxx","ttft_ms":204}

   data: {"id":123,"status":"PROCESSING","attempts":1,"reply":"xxxxxxxxxxxxxxxxxxxx","ttft_ms":204}

   event: done
   data: {"id":123,"status":"OK","original_status":"OK","attempts":1,"reply":"xxxx…x","ttft_ms":204}
   ```

4. **หน้า `/items/<id>`** (client component) เปิด `EventSource('/api/items/<id>/stream')` · ตั้ง `textContent` ของ `data-testid="reply-draft"` = `reply` ทุก event · ตั้ง `data-ttft-ms` เมื่อได้ค่าจำนวนเต็มครั้งแรก · `data-testid="item-status"` มี `data-status` ที่เปลี่ยนตาม event · ได้ `done` แล้วปิด `EventSource`
5. **ค่าที่เก็บถาวร:** ตอนจบ `items.reply` และ `items.ttft_ms` ถูกบันทึก เปิดหน้าหลังจบจึงเห็นร่างเต็มและ `data-ttft-ms` เดิม
6. **ผลที่ตรวจได้ (TC-SSE-1):** mock ส่งร่าง chunk ละ 10 ตัวห่างกัน 100 ms · `reply_len` 120 → `reply-draft` ยาวขึ้น 12 ครั้งก่อน `item-status` เป็น `OK` · `data-ttft-ms` ≈ `MOCK_DELAY_MS` (200) ขึ้นไป

### 7.6 สถานะ upstream สำหรับ `/telemetry`

- ทุกคำตอบที่มี header `X-Upstream`: แยกด้วย `,` · **ทุกที่อยู่ยกเว้นตัวสุดท้าย** = NGINX ต่อไม่ได้ → `last_fail_at = now()` · `last_result = 'fail'` · **ตัวสุดท้าย** = ผู้ตอบ → `resp_count + 1` · `last_ok_at = now()` · `last_result = 'ok'` ยกเว้นสถานะเป็น `502`/`504` (NGINX ต่อไม่ได้) → นับเป็น `fail`
- `data-count` = `resp_count` ตั้งแต่ reset (รวมคำตอบ HTTP 500 ของ `poison` เพราะ upstream ตอบจริง)
- `data-state = "down"` เมื่อ `last_result = 'fail'` **หรือ** upstream นี้ไม่มีคำตอบใน 30 วินาทีล่าสุด ขณะที่ upstream อื่นมี · นอกนั้น `up`
- upstream ที่ตั้งใน env `UPSTREAMS=127.0.0.1:8001,127.0.0.1:8002` แสดงเสมอ (ยังไม่มีคำตอบ = `data-count="0"` · `up`)
- `telemetry-pending` = `SELECT count(*) FROM items WHERE NOT urgent AND status IN ('QUEUED','PROCESSING')` (ค่าเดียวกับ P ของ G6) · หน้า `/telemetry` ดึงข้อมูลใหม่ทุก 2 วินาที

### 7.7 Reset · หยุด/เปิด · การเริ่มระบบ

- `POST /api/test/reset`: `TRUNCATE items, batches, overrides, upstream_stats` (**ไม่** restart id ทำให้ worker ที่ค้างอยู่ UPDATE แถวเก่าไม่โดนแถวใหม่) · `dispatcher_state` → `paused = false` · `seq_counter = 0` · `urgent_streak = 0` · เพิ่ม `globalThis.__hwGen` · ล้าง snapshot ใน bus · บัญชีผู้ใช้คงเดิม · รายการแรกหลัง reset ได้ `data-seq = 1`
- `POST /api/test/dispatcher {"paused": true|false}` ตั้ง `dispatcher_state.paused` (picker อ่านในธุรกรรมที่ล็อกแถวเดียวกัน จึงมีผลกับการหยิบครั้งถัดไปทันที · งานที่หยิบไปแล้วทำต่อจนจบ)
- `start.mjs` ใช้ `schema.sql` (idempotent) และ seed 4 บัญชี (ถ้ายังไม่มี) ก่อนเริ่ม `server.js` · `GET /api/health` ตอบ `200 {"status":"ok"}` เมื่อ query ฐานข้อมูลได้

---

## 8. การแก้ผลและรายงาน

### 8.1 การแก้ผล (G8)

- `POST /api/items/<id>/override` body `{"status": "OK|WARN|ALERT|INVALID", "reason": "..."}` · ไม่ใช่ reviewer → `403` · `reason` หลังตัดช่องว่างน้อยกว่า 10 code point → `400` (`override-error`) · รายการยังไม่มีสถานะสุดท้าย → `409`
- ธุรกรรมเดียว: `INSERT INTO overrides (item_id, from_status, to_status, reason, user_id, username, created_at)` ด้วย `from_status` = `items.status` ปัจจุบัน แล้ว `UPDATE items SET status = $new, overridden = true` · **ไม่แตะ `original_status`**
- หน้า `/results` ของ reviewer มี `override-open` ทุกแถวที่มีสถานะสุดท้าย · กล่องโต้ตอบมี `override-status` (select 4 ค่า) · `override-reason` · `override-submit` · `override-error` · หลังสำเร็จ `data-status` เปลี่ยน `data-original-status` เท่าเดิม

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
- `report-date` เริ่มที่วันนี้ตาม Asia/Bangkok (`Intl.DateTimeFormat('en-CA', {timeZone: 'Asia/Bangkok'})`) · เปลี่ยนวันแล้วโหลดข้อมูลวันนั้น

### 8.3 CSV (G11)

`GET /api/report/csv?date=YYYY-MM-DD` (reviewer) · `Content-Type: text/csv; charset=utf-8` · `Content-Disposition: attachment; filename="report-YYYY-MM-DD.csv"` · ไม่มี BOM · คิดจากฟังก์ชันเดียวกับหน้า `/report` จึงตรงกับ `report-row` ทุกช่อง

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
| หน้า | `/items/<id>` | staff (หน่วยงานตัวเอง) · reviewer | ข้อความลูกค้า หมวด เจตนา ความมั่นใจ `reply-draft` สตรีม |
| หน้า | `/report` | reviewer | รายงานรายวัน + CSV |
| หน้า | `/telemetry` | admin | คิวค้างและสถานะ upstream |
| API | `GET /api/health` | ทุกคน | `200 {"status":"ok"}` |
| API | `POST /api/auth/login` · `POST /api/auth/logout` | ทุกคน · ผู้ที่ล็อกอิน | สร้าง/ลบ session |
| API | `POST /api/batches` | staff | `201` · `400` · `401` · `403` · `429` + `Retry-After` |
| API | `GET /api/items/<id>/stream` | staff (หน่วยงานตัวเอง) · reviewer | SSE `text/event-stream` |
| API | `POST /api/items/<id>/override` | reviewer | `200` · `400` · `403` · `409` |
| API | `GET /api/report/csv?date=` | reviewer | `text/csv` |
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
| `AI_API_KEY` | ค่าตัวอย่างสำหรับโหมดจำลองเท่านั้น | key จริงใส่ใน `.env` ที่ไม่ commit |
| `AI_MODEL` | `triage` | ชื่อ LoRA ที่ vLLM เสิร์ฟ |
| `DISPATCH_CONCURRENCY` | `8` | จำนวน worker |
| `UPSTREAMS` | `127.0.0.1:8001,127.0.0.1:8002` | แถวของ `/telemetry` |

- service ใน `docker-compose.yml`: **`web` · `db` · `nginx` · `mock-ai-0` · `mock-ai-1`** (Dispatcher อยู่ใน process ของ `web` จึงไม่มี service เพิ่ม)
- NGINX โหมดจำลองใช้ `least_conn` + Failover และ `log_format hw` ที่ช่องสุดท้ายเป็น `hw-7b-rt7t0a` เขียนล็อกที่ `hw/app/logs/nginx_access.log` (mount ออกมานอก container)
- ชุด 30 ข้อความได้สถานะสุดท้ายครบภายใน **60 วินาที** (8 worker · mock ใช้ราว 1.4 วินาทีต่อข้อความที่ `reply_len` 120 → ราว 6 วินาที)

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
- **รูปแบบจำลอง:** ข้อความขึ้นต้นด้วย `[[<CATEGORY>:<conf_pct>:<reply_len>]]` ตามด้วยช่องว่าง 1 ตัวและข้อความ เช่น `[[REFUND:90:120]] I want my money back` · ไม่มีส่วนนำ = `ORDER` · `90` · `120` · ส่วนนำและช่องว่างที่ตามมาไม่นับใน L และในเพดาน 500 ตัวอักษร · `reply` = ตัวอักษร `x` จำนวน `reply_len` ตัว · `conf_pct` มาจาก logprob ของ token หมวด = ln((`conf_pct` + 0.5) ÷ 100)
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
| ผล | `/results` | `result-row` (1 แถวต่อ 1 รายการ) · ในแถวมี `override-open` (เฉพาะ reviewer) · ของเรา: `result-open` (ลิงก์ไป `/items/<id>`) |
| แก้ผล | กล่องโต้ตอบ | `override-status` (select: `OK` · `WARN` · `ALERT` · `INVALID`) · `override-reason` · `override-submit` · `override-error` |
| รายละเอียดรายการ (แทร็ก B) | `/items/<id>` | **`reply-draft`** (ข้อความร่างที่ยาวขึ้นระหว่างสตรีม · แอตทริบิวต์ `data-ttft-ms`) · ของเรา: `item-status` (แอตทริบิวต์ `data-status`) |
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

- `/results` แสดงทุกรายการที่ผู้ใช้มีสิทธิ์เห็นในหน้าเดียว **ไม่แบ่งหน้า** (≥ 300 แถว) เรียง `id DESC` (รายการใหม่อยู่บน) · ดึงข้อมูลใหม่ทุก 2 วินาทีระหว่างยังมีรายการ `QUEUED`/`PROCESSING`
- `/report` เปิดมาเป็นวันนี้ตาม Asia/Bangkok · `total` = OK + WARN + ALERT + INVALID + ERROR
- คำขอที่ถูกปฏิเสธแสดงข้อความใน `submit-error` หรือ `override-error` และ **ไม่บันทึกรายการใดในชุดนั้น** · G6 ตอบ HTTP `429` พร้อม `Retry-After` ที่ `POST /api/batches`
- ผู้ใช้ที่ไม่มีสิทธิ์เข้าหน้าใด ถูกพากลับ `/login?denied=1` · API ตอบ `403`

### ส่วนที่ 5 · สิ่งที่ชุดทดสอบของผู้สอนตรวจ (หมวด V · 22 คะแนน · K14) และข้อมูลของเราที่ตรงกัน

| รหัส | ทดสอบอะไร | กติกา | ข้อมูลของ SupportTriage ที่คาดว่าจะใช้ | Test Case ของเรา | คะแนน |
|---|---|---|---|---|---|
| V1 | เปิดระบบ · `/api/health` · ล็อกอิน 4 บัญชี · รหัสผิดเข้าไม่ได้ · รายการปกติได้ `OK` | — | `where is my order` (ไม่มีส่วนนำ) → `OK` | TC-AUTH-1 · TC-MOCK-1 | 1 |
| V2 | R1 ค่าขอบ 3 จุด | R1 | `[[REFUND:74/75/76:120]] refund please` → `WARN` · `ALERT` · `ALERT` | TC-R1-1 ถึง TC-R1-5 | 2 |
| V3 | R2 ค่าขอบ 3 จุด | R2 | `[[ORDER:59/60/61:120]] where is it` → `WARN` · `OK` · `OK` | TC-R2-1 ถึง TC-R2-3 | 2 |
| V4 | R3 ค่าขอบ 3 จุด | R3 | `[[ORDER:90:19/20/21]] where is it` → `WARN` · `OK` · `OK` | TC-R3-1 ถึง TC-R3-3 | 2 |
| V5 | R4 ค่าขอบ 3 จุด | R4 | `help` · `helps` · `help!!` → `INVALID` · `OK` · `OK` | TC-R4-1 ถึง TC-R4-4 | 2 |
| V6 | หลายเงื่อนไขได้สถานะตามลำดับ | G7 | `[[PAYMENT:90:10]] card declined` → `ALERT` · `[[REFUND:90:120]] hi` → `INVALID` | TC-PRI-1 · TC-PRI-2 | 1 |
| V7 | ขนาดชุด 30/31 · ขนาดรายการพอดีขีดจำกัดและเกิน | G1 · G2 | 30 บรรทัดรับ · 31 ปฏิเสธ · 500 ตัวรับ · 501 ตัวหรือบรรทัดว่างปฏิเสธ | TC-G1-* · TC-G2-* | 1 |
| V8 | ชุดด่วน 5 รับ · 6 ปฏิเสธ · `data-urgent` ถูก | G3 | ติ๊ก `submit-urgent` 5 / 6 บรรทัด | TC-G3-* | 1 |
| V9 | หยุด → ปกติ 10 + ด่วน 5 + 5 → เปิด → `data-seq` | G4 | ลำดับ ด่วน 4 · ปกติ 1 · ด่วน 4 · ปกติ 1 · ด่วน 2 · ปกติ 8 | TC-G4-1 | 1 |
| V10 | `fail2` ได้ผลปกติ `data-attempts` 3 · `poison` ได้ `ERROR` 3 · รายการอื่นได้ผลครบ | G5 | ข้อความที่มี `fail2` / `poison` ในชุดเดียวกับข้อความปกติ | TC-G5-1 | 1 |
| V11 | หยุด → ค้าง 200 รับ · ที่ 201 ได้ 429 + `Retry-After: 60` · ด่วนยังรับ | G6 | ปกติ 30 × 6 + 19 + 1 = 200 · อีก 1 → 429 | TC-G6-1 ถึง TC-G6-7 | 1 |
| V12 | สิทธิ์แก้ผล · เหตุผล 9/10/11 · สถานะเดิมยังอยู่ | G8 | `wrong cat` · `wrong cat.` · `wrong label` | TC-G8-* | 1 |
| V13 | อัตราปกติและสีแดงที่ 59.9/60.0/60.1 · ไม่นับ `INVALID` · เปลี่ยนตามการแก้ผล (1) · CSV ตรง `report-row` (1) | G9 · G10 · G11 | OK/WARN = 82/55 · 81/54 · 83/55 | TC-G9-* · TC-G10-* · TC-G11-1 | 2 |
| V14 | `staff2` ไม่เห็น `U1` · `admin1` ส่งงานและแก้ผลไม่ได้ · `staff1` เปิด `/telemetry` ไม่ได้ | G12 | เมทริกซ์สิทธิ์ | TC-G12-* | 1 |
| V15 | ส่ง 30 รายการ → `upstream-row` 2 แถว `data-count` > 0 · `nginx_access.log` มี 2 ที่อยู่ | — | `127.0.0.1:8001` และ `127.0.0.1:8002` | TC-LB-1 | 1 |
| V16 | `docker compose stop mock-ai-1` → รอ 10 วินาที → ส่ง 20 → ไม่มี `ERROR` | — | NGINX ข้ามไป `8001` (`proxy_next_upstream error`) | TC-FO-1 | 1 |
| V17 | `BUG_MODE=1` แล้วชุดทดสอบไม่ผ่าน ≥ 3 กติกา | R1–R4 · G3–G6 | บั๊กที่ R1 (75) · R2 (60) · G6 (200) | ดู [BUGS-SECRET.md](BUGS-SECRET.md) | 1 |

V2–V5: ถูกครบ 3 จุดได้ 2 · ผิด 1 จุดได้ 1 · ผิดตั้งแต่ 2 จุดได้ 0 · V13 ได้ส่วนละ 1 · ข้ออื่นต้องผ่านทุกเงื่อนไขในแถว

---

## 11. โหมดจำลองเทียบโหมด GPU

| เรื่อง | โหมดจำลอง (`AI_MODE=mock`) | โหมด GPU (`AI_MODE=gpu`) |
|---|---|---|
| ใช้เมื่อ | พัฒนา · ระยะ D · ชุดทดสอบของผู้สอน (หมวด V) | ระยะ C (ขั้น C1 ส่ง 10 รายการแรกของ `ORDER` ผ่านเว็บ · GIF ฉาก GPU) |
| เว็บ + PostgreSQL + Dispatcher | เครื่องเรา | เครื่องเรา (เหมือนเดิมทุกบรรทัด) |
| `AI_BASE_URL` | `http://nginx:8080` | ที่อยู่สาธารณะของพอร์ต 8080 บนเครื่องที่เช่า |
| `AI_API_KEY` | ค่าตัวอย่างใน `.env.example` | ค่าสุ่มยาวใน `.env` (ไม่ commit) ตรงกับไฟล์ include ของ NGINX บนเครื่องที่เช่า |
| NGINX | container `nginx` · ล็อกที่ `hw/app/logs/` | บนเครื่องที่เช่า · ล็อกที่ `/root/hw/results/serving/` |
| upstream | `mock-ai-0` → `127.0.0.1:8001` · `mock-ai-1` → `127.0.0.1:8002` | vLLM GPU 0 `127.0.0.1:8001` · GPU 1 `127.0.0.1:8002` |
| คำตอบ | จากส่วนนำ · ร่าง `x` × `reply_len` · logprob ที่ทำให้ได้ `conf_pct` ตามส่วนนำ | Qwen3-4B + LoRA `triage` · logprobs จริง |
| กติกาสถานะ | `lib/rules.ts` | `lib/rules.ts` (ไฟล์เดียวกัน) |
| `build-stamp` | `hw-7b-rt7t0a · mock · <commit> · <UTC>` | `hw-7b-rt7t0a · gpu · <commit> · <UTC> · vast <instance id>` |
| ค่าใช้จ่าย | ไม่มี | ค่าเช่า GPU |

---

## 12. NGINX (ทั้ง 2 โหมด)

```nginx
log_format hw '$request_id|$msec|$upstream_addr|$upstream_response_time|$request_time|$status|$request_method|$uri|hw-7b-rt7t0a';
access_log /root/hw/results/serving/nginx_access.log hw;    # โหมดจำลอง: ไฟล์ใน container ที่ mount ออกมา hw/app/logs/nginx_access.log
error_log  /root/hw/results/serving/nginx_error.log warn;

upstream triage_backend {
    least_conn;
    server 127.0.0.1:8001 max_fails=1 fail_timeout=30s;    # GPU 0 · mock-ai-0
    server 127.0.0.1:8002 max_fails=1 fail_timeout=30s;    # GPU 1 · mock-ai-1
    keepalive 64;
}

server {
    listen 8080;
    client_max_body_size 32m;
    include /etc/nginx/hw_api_key.conf;                    # set $hw_api_key "..."; · ไฟล์นี้ไม่ commit
    add_header X-Request-Id $request_id always;
    add_header X-Upstream   $upstream_addr always;

    location / {
        if ($http_authorization != "Bearer $hw_api_key") { return 401; }
        proxy_pass http://triage_backend;
        proxy_http_version 1.1;
        proxy_set_header Connection "";
        proxy_buffering off;                               # ส่ง chunk SSE ต่อทันที
        proxy_cache off;
        proxy_connect_timeout 2s;
        proxy_read_timeout 60s;
        proxy_next_upstream error timeout non_idempotent;
    }
}
```

| ค่า | ทำไม |
|---|---|
| `least_conn` | คำขอแบบสตรีมยาวไม่เท่ากัน ส่งไป replica ที่มีการเชื่อมต่อค้างน้อยกว่า |
| `proxy_buffering off` | ไม่ให้ NGINX เก็บ chunk ไว้ก่อน · TTFT ที่วัดได้จึงเป็นของโมเดลจริง |
| `proxy_next_upstream error timeout non_idempotent` | ต่อ upstream ไม่ได้ (เช่น `mock-ai-1` ถูกหยุด) NGINX ลองอีกตัวทันทีแม้เป็น POST · ไม่รวม `http_500` เพื่อให้ `poison`/`fail2` ส่งถึง Dispatcher และ G5 เป็นผู้ลองซ้ำ |
| `max_fails=1 fail_timeout=30s` | ล้มครั้งเดียวพัก upstream นั้น 30 วินาที (ค่าเริ่มต้นของบทเรียนแทร็ก B) · ต้องรายงานใน `SERVING.md` |
| `include` ไฟล์ key | `nginx.conf` · `nginx_c1.conf` · `nginx_c2.conf` ที่ commit ไม่มีค่า key จริง · โหมดจำลองสร้างไฟล์นี้ตอนเริ่ม container จาก `AI_API_KEY` |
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
| `loadgen/` | closed-loop think time 0 · `stream: true` · `temperature: 0` · `max_tokens: 256` · `stream_options.include_usage` · ผู้ใช้ `u` คำขอ `j` ใช้ `ORDER[(u + j) % 200]` · ขั้น N = 1, 2, 4, 8, 16, 32, 64, 128, 256, 512 · warm-up 10 + วัด 60 วินาที · เขียน `loadgen_raw.jsonl` (`ttft_ms` · `speed_tps` จาก `t_start` · `t_first` · `t_end` · `completion_tokens` · `stream_broken`) · Failover 90 วินาทีหยุดพอร์ต `8002` ที่วินาทีที่ 30 |

---

## 14. ความปลอดภัยและความเป็นส่วนตัว

| เรื่อง | การออกแบบ |
|---|---|
| ข้อความลูกค้าไม่ออกนอกระบบ | Dispatcher เรียกได้เฉพาะ `AI_BASE_URL` · NGINX upstream ทุกตัวเป็น `127.0.0.1` · ไม่มีการเรียก API ภายนอก · ชุดวัดผลลับอยู่บนเครื่องที่เช่าเท่านั้น commit แค่ `manifest.csv` |
| key ของเครื่องประมวลผล | ทุกคำขอมี `Authorization: Bearer` · NGINX ตอบ `401` ถ้าไม่ตรง · key อยู่ใน `.env` (ไม่ commit · `.gitignore`) และ `hw_api_key.conf` (ไม่ commit) · อ่านเฉพาะใน server code (route handler · Dispatcher) ไม่ใช้ `NEXT_PUBLIC_*` · ไม่แสดงใน `build-stamp` หรือข้อความ error |
| เจ้าหน้าที่ไอทีไม่เห็นข้อความลูกค้า | `admin1` เข้าได้เฉพาะ `/telemetry` ซึ่งแสดงแค่ตัวนับและที่อยู่ upstream · `/results` · `/items/<id>` · SSE · CSV ตอบ `403` หรือพากลับ `/login` |
| แยกทีม | ทุก query ของ staff มี `WHERE unit = $session.unit` · SSE ตรวจหน่วยงานก่อนส่ง snapshot |
| บัญชีและ session | รหัสผ่านเป็น scrypt hash · cookie `hw_session` HttpOnly · SameSite=Lax · token สุ่ม 32 ไบต์ |
| ป้องกันข้อมูลเสียหาย | ส่งชุดทั้งชุดในธุรกรรมเดียว · `overrides` append-only · `original_status` เขียนครั้งเดียวตอนได้ผล |
| ไม่มีความลับใน repository | ไม่มี `.env` · token · storage state ของ Playwright ในทุก branch · `nginx*.conf` ที่ commit ไม่มี key จริง |
