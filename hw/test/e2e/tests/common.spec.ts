// Central-rule test cases G1–G12, login, telemetry and failover (TC ids in hw/test/TEST-PLAN.md).
import { execFileSync } from "node:child_process";
import { readFileSync } from "node:fs";
import path from "node:path";
import {
  APP_DIR, expect, GPU0, GPU1, hold, login, many, readRows, reportRow, reset, rowWithText, setPaused,
  countStatus, submitAPI, submitAPIFull, submitUI, TAG, test, waitAllFinalAPI, waitFinal,
} from "./helpers";

const OK_LINE = "where is my order";
const WARN_LINE = "[[ORDER:59:120]] where is it";

function compose(...args: string[]): void {
  execFileSync("docker", ["compose", ...args], { cwd: APP_DIR, stdio: "pipe" });
}

/** A line of exactly n code points (Thai prefix + ASCII padding). */
function lineOf(n: number): string {
  const head = "ขอคืนเงินค่าสินค้า ";
  return head + "a".repeat(n - [...head].length);
}

test("TC-ENV-1 /api/health ตอบ ok และ build-stamp ครบ", async ({ page }) => {
  const h = await page.request.get("/api/health");
  expect(h.status()).toBe(200);
  expect(await h.json()).toEqual({ status: "ok" });
  await page.goto("/api/health");
  await hold(page, 800);
  await page.goto("/login");
  const stamp = page.getByTestId("build-stamp");
  await expect(stamp).toContainText(TAG);
  await expect(stamp).toContainText("AI_MODE=mock");
  await expect(stamp).toContainText(/commit [0-9a-f]{7}/);
  await expect(stamp).toContainText(/\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z/);
  await hold(page);
});

test("TC-AUTH-1 เข้าสู่ระบบได้ครบ 4 บัญชีและไปหน้าตามบทบาท", async ({ page }) => {
  for (const [user, home] of [["staff1", "/submit"], ["staff2", "/submit"], ["reviewer1", "/results"], ["admin1", "/telemetry"]]) {
    await login(page, user);
    await expect(page).toHaveURL(new RegExp(`${home}$`));
    await hold(page, 600);
  }
});

test("TC-AUTH-2 รหัสผ่านผิดเข้าไม่ได้", async ({ page }) => {
  await page.context().clearCookies();
  await page.goto("/login");
  await page.getByTestId("login-username").fill("staff1");
  await page.getByTestId("login-password").fill("wrong-pass");
  await page.getByTestId("login-submit").click();
  await expect(page.getByTestId("login-error")).toBeVisible();
  await expect(page).toHaveURL(/\/login/);
  await hold(page);
});

test("TC-G1-1 ชุด 30 ข้อความรับ และได้สถานะสุดท้ายครบใน 60 วินาที", async ({ page }) => {
  await reset(page);
  await login(page, "staff1");
  const t0 = Date.now();
  const r = await submitUI(page, many(OK_LINE, 30));
  expect(r.status).toBe(201);
  const rows = await waitFinal(page, 30, 60_000);
  expect(Date.now() - t0).toBeLessThan(60_000);
  expect(rows.every((x) => x.status === "OK")).toBe(true);
  await hold(page);
});

test("TC-G1-2 ชุด 31 ข้อความถูกปฏิเสธทั้งชุด", async ({ page }) => {
  await reset(page);
  await login(page, "staff1");
  const r = await submitUI(page, many(OK_LINE, 31));
  expect(r.status).toBe(400);
  await expect(page.getByTestId("submit-error")).toContainText("30");
  await hold(page, 800);
  await page.goto("/results");
  await page.waitForTimeout(1500);
  expect(await readRows(page)).toHaveLength(0);
  await hold(page);
});

test("TC-G1-3 ชุดว่าง (0 ข้อความ) ถูกปฏิเสธ", async ({ page }) => {
  await reset(page);
  await login(page, "staff1");
  const r = await submitUI(page, "");
  expect(r.status).toBe(400);
  await page.goto("/results");
  await page.waitForTimeout(1500);
  expect(await readRows(page)).toHaveLength(0);
  await hold(page);
});

test("TC-G2-1 ข้อความยาว 500 ตัวอักษรพอดี (มีภาษาไทย) รับ", async ({ page }) => {
  await reset(page);
  await login(page, "staff1");
  const line = lineOf(500);
  expect([...line].length).toBe(500);
  const r = await submitUI(page, [line]);
  expect(r.status).toBe(201);
  const [row] = await waitFinal(page, 1, 30_000);
  expect(row.status).toBe("OK");
  await hold(page);
});

