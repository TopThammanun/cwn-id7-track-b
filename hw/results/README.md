# results/ · สถานะ

| โฟลเดอร์/ไฟล์ | สถานะ |
|---|---|
| `quality/manifest.csv` | มีแล้ว · คัดจาก `t0_kit/hidden_eval` (เฉพาะ `id,sha256` 200 แถว · ไม่ commit ไฟล์ input) |
| `answers/` | มีแล้ว · คำตอบของ AI แต่ละขั้น (คู่กับ `hw/PROMPTS.md`) |
| `train/` (`DATA-CARD.md` · `split.json` · `prompt.md` · `train-config.json` · `train-log.csv` · `val-log.csv` · `curves.png` · `model-card.json` · `val_predictions.jsonl` · `val-summary.json` · `COMPARE.md`) | มีแล้ว · เขียนบนเครื่องที่เช่า (Vast.ai `66797152` · รอบ 2) ขณะรัน แล้วคัดลอกกลับโดยไม่แก้ไฟล์ · sha256 ตรงกับ heartbeat ล่าสุด · `adapter.tar.gz` อยู่ใน Release `hw-final` |
| `quality/baseline_predictions.jsonl` · `quality/predictions.jsonl` | มีแล้ว · 200 บรรทัดต่อไฟล์ · ระยะ C2 |
| `serving/` (`loadgen_raw.jsonl` · `nginx_access.log` · `nginx_error.log` · `nginx_local.log` · `nginx*.conf` · `summary.json` · `failover_timeline.json` · `SERVING.md`) · `deploy/E2E.md` | มีแล้ว · ระยะ C1 · C3–C5 · ไฟล์ทุกไฟล์เล็กกว่า 50 MB จึงไม่บีบอัด |
| `cost.md` | มีแล้ว · จาก `evidence/live/vast_billing.csv` (ส่งออก 1 ชั่วโมง 1 นาที หลังลบเครื่อง) · ยอดรวมของเครื่องที่ใช้ทำงาน (รอบ 2) $0.844 · แยกแถวของรอบ 1 ไว้ด้วย |

ขั้นตอนวันเช่าเครื่องอยู่ใน [`hw/app/ai/README.md`](../app/ai/README.md) · หลักฐานสดอยู่ใน branch `evidence-live`
