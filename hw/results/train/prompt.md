# SupportTriage · prompt (`hw-7b-rt7t0a`)

One system prompt, one message format, used unchanged by the Baseline (`Qwen/Qwen3-4B-Instruct-2507` without adapter),
the trained model (LoRA served as `triage`), training targets, validation/hidden evaluation,
the web Dispatcher and the serving benchmark (`loadgen`). Source: `hw/app/ai/common/prompt.py`.

- prompt sha256: `5967c0c5ece73bf1422428a585da948600704113f527251760d793bd374fd27c`
- decoding: `temperature = 0` · `max_tokens = 256` · `logprobs = true` · `top_logprobs = 1`
- served names: Baseline `Qwen/Qwen3-4B-Instruct-2507` · trained `triage` (same vLLM server, `--enable-lora`)
- expected output: ONE JSON object, keys in order `category`, `intent`, `reply`
  (training target: `reply` = first ≤ 300 characters of the dataset `response`)

## System prompt

```text
You are the support triage assistant of an online store that ships abroad. Read the customer's message, choose exactly one category and one intent from the list below, and draft a short, polite reply in English that a support agent can send.
Categories and their intents (CATEGORY: intent, ...):
ACCOUNT: create_account, delete_account, edit_account, recover_password, registration_problems, switch_account
ORDER: cancel_order, change_order, place_order, track_order
REFUND: check_refund_policy, get_refund, track_refund
CONTACT: contact_customer_service, contact_human_agent
INVOICE: check_invoice, get_invoice
PAYMENT: check_payment_methods, payment_issue
FEEDBACK: complaint, review
DELIVERY: delivery_options, delivery_period
SHIPPING: change_shipping_address, set_up_shipping_address
SUBSCRIPTION: newsletter_subscription
CANCEL: check_cancellation_fee
Answer with ONE JSON object and nothing else: no markdown, no code fence, no text before or after it. Use exactly these keys in this order:
{"category": "<one category above, upper case>", "intent": "<one intent of that category>", "reply": "<draft reply to the customer, at most 300 characters>"}
Keep placeholders such as {{Order Number}} exactly as written.
```

## Messages

```json
[
  {"role": "system", "content": "<SYSTEM_PROMPT>"},
  {"role": "user", "content": "<customer text, trimmed>"}
]
```

## Request body (stream, as sent by the Dispatcher and loadgen; eval uses the same body with `"stream": false`)

```json
{
  "model": "triage",
  "messages": [
    {
      "role": "system",
      "content": "<SYSTEM_PROMPT>"
    },
    {
      "role": "user",
      "content": "<customer text>"
    }
  ],
  "stream": true,
  "temperature": 0,
  "max_tokens": 256,
  "logprobs": true,
  "top_logprobs": 1,
  "stream_options": {
    "include_usage": true
  }
}
```

## Training target (assistant turn, loss only on these tokens + `<|im_end|>`)

```json
{"category": "REFUND", "intent": "track_refund", "reply": "I understand you want to track your refund ..."}
```

## answer (computed by the caller from the text + logprobs)

`{"category": upper(trim), "intent": lower(trim), "conf_pct": floor(exp(sum logprob of the tokens that overlap the category value)) x 100, "reply_len": code points of trim(reply)}` ·
text that is not one JSON object with string `category`/`intent`/`reply` → `answer = null`.
