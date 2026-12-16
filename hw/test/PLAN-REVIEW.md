# PLAN-REVIEW · ตรวจไขว้ Test Plan (D3) · SupportTriage แทร็ก B

## ผู้เขียนและผู้ตรวจ (ต่างค่าย)

| บทบาท | บัญชี | CLI · โมเดล | ค่าย | งาน |
|---|---|---|---|---|
| ผู้เขียน Test Plan รุ่น 1.0 – 1.1 | `yolo2` (sub-agent ของ Claude Code ที่ `yolo1` สั่ง) | Claude Code · Opus 5.5 | Anthropic | D1 · D2 ([TEST-PLAN.md](TEST-PLAN.md)) |
| **ผู้ตรวจไขว้** | **`cyolo1`** | **Codex CLI** (`codex exec` · `gpt-6.3-astra` · effort high · sandbox `read-only`) | **OpenAI** | D3 (ไฟล์นี้) |
| ผู้แก้ตามผลตรวจ | `yolo1` | Claude Code · Opus 5.5 | Anthropic | Test Plan รุ่น 1.2 · ชุด Playwright · unit test |

- เวลาตรวจ: 2026-12-16 14:51:49Z – 14:55:31Z (UTC) · ใช้ token: input 1,002,029 (cached 907,581) · output 5,902 · ตรงกับแถว `D3#b` ของ `cyolo1` ใน [`hw/agent-team/ledger.jsonl`](../agent-team/ledger.jsonl)
- พรอมต์ที่ส่งจริงอยู่ใน [`hw/PROMPTS.md`](../PROMPTS.md) (หัวข้อ "D3 รีวิว Test Plan ไขว้ค่าย แทร็ก B") · คำตอบดิบอยู่ในภาคผนวกท้ายไฟล์นี้
- ผู้ตรวจอ่าน: `TEST-PLAN.md` รุ่น 1.1 · `docs/REQUIREMENTS.md` · ไฟล์โจทย์ `05_supporttriage.md` (หัวข้อ 5 · 9) · README กลาง (กติกากลาง · V1 – V17 · เกณฑ์ D2a – D2d) · และชุดทดสอบจริง `hw/test/e2e/tests/*.spec.ts` เพื่อเทียบว่าแผนเขียนตรงกับสิ่งที่ test ตรวจจริงหรือไม่ · ผู้ตรวจไม่แก้ไฟล์ใด
- ลำดับเวลาที่ต่างจาก README: D3 รันหลังรอบแรกของ D4 เพราะโควตา Codex หมดระหว่างวัน (รีเซ็ต 14:43Z) · หลังแก้ตามรีวิวจึงรัน D4 และ D5 ใหม่ทั้งชุด ผลใน [TEST-REPORT.md](TEST-REPORT.md) และ [BUG-HUNT.md](BUG-HUNT.md) เป็นรอบหลังแก้

## ผลรวม

| ระดับ | พบ | แก้ครบ | แก้บางส่วน | ยังไม่แก้ (บันทึกเหตุผล) |
|---|---|---|---|---|
| High | 2 | **2** | 0 | 0 |
| Medium | 22 | 7 | 2 | 13 |
| Low | 4 | 1 | 2 | 1 |

**ข้อรุนแรงสูงแก้ครบ 2 / 2** (Entry Criteria E6) · ผลหลังแก้: Playwright **48 / 48** ผ่าน (เดิม 47 ข้อ) · unit test ของเว็บ **113 / 113** (เดิม 100) · `BUG_MODE=1` จับได้ **3 กติกา** (R1 · R2 · G6) · commit ที่แก้: `ac21eff` (โค้ดและ test) และ commit ถัดมาที่บันทึกแผน ผลรัน และไฟล์นี้

## ข้อรุนแรงสูง (High) และผลการแก้