test("TC-G2-2 มีข้อความ 501 ตัวอักษร 1 บรรทัด ปฏิเสธทั้งชุด", async ({ page }) => {
  await reset(page);
  await login(page, "staff1");
  const long = lineOf(501);
  expect([...long].length).toBe(501);
  const r = await submitUI(page, [OK_LINE, long]);
  expect(r.status).toBe(400);
  await expect(page.getByTestId("submit-error")).toContainText("500");
  await page.goto("/results");
  await page.waitForTimeout(1500);
  expect(await readRows(page)).toHaveLength(0);
  await hold(page);
});

test("TC-G2-3 มีบรรทัดว่างแทรก ปฏิเสธทั้งชุด", async ({ page }) => {
  await reset(page);
  await login(page, "staff1");
  const r = await submitUI(page, "where is my order\n\nI want a refund");
  expect(r.status).toBe(400);
  await expect(page.getByTestId("submit-error")).toContainText("ว่าง");
  await page.goto("/results");
  await page.waitForTimeout(1500);
  expect(await readRows(page)).toHaveLength(0);
  await hold(page);
});

test("TC-G3-1 ชุดด่วน 5 ข้อความรับ และ data-urgent=true", async ({ page }) => {
  await reset(page);
  await login(page, "staff1");
  const r = await submitUI(page, many("customer is waiting in chat", 5), true);
  expect(r.status).toBe(201);
  const rows = await waitFinal(page, 5, 30_000);
  expect(rows.every((x) => x.urgent)).toBe(true);
  await hold(page);
});

test("TC-G3-2 ชุดด่วน 6 ข้อความถูกปฏิเสธทั้งชุด", async ({ page }) => {
  await reset(page);
  await login(page, "staff1");
  const r = await submitUI(page, many("customer is waiting in chat", 6), true);
  expect(r.status).toBe(400);
  await page.goto("/results");
  await page.waitForTimeout(1500);
  expect(await readRows(page)).toHaveLength(0);
  await hold(page);
});

test("TC-G4-1 ลำดับ 4:1 ด่วนติดกันไม่เกิน 4 ขณะมีงานปกติรอ", async ({ page }) => {
  await reset(page);
  await login(page, "staff1");
  await setPaused(page, true);
  try {
    expect((await submitUI(page, many("normal email message", 10))).status).toBe(201);
    expect((await submitUI(page, many("urgent chat message", 5, 1), true)).status).toBe(201);
    expect((await submitUI(page, many("urgent chat message", 5, 6), true)).status).toBe(201);
  } finally {
    await setPaused(page, false);
  }
  const rows = await waitFinal(page, 20, 60_000);
  const picks = [...rows].sort((a, b) => (a.seq ?? 0) - (b.seq ?? 0));
  expect(picks.map((r) => r.seq)).toEqual(Array.from({ length: 20 }, (_, i) => i + 1));
  const pattern = picks.map((r) => (r.urgent ? "U" : "N")).join("");
  let streak = 0;
  picks.forEach((r, i) => {
    streak = r.urgent ? streak + 1 : 0;
    const normalWaiting = picks.slice(i + 1).some((x) => !x.urgent);
    if (normalWaiting) expect(streak, `pattern ${pattern}`).toBeLessThanOrEqual(4);
  });
  const thirdNormal = picks.filter((r) => !r.urgent)[2].seq ?? 0;
  expect(picks.filter((r) => r.urgent).every((r) => (r.seq ?? 0) < thirdNormal)).toBe(true);
  expect(pattern).toBe("UUUUNUUUUNUUNNNNNNNN");
  await hold(page);
});

test("TC-G5-1 fail1 ล้ม 1 ครั้ง · fail2 ล้ม 2 ครั้ง แล้วสำเร็จ data-attempts=2 และ 3", async ({ page }) => {
  await reset(page);
  await login(page, "staff1");
  expect((await submitUI(page, ["fail1 please check my order", "fail2 please check my order"])).status).toBe(201);
  const rows = await waitFinal(page, 2, 30_000);
  const by = Object.fromEntries(rows.map((r) => [r.item, r]));
  expect(by["1"]).toMatchObject({ status: "OK", attempts: 2 });
  expect(by["2"]).toMatchObject({ status: "OK", attempts: 3 });
  await hold(page);
});

