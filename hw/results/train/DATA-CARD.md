# SupportTriage · DATA-CARD (`hw-7b-rt7t0a`)

- **Dataset:** [`bitext/Bitext-customer-support-llm-chatbot-training-dataset`](https://huggingface.co/datasets/bitext/Bitext-customer-support-llm-chatbot-training-dataset) · split `train` · revision `430d1a89bd93bd1fa23c16f29dd53e73f0087443`
- **License:** `cdla-sharing-1.0` (read from the dataset card at download time)
- **Rows in split `train`:** 26,872
- **Pools by row index i:** i%10 in 0–7 train pool = 21,498 · i%10 = 8 validation pool = 2,687 · i%10 = 9 forbidden = 2,687 (never read for training, checkpoint selection or prompt design)
- **SEED:** `2785623519` = int(sha256(nonce)[:8], 16) · train = `sorted(random.Random(SEED).sample(train_pool, 8000))` · val = `sorted(random.Random(SEED).sample(val_pool, 800))`
- **Target:** JSON `{"category", "intent", "reply"}` with `reply` = first ≤ 300 characters of `response`; placeholders such as `{{Order Number}}` kept as is
- **K6 guard:** PASS: 0 exact matches between 8800 train/val texts and 200 hidden_eval texts (whitespace-normalised whole text and sha256); case-only matches: 0
- **split.json ids:** `id` = row index i as a string · `sha256` = sha256 of the UTF-8 `instruction` after trimming

## Rows per category

| category | train | val | total |
|---|---:|---:|---:|
| `ACCOUNT` | 1767 | 173 | 1940 |
| `ORDER` | 1226 | 118 | 1344 |
| `REFUND` | 896 | 91 | 987 |
| `CONTACT` | 605 | 58 | 663 |
| `INVOICE` | 600 | 68 | 668 |
| `PAYMENT` | 603 | 58 | 661 |
| `FEEDBACK` | 605 | 68 | 673 |
| `DELIVERY` | 567 | 60 | 627 |
| `SHIPPING` | 571 | 48 | 619 |
| `SUBSCRIPTION` | 281 | 33 | 314 |
| `CANCEL` | 279 | 25 | 304 |
| **total** | **8000** | **800** | **8800** |

## Rows per intent

| category | intent | train | val |
|---|---|---:|---:|
| `ACCOUNT` | `create_account` | 315 | 31 |
| `ACCOUNT` | `delete_account` | 289 | 34 |
| `ACCOUNT` | `edit_account` | 285 | 27 |
| `ACCOUNT` | `recover_password` | 284 | 28 |
| `ACCOUNT` | `registration_problems` | 295 | 27 |
| `ACCOUNT` | `switch_account` | 299 | 26 |
| `ORDER` | `cancel_order` | 326 | 33 |
| `ORDER` | `change_order` | 301 | 27 |
| `ORDER` | `place_order` | 284 | 32 |
| `ORDER` | `track_order` | 315 | 26 |
| `REFUND` | `check_refund_policy` | 298 | 29 |
| `REFUND` | `get_refund` | 310 | 34 |
| `REFUND` | `track_refund` | 288 | 28 |
| `CONTACT` | `contact_customer_service` | 288 | 28 |
| `CONTACT` | `contact_human_agent` | 317 | 30 |
| `INVOICE` | `check_invoice` | 298 | 35 |
| `INVOICE` | `get_invoice` | 302 | 33 |
| `PAYMENT` | `check_payment_methods` | 301 | 23 |
| `PAYMENT` | `payment_issue` | 302 | 35 |
| `FEEDBACK` | `complaint` | 299 | 32 |
| `FEEDBACK` | `review` | 306 | 36 |
| `DELIVERY` | `delivery_options` | 297 | 24 |
| `DELIVERY` | `delivery_period` | 270 | 36 |
| `SHIPPING` | `change_shipping_address` | 268 | 21 |
| `SHIPPING` | `set_up_shipping_address` | 303 | 27 |
| `SUBSCRIPTION` | `newsletter_subscription` | 281 | 33 |
| `CANCEL` | `check_cancellation_fee` | 279 | 25 |

## Text lengths (code points, trimmed)

| split | min | mean | max |
|---|---:|---:|---:|
| train | 6 | 46.7 | 92 |
| val | 14 | 47.4 | 90 |
