// Problem 5 §9 minimum test cases (R1–R4, G7, streaming) — one message per test.
import { expect, hold, login, reset, setPaused, submitUI, test, waitFinal } from "./helpers";

const CASES: Array<[string, string, string]> = [
  ["TC-R1-1", "[[REFUND:74:120]] refund please", "WARN"],
  ["TC-R1-2", "[[REFUND:75:120]] refund please", "ALERT"],
  ["TC-R1-3", "[[REFUND:76:120]] refund please", "ALERT"],
  ["TC-R1-4", "[[CANCEL:75:120]] what is the cancellation fee", "ALERT"],
  ["TC-R1-5", "[[PAYMENT:75:120]] my payment failed", "ALERT"],
  ["TC-R2-1", "[[ORDER:59:120]] where is it", "WARN"],
  ["TC-R2-2", "[[ORDER:60:120]] where is it", "OK"],
  ["TC-R2-3", "[[ORDER:61:120]] where is it", "OK"],
  ["TC-R3-1", "[[ORDER:90:19]] where is it", "WARN"],
  ["TC-R3-2", "[[ORDER:90:20]] where is it", "OK"],
  ["TC-R3-3", "[[ORDER:90:21]] where is it", "OK"],
  ["TC-R4-1", "help", "INVALID"],
  ["TC-R4-2", "helps", "OK"],
  ["TC-R4-3", "help!!", "OK"],
  ["TC-R4-4", "[[BILLING:90:120]] refund please", "INVALID"],
  ["TC-PRI-1", "[[PAYMENT:90:10]] card declined", "ALERT"],
  ["TC-PRI-2", "[[REFUND:90:120]] hi", "INVALID"],
];

for (const [id, line, expected] of CASES) {
  test(`${id} "${line}" → ${expected}`, async ({ page }) => {
    await reset(page);
    await login(page, "staff1");
    const r = await submitUI(page, [line]);
    expect(r.status).toBe(201);
    const [row] = await waitFinal(page, 1, 30_000);
    expect(row.item).toBe("1");
    expect(row.status).toBe(expected);
    expect(row.original).toBe(expected);
    await hold(page);
  });
}

test("TC-SSE-1 คำตอบร่างใน reply-draft ยาวขึ้นอย่างน้อย 3 ครั้งก่อนสถานะสุดท้าย · data-ttft-ms เป็นจำนวนเต็ม > 0", async ({ page }) => {
  await reset(page);
  await login(page, "staff1");
  await setPaused(page, true);
  try {
    expect((await submitUI(page, ["[[ORDER:90:120]] where is it"])).status).toBe(201);
    await page.goto("/results");
    await page.getByTestId("result-open").first().click();
    await page.waitForURL(/\/items\/\d+$/);
    const draft = page.getByTestId("reply-draft");
    await expect(draft).toHaveText("");
    // the EventSource has its first "snapshot" (subscribed) before the Dispatcher may start the item
    await expect(draft).toHaveAttribute("data-stream", "open");
    // count only strictly increasing draft lengths seen while the status is not final yet
    await page.evaluate(() => {
      const w = window as unknown as { __lens: number[]; __final: boolean };
      w.__lens = [];
      w.__final = false;
      const el = document.querySelector('[data-testid="reply-draft"]')!;
      const st = () => document.querySelector('[data-testid="item-status"]')?.getAttribute("data-status") ?? "";
      new MutationObserver(() => {
        if (w.__final) return;
        if (["OK", "WARN", "ALERT", "INVALID", "ERROR"].includes(st())) {
          w.__final = true; // a growth that lands together with the final status is not counted
          return;
        }
        const n = (el.textContent ?? "").length;
        if (n > (w.__lens.at(-1) ?? 0)) w.__lens.push(n);
      }).observe(document.body, { subtree: true, childList: true, characterData: true, attributes: true });
    });
    await setPaused(page, false);
    await expect(page.getByTestId("item-status")).toHaveAttribute("data-status", "OK", { timeout: 30_000 });
    const { lens, final } = await page.evaluate(() => {
      const w = window as unknown as { __lens: number[]; __final: boolean };
      return { lens: w.__lens, final: w.__final };
    });
    expect(final, "the change to the final status was observed").toBe(true);
    expect(lens.length, `draft lengths before the final status ${JSON.stringify(lens)}`).toBeGreaterThanOrEqual(3);
    await expect(draft).toHaveText("x".repeat(120));
    const ttft = await draft.getAttribute("data-ttft-ms");
    expect(ttft).toMatch(/^\d+$/);
    expect(Number(ttft)).toBeGreaterThan(0);
    await hold(page, 1500);
  } finally {
    await setPaused(page, false);
  }
});