| รหัส | ปัญหาที่ผู้ตรวจพบ | การแก้ | หลักฐานว่าแก้แล้ว |
|---|---|---|---|
| D3-b-01 | TC-SSE-1 บันทึกความยาวของร่างก่อนดูว่าสถานะเป็นสถานะสุดท้ายหรือยัง · การยาวขึ้น 2 ครั้งจริงกับครั้งที่ 3 ที่มาพร้อม `OK` ก็ผ่าน ขัดกับไฟล์โจทย์หัวข้อ 9 | เขียนตัวจับใหม่ใน `rules.spec.ts`: ทุกครั้งที่หน้าเปลี่ยน **ตรวจสถานะก่อน** ถ้าเป็นสถานะสุดท้ายแล้วหยุดนับทันที (การยาวขึ้นที่มาพร้อมสถานะสุดท้ายไม่นับ) · เก็บเฉพาะความยาวที่ **มากกว่าค่าก่อนหน้า** · ต้องเห็นการเปลี่ยนเป็นสถานะสุดท้ายจริง (`final` = true) · ต้องได้ ≥ 3 ครั้ง · ร่วมกับ D3-b-14: `ReplyDraft` มี `data-stream` (`idle` → `open` เมื่อได้ `snapshot` แรก → `closed`) และ test รอ `open` ก่อนเปิด Dispatcher · ใช้ข้อความ `[[ORDER:90:120]] where is it` ตามไฟล์โจทย์ (ตัดทางเลือก `reply_len` 300 ออกจากแผน) · เปิด Dispatcher คืนใน `finally` | TC-SSE-1 ผ่าน · GIF [TC-SSE-1.gif](../evidence/gif/TC-SSE-1.gif) · [TEST-PLAN.md](TEST-PLAN.md) หัวข้อ 5.8 · 10 |
| D3-b-02 | แผนอ้างว่าครอบสิทธิ์ครบ แต่ `admin1` กับหน้ารายละเอียดและ SSE ยังเป็นข้อเสนอ P-B1 ที่ไม่ได้รัน · Suspension ไม่รวม TC-UI-1 ซึ่งตรวจการรั่วข้ามทีม | TC-G12-2 เริ่มด้วย reset · `staff1` ส่ง `[[ORDER:90:120]] order 4455 address 99 Sukhumvit` · `admin1` เปิด `/submit` `/results` `/report` `/items/<id>` → ถูกพากลับ `/login` และหน้าไม่มีคำว่า `Sukhumvit` · `GET /api/items/<id>/stream` และ `GET /api/items` → `403` และ body ไม่มีข้อความลูกค้า · Suspension รวมทุกข้อสิทธิ์และความเป็นส่วนตัว (TC-G12-* · TC-G8-3 · TC-UI-1) · ย้าย P-B1 ออกจากข้อเสนอ | TC-G12-2 ผ่าน · GIF [TC-G12-2.gif](../evidence/gif/TC-G12-2.gif) · [TEST-PLAN.md](TEST-PLAN.md) หัวข้อ 5.6 · 6.1 (FR-02) · 8 |

## ข้อรุนแรงกลางและต่ำ

