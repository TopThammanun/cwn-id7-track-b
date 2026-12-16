import assert from "node:assert/strict";
import test from "node:test";
import {
  bugMode,
  codePoints,
  customerText,
  evaluate,
  type FinalStatus,
  formatRate,
  isRed,
  maxUrgentItems,
  okRateTenths,
  overPendingLimit,
  reasonOk,
  retryAfterSeconds,
  splitLines,
} from "../lib/rules.ts";

delete process.env.BUG_MODE;

test("bug mode is off when BUG_MODE is unset", () => {
  assert.equal(bugMode(), false);
});

// Only the planted confidence boundaries have a different status in bug mode.
function checkStatus(
  rule: string,
  category: string,
  conf_pct: number,
  reply_len: number,
  text: string,
  expected: FinalStatus,
  withBug: FinalStatus = expected,
) {
  const answer = { category, intent: "test", conf_pct, reply_len };
  const line = `[[${category}:${conf_pct}:${reply_len}]] ${text}`;
  test(`${rule} ${line} → ${expected}`, () => {
    assert.equal(evaluate(answer, line, false).status, expected, "bug=false");
    assert.equal(evaluate(answer, line, true).status, withBug, "bug=true");
  });
}

for (const [category, text] of [
  ["REFUND", "refund please"],
  ["CANCEL", "what is the cancellation fee"],
  ["PAYMENT", "card declined"],
]) {
  checkStatus("R1", category, 74, 120, text, "WARN");
  checkStatus("R1", category, 75, 120, text, "ALERT", "WARN");
  checkStatus("R1", category, 76, 120, text, "ALERT");
}

for (const [category, text] of [
  ["ORDER", "where is it"],
  ["DELIVERY", "when will it arrive"],
  ["ACCOUNT", "reset my password"],
  ["CONTACT", "contact support"],
  ["INVOICE", "send my invoice"],
  ["FEEDBACK", "leave a review"],
  ["SHIPPING", "change shipping address"],
  ["SUBSCRIPTION", "renew my subscription"],
]) {
  checkStatus("R2", category, 59, 120, text, "WARN");
  checkStatus("R2", category, 60, 120, text, "OK", "WARN");
  checkStatus("R2", category, 61, 120, text, "OK");
}
checkStatus("R2", "ACCOUNT", 74, 120, "reset my password", "OK");

checkStatus("R3", "ORDER", 90, 0, "where is it", "WARN");
checkStatus("R3", "ORDER", 90, 19, "where is it", "WARN");
checkStatus("R3", "ORDER", 90, 20, "where is it", "OK");
checkStatus("R3", "ORDER", 90, 21, "where is it", "OK");

for (const [text, expected] of [
  ["help", "INVALID"],
  ["helps", "OK"],
  ["help!!", "OK"],
  ["   help   ", "INVALID"],
  ["   helps   ", "OK"],
  ["abc😀", "INVALID"],
] as const) {
  test(`R4 trimmed customer text "${text}" → ${expected}`, () => {
    const answer = { category: "ORDER", intent: "cancel_order", conf_pct: 90, reply_len: 120 };
    assert.equal(evaluate(answer, text, false).status, expected);
    assert.equal(evaluate(answer, text, true).status, expected);
  });
}
checkStatus("R4", "REFUND", 90, 120, "help", "INVALID");
checkStatus("R4", "REFUND", 90, 120, "helps", "ALERT");
checkStatus("R4/G7", "BILLING", 90, 120, "refund please", "INVALID");

checkStatus("G7", "PAYMENT", 90, 10, "card declined", "ALERT");
checkStatus("G7", "REFUND", 90, 120, "hi", "INVALID");
checkStatus("G7", "ORDER", 59, 10, "where is it", "WARN");
checkStatus("G7", "BILLING", 50, 5, "hi", "INVALID");
checkStatus("G7", "CANCEL", 74, 10, "what is the cancellation fee", "WARN");
checkStatus("G7", "REFUND", 75, 120, "hi", "INVALID");
checkStatus("G7", "ORDER", 60, 19, "where is it", "WARN");

