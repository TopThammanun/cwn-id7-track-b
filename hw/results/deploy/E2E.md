# E2E · ขั้น C1 · แทร็ก B `hw-7b-rt7t0a`

ส่ง 10 รายการแรกของ `ORDER` จากชุดวัดผลลับผ่านเว็บบนเครื่องเรา (โหมด GPU) ไปที่ NGINX ของเครื่องที่เช่า (ระบบแบบที่ 3 · 2 replica vLLM หลัง `least_conn`)

| เรื่อง | ค่า |
|---|---|
| ช่วง (`phase`) | `serve` |
| instance Vast.ai | `66797152` · 2× RTX 3090 · Taipei, Taiwan |
| เว็บ | `AI_MODE=gpu` · commit `0058619` · `AI_BASE_URL=http://61.71.33.195:50794` (พอร์ตภายนอกของ 8080) · โมเดล `triage` (LoRA ที่เทรน) |
| ฐานข้อมูลของเว็บ | สร้างใหม่ว่างก่อนเปิดโหมด GPU (`docker compose down -v`) · ไม่มีรายการจากโหมดจำลองค้าง · ชุดนี้เป็นชุดที่ 1 และเป็นชุดเดียวในฉาก |
| ผู้ส่ง | `staff1` (ทีมอีเมล U1) · ชุดที่ 1 ชุดปกติ (ไม่ด่วน) · วาง 10 ข้อความตามลำดับ `ORDER` (1 บรรทัด = 1 ข้อความ) |
| ส่งเมื่อ (UTC) | 2026-12-19T15:48:35.557Z |
| หลักฐานภาพ | [`evidence/gif/gpu-e2e.gif`](../../evidence/gif/gpu-e2e.gif) · หน้าผลซูม 72% ในเบราว์เซอร์ให้เห็นครบ 10 แถวในเฟรมเดียว |

## ผล 10 รายการ

ข้อความของแต่ละรายการไม่ใส่ในไฟล์นี้เพราะเป็น input ของชุดวัดผลลับ · อ้างด้วย `id` ใน `manifest.csv`

| ลำดับใน ORDER | id | item ในเว็บ | สถานะ | หมวด · เจตนา | `x_upstream` | `request_id` | ส่งครั้งที่ | TTFT (ms) | เสร็จเมื่อ (UTC) | พบใน `nginx_access.log` |
|---:|---|---:|---|---|---|---|---:|---:|---|---|
| 1 | `507644a6` | 1 | ALERT | PAYMENT · payment_issue | `127.0.0.1:8002` | `72ff6f14d0d22da853e98344f302c3ef` | 1 | 292 | 2026-12-19T15:48:37.691Z | 1 บรรทัด · status 200 · upstream ตรง |
| 2 | `4529c4ab` | 2 | OK | INVOICE · check_invoice | `127.0.0.1:8001` | `b09b93c7d7fe23089bc3514d64c5fac0` | 1 | 271 | 2026-12-19T15:48:37.693Z | 1 บรรทัด · status 200 · upstream ตรง |
| 3 | `0cc056f6` | 3 | ALERT | PAYMENT · payment_issue | `127.0.0.1:8002` | `5ce73ace4106a7b082b073be97e500c2` | 1 | 1238 | 2026-12-19T15:48:38.709Z | 1 บรรทัด · status 200 · upstream ตรง |
| 4 | `9fed834e` | 4 | OK | ORDER · track_order | `127.0.0.1:8001` | `74e4dbf24635bafb10017a343b96a293` | 1 | 278 | 2026-12-19T15:48:37.601Z | 1 บรรทัด · status 200 · upstream ตรง |
| 5 | `53c8f83f` | 5 | OK | CONTACT · contact_customer_service | `127.0.0.1:8002` | `3374b2d346ba43bdfdbc1fc22af907c8` | 1 | 286 | 2026-12-19T15:48:37.760Z | 1 บรรทัด · status 200 · upstream ตรง |
| 6 | `fe48429a` | 6 | OK | SHIPPING · change_shipping_address | `127.0.0.1:8001` | `353c8ee1f588e992e428c22b70036d3c` | 1 | 271 | 2026-12-19T15:48:38.074Z | 1 บรรทัด · status 200 · upstream ตรง |
| 7 | `87fea402` | 7 | OK | INVOICE · check_invoice | `127.0.0.1:8001` | `8463ee0e39e9b4e7071e2b3f82fe7b8c` | 1 | 1264 | 2026-12-19T15:48:38.915Z | 1 บรรทัด · status 200 · upstream ตรง |
| 8 | `9c78536c` | 8 | ALERT | REFUND · track_refund | `127.0.0.1:8002` | `5862b3a7fa9e565ca398acc5b16eef8b` | 1 | 279 | 2026-12-19T15:48:37.722Z | 1 บรรทัด · status 200 · upstream ตรง |
| 9 | `ff7fe3da` | 9 | OK | ACCOUNT · registration_problems | `127.0.0.1:8002` | `9f2ccdfa677dc8a16dcef84d3d11078b` | 1 | 278 | 2026-12-19T15:48:37.498Z | 1 บรรทัด · status 200 · upstream ตรง |
| 10 | `a61d67eb` | 10 | OK | FEEDBACK · review | `127.0.0.1:8001` | `e55a6981555431e43e4e7294f341b945` | 1 | 256 | 2026-12-19T15:48:37.714Z | 1 บรรทัด · status 200 · upstream ตรง |

## ตรวจ

- สถานะสุดท้ายครบ 10/10 (ALERT 3 · OK 7) · ส่งครั้งเดียวทุกรายการ · ไม่มี ERROR
- กระจายทั้ง 2 กลุ่ม GPU: `127.0.0.1:8001` 5 รายการ · `127.0.0.1:8002` 5 รายการ
- `request_id` ทั้ง 10 ตัวพบใน `results/serving/nginx_access.log` ตัวละ 1 บรรทัด ช่อง `$upstream_addr` ตรงกับ `x_upstream` ที่เว็บบันทึก และ `$status` = 200 (ตรวจบนเครื่องที่เช่าด้วย `grep -c "^<request_id>|"`)
- หน้า `/telemetry` (admin1) หลังส่ง: `127.0.0.1:8001` GPU 0 `up` 5 คำตอบ · `127.0.0.1:8002` GPU 1 `up` 5 คำตอบ · รวม 10 ตรงกับ 10 รายการของชุดนี้