| รหัส | ระดับ | เรื่อง | ผล |
|---|---|---|---|
| D3-b-03 | Medium | ค่าขอบ G1 – G3 ที่ยังไม่รัน (29 บรรทัด · 499 / 1 ตัวอักษร · ด่วน 4 · ส่วนนำ 500 / 501) | **ยังไม่แก้** · ข้อเสนอ P-B4 · unit test ครอบการนับ code point และส่วนนำแล้ว |
| D3-b-04 | Medium | ตัวอักษรไทยใน BMP แยก code point กับ UTF-16 ไม่ได้ ควรมี emoji ที่เส้น 500/501 และ 9/10 | **ยังไม่แก้** |
| D3-b-05 | Medium | TC-G4-1 ไม่ตรวจ FIFO ในกลุ่มเดียวกัน · กรณีด่วนล้วน | **ยังไม่แก้** · P-B8 ยังเป็นข้อเสนอ |
| D3-b-06 | Medium | เส้น 60 วินาทีของ G5 · ล้ม 1 ครั้งแล้วสำเร็จ · นับคำขอจริง · P-B6 ใช้ `reply_len` 6100 นอกช่วง 0 – 2,000 | **แก้แล้ว** · `web/lib/attempts.ts` + `tests/attempts.test.ts` (ตอบที่ 59 · 59.999 วินาทีสำเร็จ · 60 · 61 วินาทีถูกตัด · timeout 3 ครั้งไม่มีครั้งที่ 4 · นับการเรียกจริง) · `chat()` ใช้ `timedCall` ครอบทั้งสตรีมจนถึง `[DONE]` · TC-G5-1 เพิ่ม `fail1` → `data-attempts="2"` · ลบ P-B6 |
| D3-b-07 | Medium | TC-G6-1 ตรวจ `Retry-After` แค่ 60 · บัญชีเดียว · งานหยุดนิ่ง | **แก้แล้ว** · TC-G6-2 ใหม่: P = 10 `PROCESSING` (`hold50`) + 190 `QUEUED` จาก 2 ทีม · 208 / 209 / 216 / 217 → 60 / 120 / 120 / 180 · ชุดที่ถูกปฏิเสธไม่ถูกบันทึก (`telemetry-pending` = 200) |
| D3-b-08 | Medium | G8 ไม่ตรวจผู้แก้ เวลา เหตุผล ประวัติ · ไม่ตรวจ `409` ของ `ERROR` และงานที่ยังไม่เสร็จ | **แก้บางส่วน** · TC-G8-2 แก้ซ้ำแล้วตรวจประวัติ 2 แถว (ผู้แก้ · เวลา · เดิม → ใหม่ · เหตุผล) และสถานะเดิมยังอยู่ · `409` ยังเป็นข้อเสนอ P-B11 |
| D3-b-09 | Medium | 82 ÷ 137 ไม่ใช่จุดปัดครึ่งพอดี | **แก้บางส่วน** · unit test (59.94 · 59.95 · 59.96) เข้าขั้นตอนรันและ Exit Criteria แล้ว (EC-6 · หัวข้อ 9) |
| D3-b-10 | Medium | ไม่ตรวจวันที่ไทยของรายงาน · เส้นเที่ยงคืน | **ยังไม่แก้** · แผนเขียนตามจริงว่าเป็นความเสี่ยงที่ยอมรับ และเพิ่มข้อเสนอ P-B13 |
| D3-b-11 | Medium | CSV ถูก trim ก่อนตรวจ (มองไม่เห็น BOM) · ใช้ `find()` ต่อหน่วย | **ยังไม่แก้** |
| D3-b-12 | Medium | TC-TEL-1 ใช้ `Map` ที่รวม request id ซ้ำ · ไม่เทียบ upstream ทีละคำขอ | **ยังไม่แก้** |
| D3-b-13 | Medium | TC-FO-1 ขึ้นกับลำดับและ `fail_timeout` · เปิด mock คืนโดยไม่รอพร้อม · เส้น 30 วินาทีของ telemetry | **ยังไม่แก้** · ลำดับในไฟล์และเหตุผลเขียนไว้ในหัวข้อ 5.7 · 10 ของแผน |
| D3-b-14 | Medium | ร่างว่างไม่ได้แปลว่า EventSource เชื่อมแล้ว · ทางเลือก `reply_len` 300 เปลี่ยนข้อมูลบังคับของหัวข้อ 9 | **แก้แล้ว** · รอ `data-stream="open"` (ได้ `snapshot` แรก) · ใช้ข้อความตามไฟล์โจทย์เท่านั้น · `finally` คืน Dispatcher (รวมใน D3-b-01) |
| D3-b-15 | Medium | Test Case ของกติกาตรวจแค่สถานะ ไม่ตรวจหมวด เจตนา `conf_pct` ความยาวร่าง | **ยังไม่แก้** · unit test ของตัวแปลงคำตอบครอบ JSON ผิดรูปและ logprob แล้ว แต่ไม่ได้ตรวจค่าที่แสดงบนหน้า |
| D3-b-16 | Medium | ไม่มี test 300 แถว · เรียงใหม่ก่อน · `build-stamp` ทุกหน้าเทียบ commit จริง | **ยังไม่แก้** |
| D3-b-17 | Medium | ไม่มี test เชิงลบของ API (`401` ไม่มี session · body ผิดรูป · `X-Test-Key` ผิด) | **ยังไม่แก้** · แผนระบุช่องว่างนี้ในแถว FR-02 แล้ว |
| D3-b-18 | Medium | `CANCEL` / `PAYMENT` ที่ 74 และ 76 · P-B7 อ้างว่าครบ 3 จุดทั้งที่ขาด | **แก้แล้ว** · หัวข้อ 2.1 และ 6.2 (BR-R1) โยงถึง unit test ที่ครอบ 74 / 75 / 76 ของทั้ง 2 หมวด · P-B7 แก้เป็น 74 และ 76 ครบทั้ง 2 หมวด |
| D3-b-19 | Medium | เส้น 600 วินาทีของการเปิดระบบไม่ถูกวัดในชุด | **ยังไม่แก้ในชุด Playwright** · วัดแยกใน E1 จาก clone ใหม่ (98 วินาที · `app/SMOKE.md`) |
| D3-b-20 | Medium | TC-G1-1 เริ่มจับเวลาก่อนเตรียมฟอร์มและใช้ `< 60000` | **ยังไม่แก้** · การจับเวลาปัจจุบันเข้มกว่าที่กำหนด จึงล้มได้แต่ไม่ผ่านแบบผิด |
| D3-b-21 | Medium | ชุดที่ถูกปฏิเสธรอ 1,500 ms แล้วดูว่าไม่มีแถว | **ยังไม่แก้** · TC-G6-2 ใหม่ตรวจผ่าน `telemetry-pending` ว่าชุดที่ถูกปฏิเสธไม่ถูกบันทึก |
| D3-b-22 | Medium | EC-4 ไม่บอกวิธีนับ Test Case ที่ล้มเป็นกติกา · ผลรอบเก่ามี 5 ข้อล้มจาก 3 กติกา | **แก้แล้ว** · หัวข้อ 6.6 ใหม่ (กติกา → Test Case ที่ตัดสิน · ต้องผ่านใน `BUG_MODE=0` และไม่ผ่านใน `BUG_MODE=1`) · EC-4 = ≥ 3 กติกาที่ต่างกัน และแยกผลของทีมจากผลของชุดทดสอบผู้สอน · BUG-HUNT มีตารางตัดสินต่อกติกา |
| D3-b-23 | Medium | EC-2 ยอมให้ P1 ล้ม 2 ข้อ · runner ไม่หยุดตาม Suspension | **แก้แล้ว** · EC-2 บังคับ P1 ผ่านทุกข้อ · Suspension รวมข้อสิทธิ์และความเป็นส่วนตัวทั้งหมด และเขียนขั้นตอนตรวจผลก่อนใช้รอบนั้น |
| D3-b-24 | Medium | งบ GIF 90 MB ต้องรวม GIF ฉาก GPU · `make-gifs.mjs` ข้ามวิดีโอที่หายหรือปล่อยไฟล์เกินขนาดได้ | **แก้แล้ว** · `make-gifs.mjs` จบด้วย exit 1 เมื่อไม่มีวิดีโอหรือ GIF เกิน 3 MB · แผนกันงบให้ฉาก GPU (Test Case ≤ 81 MB) |
| D3-b-25 | Low | แผนบอกว่าทุกข้อเริ่มด้วย reset แต่ 7 ข้อไม่ reset | **แก้แล้ว** · TC-G12-2 เริ่มด้วย reset แล้ว · หัวข้อ 5 และ 7 ระบุข้อยกเว้น 6 ข้อที่เหลือและเหตุผล |
| D3-b-26 | Low | ขั้นตอนที่เขียนต่างจาก test (TC-G10-1 ส่งผ่าน API · TC-FO-1 · ป้าย GIF อยู่มุมขวาล่าง) | **แก้บางส่วน** · แก้ตำแหน่งป้ายในหัวข้อ 9 · ข้ออื่นยังไม่ปรับ |
| D3-b-27 | Low | TC-AI-1 ยอมรับ skipped · TC-DASH-1 ไม่ตรวจเนื้อหาจริง | **แก้บางส่วน** · TC-AI-1 ไม่ยอมรับ `skipped` `xfail` `deselected` และแผนระบุว่าต้องมี `bash` · TC-DASH-1 ยังไม่แก้ |
| D3-b-28 | Low | การสำรวจ D1 ใช้ `agent-browser` แทน `playwright-cli` ที่ README กำหนด | **ยังไม่แก้ (ยอมรับ)** · เครื่องที่ทำงานนี้กำหนดให้การขับเบราว์เซอร์ด้วยมือใช้ `agent-browser` · บันทึกไว้ใน CHARTERS · EXPLORATION และหัวข้อ 1 ของแผน · ชุด Playwright Test ยังใช้ Playwright ตามเดิม |

