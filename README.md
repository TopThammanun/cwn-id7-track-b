```text
แบบทดสอบจบการศึกษา Teaching CWN

ชื่อ-นามสกุล: ธรรมนูญ อ้ายคำแดง
รหัสพนักงาน: <รหัสพนักงาน>
เลขผู้สอบ: 7
repository นี้: แทร็ก B ข้อ 5 SupportTriage

แทร็ก A: ข้อ 10 CoolerCheck
github.com/TopThammanun/cwn-id7-track-a

แทร็ก B: ข้อ 5 SupportTriage
github.com/TopThammanun/cwn-id7-track-b
```

## SupportTriage · จัดหมวดคำขอความช่วยเหลือและสตรีมคำตอบร่าง (แทร็ก B · Qwen3-4B-Instruct-2507 + QLoRA)

ป้ายเครื่อง: `hw-7b-rt7t0a` · seed จาก nonce: `2785623519`

### เปิดโหมดจำลอง (ไม่ใช้ GPU) 3 คำสั่ง

```bash
cd hw/app
cp .env.example .env
docker compose up -d --build
```

จากนั้นเปิด <http://127.0.0.1:3430> · `GET http://127.0.0.1:3430/api/health` ตอบ `{"status":"ok"}` · บัญชีทดสอบ `staff1` `staff2` `reviewer1` `admin1` รหัสผ่าน `Hw-test-pass`

### เอกสาร

| ระยะ | ไฟล์ |
|---|---|
| A · Requirement และ Design | [USER-STORIES](hw/docs/USER-STORIES.md) · [REQUIREMENTS](hw/docs/REQUIREMENTS.md) · [DESIGN](hw/docs/DESIGN.md) · [TEST-DATA](hw/docs/TEST-DATA.md) · [BUGS-SECRET](hw/docs/BUGS-SECRET.md) |
| B · Planning และ Build | [blocks.json](hw/plan/blocks.json) · [PLAN](hw/plan/PLAN.md) · [REPORT](hw/plan/REPORT.md) · [agent-team/](hw/agent-team/) · [app/](hw/app/) |
| M · C · เทรนและวัดผลบน GPU | [results/](hw/results/) · branch `evidence-live` |
| D · Verification | [TEST-PLAN](hw/test/TEST-PLAN.md) · [TEST-REPORT](hw/test/TEST-REPORT.md) · [BUG-HUNT](hw/test/BUG-HUNT.md) |
| E · ส่งมอบ | [DELIVERY](hw/DELIVERY.md) · [PROMPTS](hw/PROMPTS.md) |