test("TC-G5-2 poison ล้มครบ 3 ครั้งเป็น ERROR รายการอื่นได้ผลครบ", async ({ page }) => {
  await reset(page);
  await login(page, "staff1");
  expect((await submitUI(page, ["poison message here", `${OK_LINE} 1`, `${OK_LINE} 2`])).status).toBe(201);
  const rows = await waitFinal(page, 3, 30_000);
  const poison = rows.find((r) => r.item === "1")!;
  expect(poison.status).toBe("ERROR");
  expect(poison.attempts).toBe(3);
  expect(rows.filter((r) => r.item !== "1").map((r) => r.status)).toEqual(["OK", "OK"]);
  await hold(page);
});

test("TC-G6-1 งานปกติค้าง 199/200 รับ · 201 ได้ 429 Retry-After 60 · ชุดด่วนยังรับ", async ({ page }) => {
  await reset(page);
  await login(page, "staff1");
  await setPaused(page, true);
  try {
    for (let i = 0; i < 6; i += 1) expect(await submitAPI(page, many(`queued message b${i}`, 30))).toBe(201);
    expect(await submitAPI(page, many("queued message b6", 19))).toBe(201); // P = 199
    const at200 = await submitUI(page, ["message number 200"]); // P + n = 200
    expect(at200.status).toBe(201);
    const at201 = await submitUI(page, ["message number 201"]); // P + n = 201
    expect(at201.status).toBe(429);
    expect(at201.retryAfter).toBe("60");
    await expect(page.getByTestId("submit-error")).toContainText("Retry-After: 60");
    await hold(page, 800);
    const urgent = await submitUI(page, many("customer is waiting in chat", 5), true);
    expect(urgent.status).toBe(201);
    await login(page, "admin1");
    await expect(page.getByTestId("telemetry-pending")).toHaveText("200");
    await hold(page);
  } finally {
    await setPaused(page, false);
  }
});

test("TC-G6-2 P นับทั้งระบบ (2 ทีม + PROCESSING) · P + n = 208/209/216/217 ได้ Retry-After 60/120/120/180", async ({ page }) => {
  await reset(page);
  // 10 items of U2 in flight: the mock starts answering hold50 after ~50 s, so they stay PROCESSING during the checks
  await login(page, "staff2");
  expect(await submitAPI(page, many("hold50 where is my order", 10))).toBe(201);
  await expect.poll(() => countStatus(page, "PROCESSING"), { timeout: 15_000 }).toBe(10);
  await setPaused(page, true);
  try {
    for (let i = 0; i < 3; i += 1) expect(await submitAPI(page, many(`queued message u2b${i}`, 30))).toBe(201);
    await login(page, "staff1");
    for (let i = 0; i < 3; i += 1) expect(await submitAPI(page, many(`queued message u1b${i}`, 30))).toBe(201);
    expect(await submitAPI(page, many("queued message u1b3", 10))).toBe(201); // P = 10 PROCESSING + 190 QUEUED = 200
    for (const [n, seconds] of [[8, "60"], [9, "120"], [16, "120"]] as const) {
      const r = await submitAPIFull(page, many(`rejected message x${n}`, n));
      expect(r.status, `P + n = ${200 + n}`).toBe(429);
      expect(r.retryAfter, `Retry-After at P + n = ${200 + n}`).toBe(seconds);
    }
    const at217 = await submitUI(page, many("rejected message x17", 17));
    expect(at217.status).toBe(429);
    expect(at217.retryAfter).toBe("180");
    await expect(page.getByTestId("submit-error")).toContainText("Retry-After: 180");
    await hold(page, 800);
    // still in flight after the checks (so they were counted), and the rejected batches stored nothing
    await login(page, "staff2");
    expect(await countStatus(page, "PROCESSING")).toBe(10);
    await login(page, "admin1");
    await expect(page.getByTestId("telemetry-pending")).toHaveText("200");
    await hold(page);
  } finally {
    await setPaused(page, false);
  }
});