ข้อที่ "ยังไม่แก้" ทั้งหมดเป็นระดับกลางหรือต่ำ · ทีมเลือกแก้ข้อที่กระทบการตัดสินผลของหมวด V กติกาที่มีตัวเลข และความเป็นส่วนตัวก่อน ข้อที่เหลือเก็บไว้ในหัวข้อ 11 ของแผนหรือในตารางนี้

## ภาคผนวก · คำตอบดิบของผู้ตรวจ (Codex · ไม่แก้ไข)

````text
1. D3-b-01 · High · §5.8 TC-SSE-1 · `rules.spec.ts:55–68` records draft length before checking whether the status is final. Two genuine increases followed by a third increase simultaneous with `OK` can pass, violating problem §9. · Check final status first, count only strictly increasing lengths observed during nonterminal states, and require the terminal transition to have been observed.

2. D3-b-02 · High · §6.1 FR-02, §8 Suspension, TC-G12-2 · Full authorization coverage is claimed although admin access to individual customer details and SSE remains an unexecuted proposal (P-B1). The suspension criteria also omit TC-UI-1, which checks cross-unit disclosure. · Promote P-B1 into the executable suite, verify denied access without customer content, and include every privacy-related failure in suspension criteria.

3. D3-b-03 · Medium · §5.2, §6.2 BR-G1–G3 · The executable suite omits an explicit 29-item batch, 499-character message, one-character message, and four-item urgent batch. Prefixed 500/501-character cases remain proposals. · Add these boundary cases, including acceptance followed by `INVALID` for a one-character message. Explicitly trace existing one- and two-item submissions.

