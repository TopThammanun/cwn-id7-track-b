# B09–B11 · Track B GPU-side scripts (yolo2 · Claude sub-agent)

เวลาเริ่ม 2026-12-16T10:10:33.059Z

I've written and rehearsed the GPU-side code for Track B (problem 5). It passes **64/64 tests** offline (`python tests/run_all.py`, under a minute), plus `py_compile` on all 29 Python files and `bash -n` on both shell scripts. Nothing has touched torch, vLLM or a GPU yet: the training entry point and the vLLM launch are checked only by reading the code, not by running them.

**Files** (all under `C:\Work\cwn-id7-track-b\hw\app\ai\`)
- `common/`: `hw.py`, `prompt.py` (all 11 categories and 27 intents, `build_messages`), `parse.py`, `rules.py`, `metrics.py`, plus `chat.py` (shared HTTP calls for eval and loadgen).
- `train/`: `prepare_data.py`, `train_qlora.py`, and `run_train.sh` (checks GPUs are free, sets the phase to `train`, runs on both GPUs, switches to `eval` on success).
- `serve/`: `cluster.sh`, `nginx.conf` (c3), `nginx_c1.conf`, `nginx_c2.conf`, `hw_api_key.conf.example`. Every upstream block starts with `zone ai_backend 64k;` as you asked.
- `eval/`: `eval_hidden.py`, `eval_val.py`, `score_val.py`, plus `smoke.py` (setup-day check) and `first_items.py` (the 10 items for step C1).
- `loadgen/`: `loadgen.py`, `summary.py`, `failover.py`.
- `requirements.txt`, `README.md` (Thai runbook, phase by phase with commands and durations), and `tests/` including `fake_vllm.py`, a fake server that stands in for NGINX plus both replicas.

**Training choice:** plain LoRA on the bf16 base, rank 16 / alpha 32 on all linear layers, 2 epochs, learning rate 2e-4 with cosine decay, global batch 16, 2 GPUs. Reasons:
- The 4B model in bf16 takes about 8 GB, so it fits a 24 GB card.
- It trains about 1.3–1.5× faster than QLoRA.
- The adapter is trained on the same bf16 base that vLLM serves, and it avoids bitsandbytes.
- `--method qlora` is there as a fallback.

At about 3.4M tokens per epoch, my estimate (not measured) is ~35 minutes total on 2× RTX 4090. On 2× RTX 3090 the time guard would stop it around 1.5 epochs; the guard always leaves room for a final validation and packing before 55 minutes.

**What the offline checks covered**
- **Rules and metrics:** the problem §6 example gives 0.656 and 50.0, and every R1–R4 boundary row plus the priority cases come out right.
- **Confidence and parsing:** `ln(0.755)` gives 75, including categories split across several tokens; malformed JSON gives `null`.
- **Split:** 8000 / 800 rows from SEED, no row with i%10 = 9, and the leak guard refuses an exact match with a hidden text.
- **Summaries:** nearest-rank percentiles, `summary.json`, and the failover window rule all check out.
- **Rehearsal against the fake server:** eval output matches the schema, and every `request_id` appears exactly once in the access log within 2 s. Loadgen stopped after two missed levels (capacity 4). In failover the stop landed at +2.008 s, broken streams fell in the right window, and there were 0 errors after it settled.
- **Real NGINX (1.27 in Docker):** `nginx -t` passes on all three configs. A missing or wrong key gives 401, both headers are present, load is spread across both replicas, and failover retries show as `127.0.0.1:8002, 127.0.0.1:8001`.
- **`cluster.sh` in a Linux container (stub vLLM):** key creation, config switch and reload, and `stop-gpu1` killing every GPU 1 process (even one that left its group) while GPU 0 is untouched.

**Still unproven until the rental:** whether training runs under the installed transformers 5 / PEFT / PyTorch versions (DDP, memory, speed); whether vLLM accepts the flags and loads the adapter; and real capacity numbers. Step 7 of setup in the runbook is a 6-minute rehearsal that tests these before the 60-minute training clock starts.

**Decisions for you**
- **"QLoRA" wording:** the root README says "+ QLoRA" but the default is LoRA. Either change the wording or run with `--method qlora`.
- **GPU 1 during c1/c2:** its replica stays running but outside NGINX, which saves two restarts. That needs a line in `SERVING.md`; set `KEEP_GPU1=0` if you'd rather shut it down.

**Contract ambiguities I resolved** (all listed in the runbook so the web team matches)
- **Parsing:** the text must parse as one JSON object whose `category`, `intent` and `reply` are all strings, with no code-fence stripping; anything else, or missing logprobs, gives `answer = null`.
- **Rounding:** metrics use exact fractions and round once, half up.
- **Validation `truth`:** stored in the same shape as `answer`, with `conf_pct` set to 100.
- **Status 0:** used for connection failures and for any timeout, even if headers had arrived.
- **`stream_broken`:** true only when a 200 stream ends before `[DONE]`; our own timeout doesn't count.
- **Level end:** loadgen stops sending new requests at 70 s but reads open ones to completion.
- **Failover window:** a request that starts before second 30 and finishes after the stop counts in [30, 40).
