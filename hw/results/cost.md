# cost.md · SupportTriage (แทร็ก B ข้อ 5) · `hw-7b-rt7t0a`

ที่มา: `evidence/live/vast_billing.csv` ของ branch `evidence-live` (ส่งออกจากหน้า Billing ของ Vast.ai ด้วย **Export All → Export CSV** เมื่อ 2026-12-16T20:50:25Z หลังลบเครื่องเมื่อ 2026-12-16T18:46:38Z) · ทุกจำนวนเงินคัดจากคอลัมน์ `amount` ของไฟล์นั้น · ยอดรวมคือผลบวกของแถวของ instance นั้น ไม่ปัดเพิ่ม

| instance id | ป้ายเครื่อง | รุ่น GPU | ราคาต่อชั่วโมง (USD) | เริ่ม (UTC) | จบ (UTC) | ค่า GPU | ค่า disk | ค่ารับส่งข้อมูล | **ยอดรวม (USD)** | หมายเหตุ |
|---|---|---|---:|---|---|---:|---:|---:|---:|---|
| `66255660` | `hw-7b-rt7t0a` | 2× RTX 4090 | 0.7969 | 2026-12-16T17:20:19Z | 2026-12-16T18:46:38Z (เวลาใน `instances_empty.txt`) | 1.072 | 0.082 | 0.653 | **1.807** | เครื่องที่ใช้ทำงานทั้งข้อ · Ho Chi Minh City, Vietnam |

**ยอดรวมของ instance `66255660` (เครื่องที่ใช้ทำงาน): $1.807**

## แถวใน `vast_billing.csv` ของเครื่องที่ใช้ทำงาน

| รายการ (`description`) | `quantity` | `rate` | `amount` (USD) |
|---|---:|---:|---:|
| Instance 66255660 GPU  charge:    hours * $/hr | 1.446 ชั่วโมง | 0.7413 | 1.072 |
| Instance 66255660 storage charge: hours * $/hr | 1.478 ชั่วโมง | 0.0556 | 0.082 |
| Instance 66255660 download charge | 11.800 GB | 0.053 | 0.629 |
| Instance 66255660 upload charge | 0.458 GB | 0.053 | 0.024 |
| **รวม** | | | **1.807** |

## ตรวจทาน

- หน้า Billing ใน `evidence/live/vast_backcheck.mp4` แสดงแถวของ instance `66255660` เป็น −$1.81 (ปัด 2 ตำแหน่ง) ตรงกับยอดรวมข้างบน
- เทียบกับ ราคาต่อชั่วโมง × ช่วงเวลาใน heartbeat: 2026-12-16T17:24:15Z ถึง 2026-12-16T18:45:16Z = 1.350 ชั่วโมง × $0.7969 + ค่ารับส่งข้อมูล $0.653 = $1.729 · ต่างจากยอดในบิล 4.3% (บิลนับตั้งแต่สร้างเครื่อง ซึ่งก่อน heartbeat แรก 3.9 นาที)
- หลังลบเครื่อง `vastai show instances` ไม่มีเครื่องเหลือ (`evidence/live/instances_empty.txt`)