4. D3-b-04 · Medium · §5.2 TC-G2-1/2, §5.4 TC-G8-2 · Thai BMP characters cannot distinguish Unicode code-point counting from JavaScript UTF-16 length counting. The current executable examples would pass either implementation. · Include supplementary characters such as emoji at the 500/501 and 9/10 boundaries, plus whitespace-padded inputs.

5. D3-b-05 · Medium · §5.3 TC-G4-1 · `common.spec.ts:164–175` verifies the urgent/normal pattern and contiguous sequence numbers but never checks FIFO ordering within either priority class. Reversing messages within each class would pass. · Compare the actual message identifiers in `data-seq` order against the expected FIFO sequence and add the explicit six-urgent, no-normal scenario.

6. D3-b-06 · Medium · §2.2, §5.3 TC-G5-1/2, §11 P-B6 · BR-G5’s 59.9/60.0-second boundary and one-failure recovery are untested. Reading `data-attempts="3"` alone cannot establish that no fourth request occurred. P-B6 also uses `reply_len=6100`, outside the documented 0–2,000 range. · Use controlled delays or a simulated clock, verify recovery on attempt two, and count actual upstream requests through attempt three.

7. D3-b-07 · Medium · §5.3 TC-G6-1, §11 P-B5 · Only `Retry-After: 60` is exercised. A constant 60-second implementation would pass. The test also uses only U1 and paused queued work, leaving system-wide and `PROCESSING` counts unverified. · Add HTTP 429 cases at totals 208, 209, 216 and 217 with expected headers 60, 120, 120 and 180, plus mixed-unit and processing-state fixtures. Verify rejected batches persist zero items.

8. D3-b-08 · Medium · §5.4 TC-G8-1/2, §6.1 FR-11 · The tests verify displayed statuses but omit the required reviewer identity, timestamp, reason and append-only audit history. Rejection of overrides on `ERROR` and unfinished items remains untested. · Verify persisted audit records, override the same item twice while preserving its original status, and assert HTTP 409 for ineligible items.