test("TC-G8-1 เหตุผล 9 ตัวอักษรถูกปฏิเสธ ป้ายไม่เปลี่ยน", async ({ page }) => {
  await reset(page);
  await login(page, "staff1");
  await submitUI(page, [OK_LINE]);
  await waitFinal(page, 1, 30_000);
  await login(page, "reviewer1");
  await waitFinal(page, 1);
  await rowWithText(page, OK_LINE).getByTestId("override-open").click();
  await page.getByTestId("override-status").selectOption("WARN");
  const reason9 = "wrong cat"; // 9 code points
  expect([...reason9].length).toBe(9);
  await page.getByTestId("override-reason").fill(reason9);
  await page.getByTestId("override-submit").click();
  await expect(page.getByTestId("override-error")).toBeVisible();
  await hold(page, 800);
  await page.goto("/results");
  await expect(rowWithText(page, OK_LINE)).toHaveAttribute("data-status", "OK");
  await hold(page);
});

test("TC-G8-2 เหตุผล 10 และ 11 ตัวอักษรรับ ป้ายเดิมยังอยู่ · แก้ซ้ำได้ประวัติครบ 2 แถว", async ({ page }) => {
  await reset(page);
  await login(page, "staff1");
  await submitUI(page, [OK_LINE, WARN_LINE]);
  await waitFinal(page, 2, 30_000);
  await login(page, "reviewer1");
  await waitFinal(page, 2);
  const reason10 = "หมวดไม่ตรง"; // 10 code points
  const reason11 = "wrong label"; // 11 code points
  expect([...reason10].length).toBe(10);
  expect([...reason11].length).toBe(11);
  for (const [text, to, reason, from] of [[OK_LINE, "WARN", reason10, "OK"], [WARN_LINE, "OK", reason11, "WARN"]]) {
    const row = rowWithText(page, text);
    await row.getByTestId("override-open").click();
    await page.getByTestId("override-status").selectOption(to);
    await page.getByTestId("override-reason").fill(reason);
    await page.getByTestId("override-submit").click();
    await expect(page.getByTestId("override-dialog")).toHaveCount(0);
    await expect(row).toHaveAttribute("data-status", to);
    await expect(row).toHaveAttribute("data-original-status", from);
    await hold(page, 600);
  }
  // second override of the same item: both changes are kept with who, when and why; the model's label stays
  const reason2 = "ตรวจซ้ำแล้วหมวดผิด";
  const row = rowWithText(page, OK_LINE);
  await row.getByTestId("override-open").click();
  await page.getByTestId("override-status").selectOption("ALERT");
  await page.getByTestId("override-reason").fill(reason2);
  await page.getByTestId("override-submit").click();
  await expect(page.getByTestId("override-dialog")).toHaveCount(0);
  await expect(row).toHaveAttribute("data-status", "ALERT");
  await expect(row).toHaveAttribute("data-original-status", "OK");
  await page.goto(`/items/${await row.getAttribute("data-id")}`);
  await expect(page.getByTestId("item-status")).toHaveAttribute("data-status", "ALERT");
  const entries = page.getByTestId("override-entry");
  await expect(entries).toHaveCount(2);
  const history = await entries.evaluateAll((els) => els.map((e) => ({ ...(e as HTMLElement).dataset })));
  expect(history.map((h) => [h.from, h.to, h.user, h.reason])).toEqual([
    ["OK", "WARN", "reviewer1", reason10],
    ["WARN", "ALERT", "reviewer1", reason2],
  ]);
  const at = history.map((h) => h.at ?? "");
  for (const t of at) expect(t).toMatch(/^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$/);
  expect(at[0] <= at[1], `${at[0]} then ${at[1]}`).toBe(true);
  await hold(page);
});

test("TC-G8-3 staff ไม่เห็นปุ่มแก้ป้าย และ staff/admin เรียก API แก้ป้ายได้ 403", async ({ page }) => {
  await reset(page);
  await login(page, "staff1");
  await submitUI(page, [OK_LINE]);
  const [row] = await waitFinal(page, 1, 30_000);
  await expect(page.getByTestId("override-open")).toHaveCount(0);
  const asStaff = await page.request.post(`/api/items/${row.id}/override`, { data: { status: "WARN", reason: "staff tries to edit" } });
  expect(asStaff.status()).toBe(403);
  await login(page, "admin1");
  const asAdmin = await page.request.post(`/api/items/${row.id}/override`, { data: { status: "WARN", reason: "admin tries to edit" } });
  expect(asAdmin.status()).toBe(403);
  await hold(page);
});

