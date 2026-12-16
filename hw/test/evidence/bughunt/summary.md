| TC | ชื่อ | ผล | วินาที | GIF | ข้อความเมื่อไม่ผ่าน |
|---|---|---|---|---|---|
| TC-ENV-1 | /api/health ตอบ ok และ build-stamp ครบ | ผ่าน | 2.5 | [TC-ENV-1.gif](../../../evidence/gif/TC-ENV-1.gif) |  |
| TC-AUTH-1 | เข้าสู่ระบบได้ครบ 4 บัญชีและไปหน้าตามบทบาท | ผ่าน | 3.4 | [TC-AUTH-1.gif](../../../evidence/gif/TC-AUTH-1.gif) |  |
| TC-AUTH-2 | รหัสผ่านผิดเข้าไม่ได้ | ผ่าน | 1.6 | [TC-AUTH-2.gif](../../../evidence/gif/TC-AUTH-2.gif) |  |
| TC-G1-1 | ชุด 30 ข้อความรับ และได้สถานะสุดท้ายครบใน 60 วินาที | ผ่าน | 5.0 | [TC-G1-1.gif](../../../evidence/gif/TC-G1-1.gif) |  |
| TC-G1-2 | ชุด 31 ข้อความถูกปฏิเสธทั้งชุด | ผ่าน | 4.1 | [TC-G1-2.gif](../../../evidence/gif/TC-G1-2.gif) |  |
| TC-G1-3 | ชุดว่าง (0 ข้อความ) ถูกปฏิเสธ | ผ่าน | 3.2 | [TC-G1-3.gif](../../../evidence/gif/TC-G1-3.gif) |  |
| TC-G2-1 | ข้อความยาว 500 ตัวอักษรพอดี (มีภาษาไทย) รับ | ผ่าน | 4.6 | [TC-G2-1.gif](../../../evidence/gif/TC-G2-1.gif) |  |
| TC-G2-2 | มีข้อความ 501 ตัวอักษร 1 บรรทัด ปฏิเสธทั้งชุด | ผ่าน | 3.2 | [TC-G2-2.gif](../../../evidence/gif/TC-G2-2.gif) |  |
| TC-G2-3 | มีบรรทัดว่างแทรก ปฏิเสธทั้งชุด | ผ่าน | 3.2 | [TC-G2-3.gif](../../../evidence/gif/TC-G2-3.gif) |  |
| TC-G3-1 | ชุดด่วน 5 ข้อความรับ และ data-urgent=true | ผ่าน | 4.7 | [TC-G3-1.gif](../../../evidence/gif/TC-G3-1.gif) |  |
| TC-G3-2 | ชุดด่วน 6 ข้อความถูกปฏิเสธทั้งชุด | ผ่าน | 3.4 | [TC-G3-2.gif](../../../evidence/gif/TC-G3-2.gif) |  |
| TC-G4-1 | ลำดับ 4:1 ด่วนติดกันไม่เกิน 4 ขณะมีงานปกติรอ | ผ่าน | 5.2 | [TC-G4-1.gif](../../../evidence/gif/TC-G4-1.gif) |  |
| TC-G5-1 | fail2 ล้ม 2 ครั้งแล้วครั้งที่ 3 สำเร็จ data-attempts=3 | ผ่าน | 5.6 | [TC-G5-1.gif](../../../evidence/gif/TC-G5-1.gif) |  |
| TC-G5-2 | poison ล้มครบ 3 ครั้งเป็น ERROR รายการอื่นได้ผลครบ | ผ่าน | 4.6 | [TC-G5-2.gif](../../../evidence/gif/TC-G5-2.gif) |  |
| TC-G6-1 | งานปกติค้าง 199/200 รับ · 201 ได้ 429 Retry-After 60 · ชุดด่วนยังรับ | ไม่ผ่าน | 0.6 | [TC-G6-1.gif](gif/TC-G6-1.gif) | Error: expect(received).toBe(expected) // Object.is equality |
| TC-G8-1 | เหตุผล 9 ตัวอักษรถูกปฏิเสธ ป้ายไม่เปลี่ยน | ผ่าน | 5.8 | [TC-G8-1.gif](../../../evidence/gif/TC-G8-1.gif) |  |
| TC-G8-2 | เหตุผล 10 และ 11 ตัวอักษรรับ ป้ายเดิมยังอยู่ | ผ่าน | 6.2 | [TC-G8-2.gif](../../../evidence/gif/TC-G8-2.gif) |  |
| TC-G8-3 | staff ไม่เห็นปุ่มแก้ป้าย และ staff/admin เรียก API แก้ป้ายได้ 403 | ผ่าน | 4.8 | [TC-G8-3.gif](../../../evidence/gif/TC-G8-3.gif) |  |
| TC-G9-1 | อัตราปกติไม่นับ INVALID/ERROR · NA เมื่อไม่มีข้อมูล · เปลี่ยนตามการแก้ป้าย | ผ่าน | 6.2 | [TC-G9-1.gif](../../../evidence/gif/TC-G9-1.gif) |  |
| TC-G10-1 | สีแดงที่ 59.9 · ไม่แดงที่ 60.0 และ 60.1 | ผ่าน | 14.9 | [TC-G10-1.gif](../../../evidence/gif/TC-G10-1.gif) |  |
| TC-G11-1 | ปุ่มดาวน์โหลด CSV คอลัมน์และตัวเลขตรงกับ report-row | ผ่าน | 8.1 | [TC-G11-1.gif](../../../evidence/gif/TC-G11-1.gif) |  |
| TC-G12-1 | staff2 ไม่เห็นข้อความของ U1 | ผ่าน | 7.8 | [TC-G12-1.gif](../../../evidence/gif/TC-G12-1.gif) |  |
| TC-G12-2 | admin1 ส่งงาน ดูผล ดูรายงานไม่ได้ | ผ่าน | 3.3 | [TC-G12-2.gif](../../../evidence/gif/TC-G12-2.gif) |  |
| TC-G12-3 | staff1 เปิด /telemetry และ /report ไม่ได้ | ผ่าน | 2.7 | [TC-G12-3.gif](../../../evidence/gif/TC-G12-3.gif) |  |
| TC-TEL-1 | ส่ง 30 ข้อความ upstream 2 กลุ่ม GPU ได้งานทั้งคู่ และ request id อยู่ใน nginx_access.log | ผ่าน | 4.9 | [TC-TEL-1.gif](../../../evidence/gif/TC-TEL-1.gif) |  |
| TC-FO-1 | หยุด mock-ai-1 แล้วส่ง 20 ข้อความ ได้ผลครบไม่มี ERROR | ผ่าน | 15.4 | [TC-FO-1.gif](../../../evidence/gif/TC-FO-1.gif) |  |
| TC-UI-1 | ตัวกรองสถานะบน /results · ปุ่มคัดลอกคำตอบร่าง · staff ทีมอื่นเปิดหน้ารายละเอียดไม่ได้ | ผ่าน | 7.2 | [TC-UI-1.gif](../../../evidence/gif/TC-UI-1.gif) |  |
| TC-AI-1 | ซ้อมสคริปต์ฝั่ง GPU แบบออฟไลน์ (เตรียมข้อมูล · prompt · parse · วัดผล · loadgen สตรีม · failover) ผ่านทุกข้อ | ผ่าน | 45.5 | [TC-AI-1.gif](../../../evidence/gif/TC-AI-1.gif) |  |
| TC-DASH-1 | Live Training Dashboard โหมด demo มี 4 ช่องและมุมจอครบ | ผ่าน | 6.4 | [TC-DASH-1.gif](../../../evidence/gif/TC-DASH-1.gif) |  |
| TC-R1-1 | "[[REFUND:74:120]] refund please" → WARN | ผ่าน | 4.9 | [TC-R1-1.gif](../../../evidence/gif/TC-R1-1.gif) |  |
| TC-R1-2 | "[[REFUND:75:120]] refund please" → ALERT | ไม่ผ่าน | 3.7 | [TC-R1-2.gif](gif/TC-R1-2.gif) | Error: expect(received).toBe(expected) // Object.is equality |
| TC-R1-3 | "[[REFUND:76:120]] refund please" → ALERT | ผ่าน | 4.8 | [TC-R1-3.gif](../../../evidence/gif/TC-R1-3.gif) |  |
| TC-R1-4 | "[[CANCEL:75:120]] what is the cancellation fee" → ALERT | ไม่ผ่าน | 3.6 | [TC-R1-4.gif](gif/TC-R1-4.gif) | Error: expect(received).toBe(expected) // Object.is equality |
| TC-R1-5 | "[[PAYMENT:75:120]] my payment failed" → ALERT | ไม่ผ่าน | 3.6 | [TC-R1-5.gif](gif/TC-R1-5.gif) | Error: expect(received).toBe(expected) // Object.is equality |
| TC-R2-1 | "[[ORDER:59:120]] where is it" → WARN | ผ่าน | 4.8 | [TC-R2-1.gif](../../../evidence/gif/TC-R2-1.gif) |  |
| TC-R2-2 | "[[ORDER:60:120]] where is it" → OK | ไม่ผ่าน | 3.5 | [TC-R2-2.gif](gif/TC-R2-2.gif) | Error: expect(received).toBe(expected) // Object.is equality |
| TC-R2-3 | "[[ORDER:61:120]] where is it" → OK | ผ่าน | 4.8 | [TC-R2-3.gif](../../../evidence/gif/TC-R2-3.gif) |  |
| TC-R3-1 | "[[ORDER:90:19]] where is it" → WARN | ผ่าน | 3.6 | [TC-R3-1.gif](../../../evidence/gif/TC-R3-1.gif) |  |
| TC-R3-2 | "[[ORDER:90:20]] where is it" → OK | ผ่าน | 3.6 | [TC-R3-2.gif](../../../evidence/gif/TC-R3-2.gif) |  |
| TC-R3-3 | "[[ORDER:90:21]] where is it" → OK | ผ่าน | 3.6 | [TC-R3-3.gif](../../../evidence/gif/TC-R3-3.gif) |  |
| TC-R4-1 | "help" → INVALID | ผ่าน | 4.6 | [TC-R4-1.gif](../../../evidence/gif/TC-R4-1.gif) |  |
| TC-R4-2 | "helps" → OK | ผ่าน | 4.6 | [TC-R4-2.gif](../../../evidence/gif/TC-R4-2.gif) |  |
| TC-R4-3 | "help!!" → OK | ผ่าน | 4.6 | [TC-R4-3.gif](../../../evidence/gif/TC-R4-3.gif) |  |
| TC-R4-4 | "[[BILLING:90:120]] refund please" → INVALID | ผ่าน | 4.6 | [TC-R4-4.gif](../../../evidence/gif/TC-R4-4.gif) |  |
| TC-PRI-1 | "[[PAYMENT:90:10]] card declined" → ALERT | ผ่าน | 3.7 | [TC-PRI-1.gif](../../../evidence/gif/TC-PRI-1.gif) |  |
| TC-PRI-2 | "[[REFUND:90:120]] hi" → INVALID | ผ่าน | 4.6 | [TC-PRI-2.gif](../../../evidence/gif/TC-PRI-2.gif) |  |
| TC-SSE-1 | คำตอบร่างใน reply-draft ยาวขึ้นอย่างน้อย 3 ครั้งก่อนสถานะสุดท้าย · data-ttft-ms เป็นจำนวนเต็ม > 0 | ผ่าน | 4.0 | [TC-SSE-1.gif](../../../evidence/gif/TC-SSE-1.gif) |  |

รวม 47 ข้อ · ผ่าน 42 · ไม่ผ่าน 5 · เริ่มรัน 2026-12-16T11:40:33.047Z · ใช้เวลา 274 วินาที