9. D3-b-09 · Medium · §5.5 TC-G9-1/TC-G10-1 · `82/137 × 100` is approximately 59.854%, so the example correctly produces 59.9 but does not exercise an exact half-up tie. The specified 59.94/59.95/59.96 and explicit denominator 1/2 boundaries are absent from the planned run. · Integrate the existing web unit cases into the documented verification procedure or add deterministic fixtures with expected rates 59.9/60.0/60.0 and 100.0/50.0.

10. D3-b-10 · Medium · §5.5 TC-G9-1, §§7/10 · The plan claims Bangkok default-date coverage, but `common.spec.ts:284–310` never checks `report-date`. The prohibition on running near midnight is unenforced and leaves the 23:59:59/00:00:00 boundary uncovered. · Assert the independently calculated Bangkok date, seed records on both sides of midnight, and verify assignment by submission date after processing or override.

11. D3-b-11 · Medium · §5.5 TC-G11-1 · `common.spec.ts:351–356` trims the CSV before verification, masking a forbidden BOM, and uses `find()` for each unit, allowing duplicates or unexpected additional rows. · Inspect raw bytes before trimming, require exactly one header and two distinct unit rows, verify the selected date, and check every field including `NA`.

12. D3-b-12 · Medium · §5.7 TC-TEL-1, §6.1 FR-05/FR-14 · The log lookup uses a `Map` that silently collapses duplicate request IDs. It never compares each result’s `data-upstream` with its matching log field. The claimed one-to-one correspondence is therefore unproven. · Require 30 distinct nonempty request IDs, exactly one matching log entry per ID, matching upstream values, and the correct tag.

13. D3-b-13 · Medium · §5.7 TC-FO-1, §10 · Failover depends on TC-TEL-1 running first and on NGINX’s 30-second failure cache. Restarting the container in `finally` does not establish readiness or restore load balancing. The 30-second telemetry inactivity boundary is also absent. · Verify both upstreams before and after failover, wait for routing recovery with a bounded readiness check, and test the inactivity threshold separately with controlled time.

14. D3-b-14 · Medium · §5.8 TC-SSE-1, §10 · An empty `reply-draft` does not establish that EventSource has subscribed. Resuming the dispatcher immediately can lose early draft updates. The suggested fallback of `reply_len=300` changes the mandatory §9 input. · Wait for the stream’s initial `snapshot`, retain `[[ORDER:90:120]] where is it`, and restore dispatcher state in `finally`.

15. D3-b-15 · Medium · §5.8, §6.1 FR-06, §6.5 US-06 · All 17 mandatory status expectations match problem §9, but `rules.spec.ts:29–33` checks only item number, status and original status. These assertions cannot establish correct category, intent, confidence calculation, reply length or preservation of `BILLING`. · Assert the parsed answer fields explicitly and add web-parser tests for fractional confidence, multiple category tokens and malformed responses.

16. D3-b-16 · Medium · §6.1 FR-10/FR-15, §2.1 NFR-06 · No executable case verifies at least 300 results on one page, newest-first ordering, or the build stamp on every page. TC-ENV-1 checks only `/login` and accepts any seven hexadecimal commit characters. · Load 300 completed items in manageable batches, assert complete descending order without pagination, and validate every required page against the actual checkout commit and server UTC.

17. D3-b-17 · Medium · §6.1 FR-01/FR-02/FR-03/FR-16 · The traceability table labels these requirements fully covered despite missing unauthenticated API responses, unsuccessful-login session checks, malformed submission bodies, and missing/incorrect test-key rejection. · Add negative API tests for 401, 403 and 400 as applicable, confirm failed login creates no session, and verify test endpoints reject unauthorized requests without changing state.

18. D3-b-18 · Medium · §6.2 BR-R1, §11 P-B7 · `CANCEL` and `PAYMENT` are exercised at 75 only in Playwright. P-B7 adds `CANCEL:74` and `PAYMENT:76` but incorrectly claims complete three-point coverage while still omitting `CANCEL:76` and `PAYMENT:74`. · Cover 74/75/76 for both categories with `WARN`/`ALERT`/`ALERT`, or explicitly incorporate the existing web unit tests that already cover these combinations.