test("TC-G9-1 อัตราปกติไม่นับ INVALID/ERROR · NA เมื่อไม่มีข้อมูล · เปลี่ยนตามการแก้ป้าย", async ({ page }) => {
  await reset(page);
  await login(page, "staff1");
  await submitUI(page, [
    OK_LINE, "[[DELIVERY:80:120]] when will it arrive", WARN_LINE, "[[REFUND:90:120]] refund please", "help", "poison message",
  ]);
  await waitFinal(page, 6, 30_000);
  await login(page, "reviewer1");
  await page.goto("/report");
  await expect.poll(async () => (await reportRow(page, "U1")).total).toBe("6");
  expect(await reportRow(page, "U1")).toMatchObject({
    nOk: "2", nWarn: "1", nAlert: "1", nInvalid: "1", nError: "1", okRate: "50.0", alert: "red",
  });
  expect(await reportRow(page, "U2")).toMatchObject({ total: "0", okRate: "NA", alert: "none" });
  await hold(page, 1000);
  await page.goto("/results");
  const row = rowWithText(page, WARN_LINE);
  await row.getByTestId("override-open").click();
  await page.getByTestId("override-status").selectOption("OK");
  await page.getByTestId("override-reason").fill("ลูกค้าถามสถานะออเดอร์ปกติ");
  await page.getByTestId("override-submit").click();
  await expect(row).toHaveAttribute("data-status", "OK");
  await page.goto("/report");
  await expect.poll(async () => (await reportRow(page, "U1")).okRate).toBe("75.0");
  expect(await reportRow(page, "U1")).toMatchObject({ nOk: "3", nWarn: "0", alert: "none" });
  await hold(page);
});

test("TC-G10-1 สีแดงที่ 59.9 · ไม่แดงที่ 60.0 และ 60.1", async ({ page }) => {
  test.setTimeout(300_000);
  await reset(page);
  await login(page, "staff1");
  const u1 = [...many(OK_LINE, 82), ...many(WARN_LINE, 55)];
  for (let i = 0; i < u1.length; i += 30) expect(await submitAPI(page, u1.slice(i, i + 30))).toBe(201);
  await waitAllFinalAPI(page, 137);
  await login(page, "staff2");
  expect(await submitAPI(page, [...many(OK_LINE, 3), ...many(WARN_LINE, 2)])).toBe(201);
  await waitAllFinalAPI(page, 5);
  await login(page, "reviewer1");
  await page.goto("/report");
  await expect.poll(async () => (await reportRow(page, "U1")).okRate).toBe("59.9");
  expect((await reportRow(page, "U1")).alert).toBe("red");
  expect(await reportRow(page, "U2")).toMatchObject({ okRate: "60.0", alert: "none" });
  await hold(page, 1500);
  await login(page, "staff1");
  expect(await submitAPI(page, [`${OK_LINE} extra`])).toBe(201);
  await waitAllFinalAPI(page, 138);
  await login(page, "reviewer1");
  await page.goto("/report");
  await expect.poll(async () => (await reportRow(page, "U1")).okRate).toBe("60.1");
  expect((await reportRow(page, "U1")).alert).toBe("none");
  await hold(page);
});

test("TC-G11-1 ปุ่มดาวน์โหลด CSV คอลัมน์และตัวเลขตรงกับ report-row", async ({ page }) => {
  await reset(page);
  await login(page, "staff1");
  await submitUI(page, [OK_LINE, WARN_LINE, "help"]);
  await waitFinal(page, 3, 30_000);
  await login(page, "staff2");
  await submitUI(page, ["[[PAYMENT:90:120]] card declined"]);
  await waitFinal(page, 1, 30_000);
  await login(page, "reviewer1");
  await page.goto("/report");
  await expect.poll(async () => (await reportRow(page, "U2")).total).toBe("1");
  const date = await page.getByTestId("report-date").inputValue();
  const [download] = await Promise.all([page.waitForEvent("download"), page.getByTestId("report-export-csv").click()]);
  const csv = readFileSync(await download.path(), "utf8").trim().split(/\r?\n/);
  expect(csv[0]).toBe("date,unit,total,ok,warn,alert,invalid,error,ok_rate");
  for (const unit of ["U1", "U2"]) {
    const r = await reportRow(page, unit);
    const line = csv.find((l) => l.split(",")[1] === unit)!;
    expect(line).toBe([date, unit, r.total, r.nOk, r.nWarn, r.nAlert, r.nInvalid, r.nError, r.okRate].join(","));
  }
  await hold(page);
});

