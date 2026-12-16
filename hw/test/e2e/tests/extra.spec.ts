// FR coverage beyond the central rules: /results filter + copy button (FR-19), cross-unit detail page,
// GPU-side scripts rehearsal (FR-18, offline) and the Live Training Dashboard in demo mode.
import { execFileSync, spawn } from "node:child_process";
import { fileURLToPath } from "node:url";
import { expect, hold, login, reset, submitUI, TAG, test, waitFinal } from "./helpers";

const AI_DIR = fileURLToPath(new URL("../../../app/ai/", import.meta.url));
const DASH_DIR = fileURLToPath(new URL("../../../app/dashboard/", import.meta.url));

test("TC-UI-1 ตัวกรองสถานะบน /results · ปุ่มคัดลอกคำตอบร่าง · staff ทีมอื่นเปิดหน้ารายละเอียดไม่ได้", async ({ page }) => {
  await reset(page);
  await page.context().grantPermissions(["clipboard-read", "clipboard-write"]);
  await login(page, "staff1");
  await submitUI(page, ["[[REFUND:90:120]] refund please", "[[ORDER:59:120]] where is it", "where is my order"]);
  await waitFinal(page, 3, 30_000);
  await page.getByTestId("result-filter").selectOption("ALERT");
  await expect(page.getByTestId("result-row")).toHaveCount(1);
  await expect(page.getByTestId("result-row")).toHaveAttribute("data-status", "ALERT");
  await hold(page, 1000);
  await page.getByTestId("result-filter").selectOption("ALL");
  await expect(page.getByTestId("result-row")).toHaveCount(3);
  const id = await page.getByTestId("result-row").filter({ hasText: "refund please" }).getAttribute("data-id");
  await page.goto(`/items/${id}`);
  await expect(page.getByTestId("item-status")).toHaveAttribute("data-status", "ALERT");
  await page.getByTestId("reply-copy").click();
  await expect(page.getByTestId("reply-copied")).toBeVisible();
  expect(await page.evaluate(() => navigator.clipboard.readText())).toBe("x".repeat(120));
  await hold(page, 1200);
  await login(page, "staff2");
  await page.goto(`/items/${id}`);
  await expect(page).toHaveURL(/\/login/);
  expect((await page.request.get(`/api/items/${id}/stream`)).status()).toBe(403);
  await hold(page);
});

test("TC-AI-1 ซ้อมสคริปต์ฝั่ง GPU แบบออฟไลน์ (เตรียมข้อมูล · prompt · parse · วัดผล · loadgen สตรีม · failover) ผ่านทุกข้อ", async ({ page }) => {
  test.setTimeout(300_000);
  let out = "";
  let ok = true;
  try {
    out = execFileSync("python", ["-m", "pytest", "-q", "-p", "no:cacheprovider"], {
      cwd: AI_DIR, encoding: "utf8", stdio: "pipe", timeout: 280_000,
    });
  } catch (err) {
    ok = false;
    out = String((err as { stdout?: string }).stdout ?? err);
  }
  const summary = out.trim().split("\n").at(-1) ?? "";
  await page.setContent(
    `<body style="font:14px ui-monospace,Consolas,monospace;background:#111;color:#e6e6e6;padding:16px">
     <h3 style="color:#ffd600">${TAG} · hw/app/ai · python -m pytest</h3><pre id="out"></pre></body>`,
  );
  await page.locator("#out").evaluate((el, text) => { el.textContent = text; }, out.split("\n").slice(-25).join("\n"));
  await hold(page, 2500);
  expect(ok, out.slice(-2000)).toBe(true);
  expect(summary).toMatch(/\d+ passed/);
  expect(summary).not.toMatch(/failed|error|skipped|xfail|xpass|deselected/);
});

test("TC-DASH-1 Live Training Dashboard โหมด demo มี 4 ช่องและมุมจอครบ", async ({ page }) => {
  test.setTimeout(120_000);
  const server = spawn("node", ["server.mjs", "--demo"], {
    cwd: DASH_DIR,
    env: { ...process.env, TRACK: "B", TAG, NONCE: "rt7t0axiapsj", DASH_PORT: "3555" },
    stdio: "ignore",
  });
  try {
    await expect.poll(async () => {
      try {
        return (await page.request.get("http://127.0.0.1:3555/")).status();
      } catch {
        return 0;
      }
    }, { timeout: 60_000 }).toBe(200);
    await page.setViewportSize({ width: 1280, height: 720 });
    await page.goto("http://127.0.0.1:3555/");
    for (const id of ["#p1", "#p2", "#p3", "#p4"]) await expect(page.locator(id)).toBeVisible();
    await expect(page.locator("#tag")).toContainText(TAG);
    await expect(page.locator("body")).toContainText("rt7t0axiapsj");
    await expect(page.locator("#clock")).toContainText(/\d{2}:\d{2}:\d{2}/);
    await expect(page.locator("#gpus")).not.toBeEmpty({ timeout: 20_000 });
    await hold(page, 6000);
  } finally {
    server.kill();
  }
});