test("G2 trims lines, preserves mock prefixes and ignores one final line break", () => {
  const line = "[[REFUND:90:120]] refund please";
  assert.equal(customerText(`  ${line}  `), "refund please");
  assert.deepEqual(splitLines(`  ${line}  \r\n a \r\nhi\r\n`), { lines: [line, "a", "hi"] });
});

for (const [label, line, length] of [
  ["ASCII", "a".repeat(499), 499],
  ["ASCII", "a".repeat(500), 500],
  ["ASCII", "a".repeat(501), 501],
  ["Thai", "ที่".repeat(166) + "ok", 500],
  ["Thai", "ที่".repeat(167), 501],
  ["emoji", "😀".repeat(500), 500],
  ["padded", "  " + "a".repeat(500) + "  ", 500],
  ["prefixed", "[[REFUND:90:120]] " + "a".repeat(500), 500],
  ["prefixed", "[[REFUND:90:120]] " + "a".repeat(501), 501],
  ["prefix only", "[[ORDER:90:120]] ", 0],
  ["blank", "", 0],
  ["whitespace", "   ", 0],
] as const) {
  test(`G2 ${label} line with ${length} customer code points`, () => {
    assert.equal(codePoints(customerText(line)), length);
    const result = splitLines(`where is it\n${line}\nhelps`);
    if (length === 0 || length === 501) {
      assert.ok("error" in result);
      assert.match(result.error, /บรรทัดที่ 2.*\(G2\)/);
      assert.ok(!("lines" in result));
    } else {
      assert.deepEqual(result, { lines: ["where is it", line.trim(), "helps"] });
    }
  });
}

test("G3 urgent batches have a maximum of five items", () => {
  assert.equal(maxUrgentItems(), 5);
});

// P, n, over limit, over limit with bug, Retry-After in seconds.
for (const [pending, n, over, withBug, seconds] of [
  [180, 19, false, false, 60],
  [199, 1, false, true, 60],
  [191, 9, false, true, 60],
  [192, 9, true, true, 60],
  [200, 1, true, true, 60],
  [200, 8, true, true, 60],
  [200, 9, true, true, 120],
  [200, 17, true, true, 180],
  [270, 30, true, true, 780],
] as const) {
  test(`G6 ${pending} + ${n} = ${pending + n}, Retry-After = ${seconds}s`, () => {
    assert.equal(overPendingLimit(pending, n, false), over, "bug=false");
    assert.equal(overPendingLimit(pending, n, true), withBug, "bug=true");
    assert.equal(retryAfterSeconds(pending, n), seconds);
  });
}

for (const [reason, length, accepted] of [
  ["wrong cat", 9, false],
  ["   wrong cat   ", 9, false],
  ["ผิด", 3, false],
  ["ผิดหมวดนะ", 9, false],
  ["12345678😀", 9, false],
  ["wrong cat.", 10, true],
  ["ตอบผิดหมวด", 10, true],
  ["wrong label", 11, true],
  ["ผิดหมวดแล้ว", 11, true],
] as const) {
  test(`G8 "${reason}" has ${length} trimmed code points`, () => {
    assert.equal(codePoints(reason), length);
    assert.equal(reasonOk(reason), accepted);
  });
}

// OK, WARN, ALERT, rounded tenths, display, red flag.
for (const [ok, warn, alert, tenths, display, red] of [
  [82, 55, 0, 599, "59.9", true],
  [81, 54, 0, 600, "60.0", false],
  [83, 55, 0, 601, "60.1", false],
  [3, 1, 1, 600, "60.0", false],
  [2, 2, 1, 400, "40.0", true],
  [2, 0, 1, 667, "66.7", false],
  [5994, 4006, 0, 599, "59.9", true],
  [5995, 4005, 0, 600, "60.0", false],
  [5996, 4004, 0, 600, "60.0", false],
  [1, 0, 0, 1000, "100.0", false],
  [1, 1, 0, 500, "50.0", true],
  [0, 1, 0, 0, "0.0", true],
  [0, 0, 0, null, "NA", false],
] as const) {
  test(`G9/G10 ${ok}/${ok + warn + alert} → ${display}, red=${red}`, () => {
    const rate = okRateTenths(ok, warn, alert);
    assert.equal(rate, tenths);
    assert.equal(formatRate(rate), display);
    assert.equal(isRed(rate), red);
  });
}
