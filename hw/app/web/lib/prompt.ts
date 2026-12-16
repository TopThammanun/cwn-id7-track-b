// System prompt shared by the web Dispatcher, Baseline, the trained model, eval and loadgen.
// Must stay identical to hw/app/ai/common/prompt.py (checked by hw/app/ai/tests).
export const SYSTEM_PROMPT = `PLACEHOLDER`;

export function buildMessages(text: string): Array<{ role: "system" | "user"; content: string }> {
  return [
    { role: "system", content: SYSTEM_PROMPT },
    { role: "user", content: text },
  ];
}
