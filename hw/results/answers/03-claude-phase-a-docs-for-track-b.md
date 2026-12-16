# A1–A4 · Phase A docs for Track B (yolo2 · Claude sub-agent)

เวลาเริ่ม 2026-12-16T10:11:48.518Z

I wrote all five Phase A documents for Track B · problem 5 SupportTriage, in Thai, following the structure of the teacher's BeanDoctor/SiteFleet examples. Checks run: all 54 interview quotes match the problem file word for word at the cited line, and all 4 Mermaid diagrams render with Mermaid 10.9.1 and 11.4.1 in the browser. Every test-case id the docs reference exists in TEST-DATA. Every boundary number was checked against the README and the problem file.

| File (`C:\Work\cwn-id7-track-b\hw\docs\`) | Lines | Content |
|---|---|---|
| `USER-STORIES.md` | 325 | **24 stories: Must 20 · Should 2 · Could 2**. Every story uses one of the 3 roles and quotes speaker + line. Out-of-scope items (auto-send, other languages, image files) are listed separately. |
| `REQUIREMENTS.md` | 151 | FR-01…FR-19 · all 16 rules BR-G1…BR-R4 with 3 boundary points · 10 NFRs (2,000 ms · 15.0 tok/s · <1% · ≥0.850 · ≥+0.050, plus 600 s, 60 s, privacy, key secrecy, Asia/Bangkok, evidence) · traceability US→FR/BR/NFR and back; every Must has at least one requirement. |
| `DESIGN.md` | 816 | The 4 diagrams, the Dispatcher↔NGINX API contract with SSE chunks and a worked conf_pct example, G3/G4/G5/G6 design, the streaming path, telemetry, report, all 5 web-spec parts with our values, mock vs gpu, NGINX config, GPU side, security. |
| `TEST-DATA.md` | 285 | The 18 minimum cases from §9 plus extras, the TC-SSE-1 steps, conf_pct/parser unit data, data for G1–G12, load-balance/failover cases, the expected results under `BUG_MODE=1`, and the GPU-side data. |
| `BUGS-SECRET.md` | 58 | Bug 1: R1 `>=75`→`>75`. Bug 2: R2 `<60`→`<=60`. Bug 3: G6 `<=200`→`<200`. Each lists file location, the exposing value, and the TCs/V-row (V2/V3/V11) that catch it. |

**Choices I made that the code needs to match:**
1. **Textarea parsing:** CRLF becomes LF, one trailing `\n` is dropped, and any other empty or whitespace-only line is rejected under G2 (400).
2. **Mock prefix:** regex `^\[\[([A-Za-z_]+):([0-9]{1,3}):([0-9]{1,4})\]\]( |$)`, applied after trimming, shared by `rules.ts` and the mock. A line that is only a prefix counts as blank (400).
3. **What is stored and sent:** `content_text` is the trimmed line including the prefix, and it is sent unchanged as the user message in both modes. `data-item` is `position`, starting at 1.
4. **Mock behaviour:** a category outside the 11 gets intent `unknown`. The mock waits `MOCK_DELAY_MS` before the first content chunk. The category is one token; all other tokens have logprob 0.
5. **What counts as a failed attempt:** non-200, timeout, a stream that ends before `[DONE]`, a missing or non-string `category`/`intent`/`reply`, or no logprob token covering the category value. A category outside the 11 is a success that becomes INVALID.
6. **Streaming:** `ttft_ms` comes from the attempt that succeeds. Each attempt start publishes `reply:''` to clear the draft. SSE events are plain `data:{id,status,attempts,reply,ttft_ms}`, then `event: done`, with a `: ping` every 15 s.
7. **Route paths I made up:** `POST /api/auth/login` and `/api/auth/logout`; `POST /api/items/<id>/override` (200/400/403/409, targets OK/WARN/ALERT/INVALID, only items with a final status, ERROR items allowed); `GET /api/report/csv?date=` with no BOM.
8. **Env and page behaviour:** env names `AI_MODEL=triage`, `UPSTREAMS`, `DISPATCH_CONCURRENCY`. `/results` and `/telemetry` refresh every 2 s. On startup, leftover PROCESSING items go back to QUEUED.
9. **NGINX:** `proxy_connect_timeout 2s`, `proxy_read_timeout 60s`, and `add_header` at server level. In mock mode the key include file is generated from `AI_API_KEY` when the container starts.
10. **Bug code:** the helper names in `BUGS-SECRET.md` (`isMoneyAlert`, `isLowConfidence`, `fitsQueueCap`) are examples only; the doc names `rules.ts` and `api/batches/route.ts` as the locations.
11. **Test data:** report counts OK/WARN 81/54 → 60.0, 82/55 → 59.9, 83/55 → 60.1. Override reasons are `wrong cat` (9), `wrong cat.` (10), `wrong label` (11), plus Thai versions.

The rendering check files are in `C:\Users\topto\AppData\Local\Temp\claude\C--Work-Teaching-CWN2026\bd22661d-78f1-4615-bac2-cb3e645a67da\scratchpad\mmd\` (`test_*.html`, `st7b_design_v11.png`). I ran no git commands.