test("TC-G12-1 staff2 ไม่เห็นข้อความของ U1", async ({ page }) => {
  await reset(page);
  await login(page, "staff1");
  await submitUI(page, [`${OK_LINE} from email team`, WARN_LINE]);
  await waitFinal(page, 2, 30_000);
  await login(page, "staff2");
  await submitUI(page, ["chat customer asks about delivery"]);
  const rows = await waitFinal(page, 1, 30_000);
  expect(rows.map((r) => r.unit)).toEqual(["U2"]);
  await expect(page.locator('[data-testid="result-row"][data-unit="U1"]')).toHaveCount(0);
  await hold(page);
});

test("TC-G12-2 admin1 ส่งงาน ดูผล ดูรายงาน ดูรายละเอียดและสตรีมของข้อความลูกค้าไม่ได้", async ({ page }) => {
  await reset(page);
  const secret = "[[ORDER:90:120]] order 4455 address 99 Sukhumvit";
  await login(page, "staff1");
  expect((await submitUI(page, [secret])).status).toBe(201);
  const [row] = await waitFinal(page, 1, 30_000);
  await login(page, "admin1");
  for (const p of ["/submit", "/results", "/report", `/items/${row.id}`]) {
    await page.goto(p);
    await expect(page).toHaveURL(/\/login/);
    await expect(page.locator("body")).not.toContainText("Sukhumvit");
    await hold(page, 500);
  }
  const r = await page.request.post("/api/batches", { data: { text: OK_LINE, urgent: false } });
  expect(r.status()).toBe(403);
  for (const api of [`/api/items/${row.id}/stream`, "/api/items"]) {
    const res = await page.request.get(api);
    expect(res.status(), api).toBe(403);
    expect(await res.text(), api).not.toContain("Sukhumvit");
  }
  await hold(page);
});

test("TC-G12-3 staff1 เปิด /telemetry และ /report ไม่ได้", async ({ page }) => {
  await login(page, "staff1");
  for (const p of ["/telemetry", "/report"]) {
    await page.goto(p);
    await expect(page).toHaveURL(/\/login/);
    await hold(page, 500);
  }
  expect((await page.request.get("/api/telemetry")).status()).toBe(403);
  await hold(page);
});

test("TC-TEL-1 ส่ง 30 ข้อความ upstream 2 กลุ่ม GPU ได้งานทั้งคู่ และ request id อยู่ใน nginx_access.log", async ({ page }) => {
  await reset(page);
  await login(page, "staff1");
  await submitUI(page, many(OK_LINE, 30));
  const rows = await waitFinal(page, 30, 60_000);
  await login(page, "admin1");
  await expect(page.getByTestId("upstream-row")).toHaveCount(2);
  await expect(page.getByTestId("telemetry-pending")).toHaveText("0");
  for (const up of [GPU0, GPU1]) {
    const c = Number(await page.locator(`[data-testid="upstream-row"][data-upstream="${up}"]`).getAttribute("data-count"));
    expect(c, up).toBeGreaterThan(0);
  }
  const log = readFileSync(path.join(APP_DIR, "logs", "nginx_access.log"), "utf8").split("\n");
  const byId = new Map(log.filter(Boolean).map((l) => [l.split("|")[0], l.split("|")]));
  const seen = new Set<string>();
  for (const r of rows) {
    const line = byId.get(r.requestId);
    expect(line, `request ${r.requestId} in nginx_access.log`).toBeTruthy();
    expect(line![8]).toBe(TAG);
    seen.add(line![2]);
  }
  expect([...seen].sort()).toEqual([GPU0, GPU1]);
  await hold(page);
});

test("TC-FO-1 หยุด mock-ai-1 แล้วส่ง 20 ข้อความ ได้ผลครบไม่มี ERROR", async ({ page }) => {
  test.setTimeout(150_000);
  await reset(page);
  try {
    compose("stop", "mock-ai-1");
    await login(page, "admin1");
    await page.waitForTimeout(10_000);
    await login(page, "staff1");
    expect((await submitUI(page, many(OK_LINE, 20))).status).toBe(201);
    const rows = await waitFinal(page, 20, 60_000);
    expect(rows.filter((r) => r.status === "ERROR")).toHaveLength(0);
    expect(rows.every((r) => r.status === "OK")).toBe(true);
    await login(page, "admin1");
    await expect(page.locator(`[data-testid="upstream-row"][data-upstream="${GPU1}"]`)).toHaveAttribute("data-state", "down");
    await expect(page.locator(`[data-testid="upstream-row"][data-upstream="${GPU0}"]`)).toHaveAttribute("data-state", "up");
    await hold(page);
  } finally {
    compose("start", "mock-ai-1");
  }
});