19. D3-b-19 · Medium · §4 E1, §5.1 TC-ENV-1, §8 EC-5 · The 600-second startup criterion has no recorded timing assertion in the executable suite. TC-ENV-1 issues a single request against an already-running application. Missing this deadline costs the entire V category. · Time readiness from completion of `docker compose up -d --build`, poll for the exact health response, and retain elapsed-time evidence.

20. D3-b-20 · Medium · §5.2 TC-G1-1, §8 EC-5 · The plan specifies ≤60 seconds from clicking submit. `common.spec.ts:60–64` starts timing before form preparation and asserts strictly `<60000`. A compliant boundary result could fail. · Start timing at submission, use the inclusive 60,000 ms limit, and apply the remaining deadline consistently to completion polling.

21. D3-b-21 · Medium · §5.2 TC-G1-2/3, TC-G2-2/3, TC-G3-2 · Rejected-batch tests wait a fixed 1,500 ms before asserting zero visible rows. An empty or delayed results view can produce a false pass without establishing database atomicity. · Verify an authenticated successful `/api/items` response and unchanged item IDs/counts after rejection, preferably with a pre-existing control item.

22. D3-b-22 · Medium · §6.4 V17, §8 EC-4 · V1–V17 all have mappings, but EC-4 does not define how failed cases become distinct defective rules. Existing bug-hunt evidence contains five failing tests representing three rules, with three failures attributable to R1. The local rerun also cannot establish the instructor suite’s result. · Require three distinct eligible rules identified by normal-pass versus bug-mode-fail comparisons, record the detecting TC IDs, and distinguish local D5 evidence from instructor V17 verification.

23. D3-b-23 · Medium · §8 EC-1–EC-3, Suspension · The numeric thresholds are arithmetically consistent, including 45/47 and 35/35. However, EC-2 permits two P1 failures outside the mandatory cases if classified below High, potentially allowing graded V failures. The configured runner also does not implement the documented suspension policy. · Require zero unresolved failures in V-critical and privacy cases, define severity criteria, and enforce or document a monitored stop-and-rerun procedure.

24. D3-b-24 · Medium · §§8–10, D4 evidence · The plan allocates the 90 MB aggregate GIF limit to the 47 test GIFs alone. The assignment includes the three GPU GIFs in that same limit. `make-gifs.mjs` can also skip missing videos or finish with oversized GIFs without failing. · Validate one GIF per planned ID, individual size/duration/format limits, and the combined test-plus-GPU size before accepting evidence.

25. D3-b-25 · Low · §§5/6.1/7/10 · The plan states that every case starts with reset. Seven executable cases omit it — TC-ENV-1, TC-AUTH-1/2, TC-G12-2/3, TC-AI-1 and TC-DASH-1. · Document the seven exceptions and their isolation assumptions, or apply a shared reset fixture to all state-dependent web cases.

26. D3-b-26 · Low · §5.5 TC-G10-1, §5.7 TC-FO-1, §9 · Several procedural details differ from the suite. TC-G10-1 submits U2 and the extra U1 item through the API, TC-FO-1 logs in as admin before its ten-second wait, and the GIF banner is positioned bottom-right in `helpers.ts:30` despite the plan specifying top-right. · Align the written steps and evidence description with the executable behavior.

27. D3-b-27 · Low · §5.9 TC-AI-1/TC-DASH-1 · The pytest assertion accepts summaries containing skipped tests despite claiming every test passed. Dashboard checks establish panel visibility and a clock-shaped string without verifying the intended panel contents or UTC accuracy. · Reject unexpected skips, document the Bash prerequisite for shell checks, and validate representative content and UTC time in each relevant dashboard panel.

28. D3-b-28 · Low · §1, README D1 · The plan explicitly records `agent-browser` as a substitute for the prescribed `playwright-cli`, creating a separate procedural grading risk. · Document any instructor-approved exception or reproduce the charter exploration with the specified CLI and retain the corresponding evidence.

High: 2 · Medium: 22 · Low: 4
````
