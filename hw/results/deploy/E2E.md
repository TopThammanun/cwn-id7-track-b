# E2E · ขั้น C1 · แทร็ก B `hw-7b-rt7t0a`

ส่ง 10 รายการแรกของ `ORDER` จากชุดวัดผลลับผ่านเว็บบนเครื่องเรา (โหมด GPU) ไปที่ NGINX ของเครื่องที่เช่า (ระบบแบบที่ 3 · 2 replica หลัง `least_conn`)

| เรื่อง | ค่า |
|---|---|
| ช่วง (`phase`) | `serve` |
| instance Vast.ai | `66255660` · 2× RTX 4090 · Vietnam |
| เว็บ | `AI_MODE=gpu` · commit `ab0f275` · `AI_BASE_URL=http://115.75.223.236:57192` (พอร์ตภายนอกของ 8080) · โมเดล `triage` (LoRA ที่เทรน) |
| ผู้ส่ง | `staff1` (ทีมอีเมล U1) · ชุดที่ 332 ชุดปกติ (ไม่ด่วน) |
| ส่งเมื่อ (UTC) | 2026-12-16T18:01:32.213Z |
| หลักฐานภาพ | [`evidence/gif/gpu-e2e.gif`](../../evidence/gif/gpu-e2e.gif) |

## ผล 10 รายการ

ข้อความของแต่ละรายการไม่ใส่ในไฟล์นี้เพราะเป็น input ของชุดวัดผลลับ · อ้างด้วย `id` ใน `manifest.csv`

| ลำดับใน ORDER | id | item ในเว็บ | สถานะ | หมวด · เจตนา | `x_upstream` | `request_id` | ส่งครั้งที่ | TTFT (ms) | เสร็จเมื่อ (UTC) | พบใน `nginx_access.log` |
|---:|---|---:|---|---|---|---|---:|---:|---|---|
| 1 | `507644a6` | 3368 | ALERT | PAYMENT · payment_issue | `127.0.0.1:8001` | `691c28ea73f4c6482fb00148abd154ce` | 1 | 193 | 2026-12-16T18:01:33.522Z | 1 บรรทัด · status 200 · upstream ตรง |
| 2 | `4529c4ab` | 3369 | OK | INVOICE · check_invoice | `127.0.0.1:8002` | `8dbc42bd7edd3dc9898e9759488736c3` | 1 | 205 | 2026-12-16T18:01:33.377Z | 1 บรรทัด · status 200 · upstream ตรง |
| 3 | `0cc056f6` | 3370 | ALERT | PAYMENT · payment_issue | `127.0.0.1:8002` | `f0c9eef41e356d6ffe620c90f362cac8` | 1 | 186 | 2026-12-16T18:01:33.405Z | 1 บรรทัด · status 200 · upstream ตรง |
| 4 | `9fed834e` | 3371 | OK | ORDER · track_order | `127.0.0.1:8001` | `40a7379d3c6f20cef79815798c73257f` | 1 | 171 | 2026-12-16T18:01:33.311Z | 1 บรรทัด · status 200 · upstream ตรง |
| 5 | `53c8f83f` | 3372 | OK | CONTACT · contact_customer_service | `127.0.0.1:8001` | `40343615ce0a5d2bd5930e8574d4d6ba` | 1 | 166 | 2026-12-16T18:01:33.380Z | 1 บรรทัด · status 200 · upstream ตรง |
| 6 | `fe48429a` | 3373 | OK | SHIPPING · change_shipping_address | `127.0.0.1:8002` | `d42dc5ce5d766e49e16efb9d7987dcc2` | 1 | 179 | 2026-12-16T18:01:33.559Z | 1 บรรทัด · status 200 · upstream ตรง |
| 7 | `87fea402` | 3374 | OK | INVOICE · check_invoice | `127.0.0.1:8002` | `24d373e15e7d105a1a7c644a052de660` | 1 | 173 | 2026-12-16T18:01:33.484Z | 1 บรรทัด · status 200 · upstream ตรง |
| 8 | `9c78536c` | 3375 | ALERT | REFUND · track_refund | `127.0.0.1:8001` | `80b78ba8da070fdedcdf137478bfcbeb` | 1 | 161 | 2026-12-16T18:01:33.405Z | 1 บรรทัด · status 200 · upstream ตรง |
| 9 | `ff7fe3da` | 3376 | OK | ACCOUNT · registration_problems | `127.0.0.1:8001` | `2d5bab17f1c45b72055ffe5e33b98437` | 1 | 162 | 2026-12-16T18:01:33.304Z | 1 บรรทัด · status 200 · upstream ตรง |
| 10 | `a61d67eb` | 3377 | OK | FEEDBACK · review | `127.0.0.1:8002` | `a17ee17678b836022ab125c9d953de0e` | 1 | 155 | 2026-12-16T18:01:33.405Z | 1 บรรทัด · status 200 · upstream ตรง |

## ตรวจ

- สถานะสุดท้ายครบ 10/10 (ALERT 3 · OK 7) · ส่งครั้งเดียวทุกรายการ · ไม่มี ERROR
- กระจายทั้ง 2 กลุ่ม GPU: `127.0.0.1:8001` 5 รายการ · `127.0.0.1:8002` 5 รายการ
- `request_id` ทั้ง 10 ตัวพบใน `results/serving/nginx_access.log` ตัวละ 1 บรรทัด ช่อง `$upstream_addr` ตรงกับ `x_upstream` ที่เว็บบันทึก และ `$status` = 200 (ตรวจบนเครื่องที่เช่าด้วย `grep -c "^<request_id>|"`)
- หน้า `/telemetry` (admin1) หลังส่ง: `127.0.0.1:8001` GPU 0 `up` 6 คำตอบ · `127.0.0.1:8002` GPU 1 `up` 5 คำตอบ (รวม item 3367 ที่ค้างจากรอบทดสอบโหมดจำลองก่อนเช่าเครื่อง 1 รายการใน `8001`)
