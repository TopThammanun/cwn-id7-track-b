# SupportTriage · ฝั่ง GPU (แทร็ก B · `hw-7b-rt7t0a`)

โค้ดชุดนี้รันบนเครื่องที่เช่าจาก Vast.ai (1 เครื่อง × 2 GPU VRAM ≥ 24 GB) ตั้งแต่ระยะ M ถึงจบระยะ C
เทรน `Qwen/Qwen3-4B-Instruct-2507` ด้วย LoRA → เปิด vLLM 1 replica ต่อ GPU หลัง NGINX → วัดคุณภาพ → วัด Serving 3 แบบ → Failover

| ค่า | ใช้ที่ |
|---|---|
| nonce `rt7t0axiapsj` · ป้ายเครื่อง `hw-7b-rt7t0a` · SEED `2785623519` | `common/hw.py` (ตรวจสูตรตอน import) |
| recorder `--examinee 7b` | ขั้นที่ 2 ของคู่มือนี้ |
| Baseline = `Qwen/Qwen3-4B-Instruct-2507` · โมเดลที่เทรน = LoRA ชื่อ `triage` | vLLM ตัวเดียวกันตอบทั้ง 2 ชื่อ |
| upstream GPU 0 = `127.0.0.1:8001` · GPU 1 = `127.0.0.1:8002` · NGINX `:8080` | `serve/` |

## โครงไฟล์

| ไฟล์ | ช่วง (`phase`) | หน้าที่ |
|---|---|---|
| `common/hw.py` · `prompt.py` · `parse.py` · `rules.py` · `metrics.py` · `chat.py` | ทุกช่วง | ค่าคงที่ ORDER เวลา UTC · system prompt ชุดเดียว · แปลงข้อความเป็น `answer` · กติกา R1–R4 + G7 · ตัวชี้วัดข้อ 6 · เรียก HTTP (non-stream / SSE) |
| `train/prepare_data.py` | `setup` | ดาวน์โหลด Bitext · แบ่ง 8,000 / 800 ด้วย SEED · `split.json` `DATA-CARD.md` `prompt.md` · ตัวกัน K6 |
| `train/train_qlora.py` · `train/run_train.sh` | `train` | LoRA บน 1–2 GPU · `train-log.csv` `val-log.csv` `train-config.json` `model-card.json` `curves.png` `weights/adapter/` `weights/adapter.tar.gz` |
| `serve/cluster.sh` · `nginx_c1.conf` `nginx_c2.conf` `nginx.conf` · `hw_api_key.conf.example` | `eval`–`failover` | เปิด/ปิด replica · สลับ NGINX · ฆ่า GPU 1 ตอน Failover |
| `eval/eval_val.py` · `eval/score_val.py` | `eval` | validation 800 แถว × 2 โมเดล → `val_predictions.jsonl` · ตัวเลขของ `COMPARE.md` |
| `eval/eval_hidden.py` | `eval` | ชุดวัดผลลับ 200 ข้อความ → `baseline_predictions.jsonl` · `predictions.jsonl` |
| `eval/smoke.py` · `eval/first_items.py` | `setup` · `serve` | ซ้อม server 1 ตัว · 10 รายการแรกของ ORDER สำหรับขั้น C1 |
| `loadgen/loadgen.py` · `summary.py` · `failover.py` | `load` · `failover` | ยิงโหลดแบบ closed-loop สตรีม · `summary.json` · `failover_timeline.json` |
| `tests/` | เครื่องเรา | ซ้อมทุกสคริปต์กับ server ปลอม (`tests/fake_vllm.py`) · `python tests/run_all.py` |

## วิธีเทรนที่เลือกและเหตุผล

| ค่า | ใช้ | เหตุผล |
|---|---|---|
| `method` | **`lora`** (base bf16 ไม่ quantize) · มี `--method qlora` สำรอง | 4B ใน bf16 ใช้ ~8 GB พอดีกับการ์ด 24 GB · เร็วกว่า QLoRA ราว 1.3–1.5 เท่าเพราะไม่ต้อง dequantize ทุกชั้น · adapter เทรนบน base แบบเดียวกับที่ vLLM เสิร์ฟ (bf16) จึงไม่มีความต่าง 4-bit ↔ bf16 · ไม่ต้องพึ่ง bitsandbytes ที่มักไม่ตรงกับ torch รุ่นที่ vLLM ดึงมา |
| `lora_rank` | 16 (alpha 32, dropout 0.05, ทุก linear: q k v o gate up down) | ~33M พารามิเตอร์ พอสำหรับ 11 หมวด 27 เจตนา + รูปแบบคำตอบ · vLLM `--max-lora-rank 16` |
| `epochs` | 2 (ตัวกันเวลาหยุดเองก่อน 55 นาที) | M4c ต้องมี train/val loss ≥ 2 epoch · งานจัดหมวดของ Bitext ง่าย 1–2 epoch พอ |
| `batch_size` | 16 รวม (8 ต่อ GPU × 2 GPU หรือ 8 × accum 2 บน 1 GPU) | step และ LR schedule เหมือนกันทั้ง 1 และ 2 GPU · 500 step ต่อ epoch |
| `learning_rate` | 2e-4 · warm-up 20 step · cosine ลงถึง 10% | ค่ามาตรฐานของ LoRA |
| `gpus` | 2 (DDP ผ่าน `torchrun`) ถ้ามี | ตัวอย่างละ ~425 token (system prompt ~300) × 8,000 แถว ≈ 3.4M token ต่อ epoch · ประเมิน 2× RTX 4090 ≈ 15 นาที/epoch (2 epoch + วัด ≈ 35 นาที) · 2× RTX 3090 ≈ 30 นาที/epoch (ตัวกันเวลาหยุดที่ ~1.5 epoch) · เกินเวลาเมื่อไร ตัวกันเวลาหยุด วัดครั้งสุดท้าย แล้วเก็บ checkpoint ที่ดีที่สุด |
| loss | เฉพาะ token ของ JSON คำตอบ + `<|im_end|>` | prompt ถูก tokenize แยกเหมือนที่ vLLM เห็นตอนเสิร์ฟ |
| `val_metric` | `macro_f1_category` ของหมวดที่อ่านจากการ generate แบบ greedy 24 token บน validation 200 แถวคงที่ (`sorted(Random(SEED).sample(range(800), 200))`) · `val_loss` บน validation ครบ 800 แถว | คุมเวลาวัดต่อ epoch ไว้ ~1–1.5 นาที · เลือก checkpoint จาก validation เท่านั้น |

## ก่อนเช่าเครื่อง (เครื่องเรา · ไม่มีค่าเช่า)

1. ซ้อมโค้ดทั้งหมดแบบไม่ใช้ GPU (~1 นาที) ต้องผ่านทุกข้อ

   ```bash
   cd hw/app/ai
   pip install --user pytest aiohttp
   python tests/run_all.py
   ```

2. ทำขั้นที่ 1 ของระบบหลักฐานใน README กลาง: branch `evidence-live` ที่มี `evidence/live/TAG` = `hw-7b-rt7t0a` · fine-grained token `hw-evidence-7b` (Contents: Read and write เฉพาะ `cwn-id7-track-b`) เก็บใน `.env` เป็น `GH_EVIDENCE_TOKEN` · storage state ของ Vast.ai สำหรับ dashboard
3. ตรวจไฟล์จาก `t0_kit/`

   ```bash
   sha256sum recorder.py                                   # 954d3c36115e00a9f0d90f5f1024283e3d6addc6126e3ac0ead50517545d4f3a
   grep p05 SHA256SUMS.txt; sha256sum hidden_eval/hidden_eval_p05_supporttriage.zip
   ```

4. เปิดเว็บโหมดจำลองและ Live Training Dashboard ให้พร้อม (ทีมเว็บ) · เตรียมคำสั่งจับภาพทุก 20 วินาที

## ขั้นที่ 2 · เช่าเครื่องและเปิด recorder (`setup` · 15–25 นาที)

1. เช่าด้วยสกิล `vastai` (หรือ CLI) · 2 GPU รุ่นเดียวกัน VRAM ≥ 24 GB (แนะนำ 2× RTX 4090) · disk 120 GB · เปิดพอร์ต 8080 · label = ป้ายเครื่อง

   ```bash
   vastai search offers 'num_gpus=2 gpu_name=RTX_4090 gpu_ram>=24 cuda_vers>=12.8 disk_space>=120 reliability>0.98 inet_down>=500' -o 'dph_total'
   vastai create instance <OFFER_ID> --image pytorch/pytorch:2.7.1-cuda12.8-cudnn9-runtime \
     --disk 120 --label hw-7b-rt7t0a --ssh --direct --env '-p 8080:8080'
   vastai show instance <ID> --raw > vast_instance_start.json
   python -c "import json,sys;p=sys.argv[1];d=json.load(open(p));[d.pop(k,None) for k in ('extra_env','jupyter_token','onstart','ssh_key')];json.dump(d,open(p,'w'),indent=1)" vast_instance_start.json
   vastai show instance <ID> --raw | python -c "import json,sys;d=json.load(sys.stdin);print(d['public_ipaddr'], d['ports']['8080/tcp'][0]['HostPort'])"   # = AI_BASE_URL
   ```

   ห้ามใช้ image ตระกูล `vastai/pytorch` (GeForce ได้ `CUDA Error 804`)

2. SSH เข้าเครื่อง แล้วเปิด recorder เป็นงานแรก (ใช้ `python3` ของ image)

   ```bash
   apt-get update -qq && DEBIAN_FRONTEND=noninteractive apt-get install -y -qq git nginx curl openssl procps unzip ffmpeg build-essential   # gcc: Triton ต้อง compile ตอนเทรน (image runtime ไม่มี)
   export GH_EVIDENCE_TOKEN=github_pat_...                          # พิมพ์ใน shell เท่านั้น
   git clone --branch evidence-live --single-branch \
     https://x-access-token:${GH_EVIDENCE_TOKEN}@github.com/TopThammanun/cwn-id7-track-b.git ~/evidence
   mkdir -p ~/hw/results/{train,quality,serving} && echo setup > ~/hw/PHASE
   # วาง recorder.py ไว้ที่ ~/recorder.py (scp จากเครื่องเรา) แล้วตรวจ sha256 อีกครั้ง
   nohup python3 ~/recorder.py --nonce rt7t0axiapsj --examinee 7b \
     --repo ~/evidence --watch ~/hw/results --phase-file ~/hw/PHASE > ~/recorder.log 2>&1 &
   echo $! > ~/recorder.pid; head -3 ~/recorder.log                # instance_id=None -> เปิดใหม่พร้อม --instance-id <ID>
   ```

   วาง `vast_instance_start.json` ที่ `~/evidence/evidence/live/` (recorder push ให้เอง)

3. คัดลอกโค้ดและชุดวัดผลลับจากเครื่องเรา (รันที่เครื่องเรา)

   ```bash
   scp -P <SSH_PORT> -r hw/app/ai root@<SSH_HOST>:/root/hw/app/
   scp -P <SSH_PORT> <t0_kit>/recorder.py <t0_kit>/hidden_eval/hidden_eval_p05_supporttriage.zip root@<SSH_HOST>:/root/
   ```

   บนเครื่องที่เช่า:

   ```bash
   cd ~/hw && unzip -q ~/hidden_eval_p05_supporttriage.zip && ls hidden_eval | wc -l      # 201 (200 + manifest.csv)
   cp ~/hw/hidden_eval/manifest.csv ~/hw/results/quality/manifest.csv
   ```

4. ติดตั้ง (~5–8 นาที) และดาวน์โหลดโมเดล (~1–3 นาที) · ห้ามตั้ง `HF_HUB_OFFLINE=1`

   ```bash
   pip install -q uv && uv venv /root/venv --python 3.12 && . /root/venv/bin/activate
   uv pip install -r /root/hw/app/ai/requirements.txt
   python -c "import torch;print(torch.cuda.is_available(), torch.cuda.device_count())"   # ต้องได้ True 2
   export HF_TOKEN=hf_...                                            # ถ้ามี (โมเดลและ dataset เป็นสาธารณะ)
   hf download Qwen/Qwen3-4B-Instruct-2507 || huggingface-cli download Qwen/Qwen3-4B-Instruct-2507
   ```

   ทุก shell ใหม่: `. /root/venv/bin/activate && cd /root/hw/app/ai`

5. สร้าง split และไฟล์ของ M1 (~1 นาที) · ต้องเห็น `K6 guard PASS`

   ```bash
   python train/prepare_data.py
   # -> ~/hw/results/train/split.json DATA-CARD.md prompt.md · ~/hw/work/data/train.jsonl val.jsonl
   ```

   ถ้าขึ้น `REFUSING ... K6` (มีข้อความเทรน/validation ตรงกับชุดลับ) **หยุด** แจ้งผู้สอน ห้ามเทรน

6. สร้าง API key และเก็บไฟล์ NGINX ที่ใช้จริงลง results

   ```bash
   bash serve/cluster.sh key                                     # ~/.hw_api_key + /etc/nginx/hw_api_key.conf (600)
   cp serve/nginx.conf serve/nginx_c1.conf serve/nginx_c2.conf ~/hw/results/serving/
   ```

7. ซ้อมบน GPU จริงก่อนเริ่มนับเวลา (แนะนำ ~6 นาที): เทรน 3 step → เปิด vLLM ด้วย adapter ซ้อม → ส่งตัวอย่างสาธารณะตรงเข้า replica (ไม่ผ่าน NGINX ล็อกจึงไม่ปน)

   ```bash
   python train/train_qlora.py --max-steps 3 --val-loss-rows 32 --gen-subset 20 \
     --results-dir ~/hw/work/smoke --work-dir ~/hw/work/smoke_ckpt
   ADAPTER_DIR=/root/hw/work/smoke/weights/adapter bash serve/cluster.sh replica 0 256
   bash serve/cluster.sh wait-ready 8001
   python eval/smoke.py --url http://127.0.0.1:8001                # ต้องจบด้วย SMOKE OK
   bash serve/cluster.sh stop && bash serve/cluster.sh gpu-free    # GPU ต้องว่างทั้ง 2 ใบ
   ```

## ขั้น M2 · เทรน (`train` · ≤ 55 นาที โดยตัวกันเวลา)

1. เปิด SSH tunnel + dashboard และเริ่มจับภาพ `train_0001.jpg` … ทุก 20 วินาที (ทีม dashboard)
2. คำสั่งเดียว: ตรวจ GPU ว่าง → `PHASE=train` → DDP บน 2 GPU → `PHASE=eval` เมื่อสำเร็จ

   ```bash
   bash train/run_train.sh            # NPROC=1 ถ้า DDP มีปัญหา (ตัวกันเวลายังนับจากเวลาเริ่ม train เดิม)
   ```

   ดูความคืบหน้า: `tail -f ~/hw/logs/train.log` · `tail -3 ~/hw/results/train/train-log.csv`
3. ผลที่ต้องมีเมื่อจบ: `train-log.csv` (ทุก step) · `val-log.csv` (ทุก epoch) · `train-config.json` · `model-card.json` · `curves.png` · `weights/adapter/` · `weights/adapter.tar.gz` (sha256 อยู่ใน `model-card.json`)
4. หยุดจับภาพ train · ถ้าสคริปต์ล้ม phase ยังเป็น `train` แก้แล้วรัน `bash train/run_train.sh` ซ้ำได้ แต่เวลารวมของช่วง `train` ต้องไม่เกิน 60 นาที

## ขั้น M3 + C2 · วัดคุณภาพ (`eval` · 15–20 นาที)

phase เป็น `eval` แล้ว (run_train.sh เขียนให้) · เริ่มจับภาพ `eval_0001.jpg` …

```bash
bash serve/cluster.sh c3                 # 2 replica (256 seqs) + NGINX c3 · ~2–4 นาที รอจน LB with_key=200 no_key=401
python eval/eval_val.py                  # 800 แถว × baseline + trained -> ~/hw/results/train/val_predictions.jsonl (~4 นาที)
python eval/eval_hidden.py --model baseline   # 200 ข้อความ ตาม ORDER ทีละ 4 -> quality/baseline_predictions.jsonl (~2 นาที)
python eval/eval_hidden.py --model trained    # -> quality/predictions.jsonl (~2 นาที)
python eval/score_val.py --hidden        # ตัวเลขของ COMPARE.md + ตรวจว่า answer คำนวณซ้ำจาก raw ได้ -> train/val-summary.json
```

- ห้ามส่งซ้ำ ห้ามตัดบรรทัดที่ error · สคริปต์ไม่ยอมเขียนทับไฟล์เดิม (ต้องใส่ `--overwrite` ซึ่งย้ายไฟล์เก่าไป `~/hw/work/old/`)
- ถ้ารายการใด `error` ไม่ใช่ `null` ให้บันทึกไว้ใน `COMPARE.md` ตามจริง

หยุดจับภาพ eval แล้วรวมวิดีโอ (ทำก่อนเข้า `teardown`)

```bash
cd ~/evidence/evidence/live/timelapse
ffmpeg -framerate 1 -i frames/train_%04d.jpg -vf scale=1280:-2 -c:v libx264 -crf 28 -preset slow -pix_fmt yuv420p train.mp4
ffmpeg -framerate 1 -i frames/eval_%04d.jpg  -vf scale=1280:-2 -c:v libx264 -crf 28 -preset slow -pix_fmt yuv420p eval.mp4
```

## ขั้น C1 · ต่อเว็บ (`serve` · 15–25 นาที)

```bash
echo serve > ~/hw/PHASE
python eval/first_items.py --n 10 --with-ids      # 10 รายการแรกของ ORDER (id และข้อความ)
cat ~/.hw_api_key                                  # คัดลอกไปใส่ hw/app/.env ของเครื่องเราเท่านั้น
```

เครื่องเรา: `hw/app/.env` → `AI_MODE=gpu` · `AI_BASE_URL=http://<public_ip>:<พอร์ตที่ map กับ 8080>` · `AI_API_KEY=<key>` → `docker compose up -d` → ส่ง 10 ข้อความผ่าน `/submit` → อัด `gpu-e2e.gif` (เห็น `/telemetry` ทั้ง 2 กลุ่ม GPU `up`) → เขียน `results/deploy/E2E.md` จาก `request_id` · `x_upstream` · สถานะของ 10 รายการ

## ขั้น C3 · วัดความจุ 3 แบบ (`load` · 30–40 นาที)

```bash
echo load > ~/hw/PHASE
bash serve/cluster.sh c1 && python loadgen/loadgen.py --config c1     # ~3 นาทีเปิด + ~5 นาทียิง
bash serve/cluster.sh c2 && python loadgen/loadgen.py --config c2     # ~3 นาทีเปิด + ~10–13 นาทียิง
bash serve/cluster.sh c3 && python loadgen/loadgen.py --config c3     # สลับ NGINX อย่างเดียว + ~10–13 นาทียิง (อัด gpu-load.gif ระหว่างนี้)
python loadgen/summary.py                                              # -> ~/hw/results/serving/summary.json
```

- ขั้น N = 1, 2, 4, …, 512 · warm-up 10 วินาที + วัด 60 วินาที · หยุดเมื่อไม่ผ่าน SLO 2 ขั้นติดกัน (สคริปต์ตัดสินด้วยนิยามเดียวกับ `summary.py`)
- `c1`/`c2` ใช้ replica บน GPU 0 ตัวเดียวหลัง NGINX ส่วน replica ของ GPU 1 ที่เปิดไว้ตั้งแต่ `eval` ถูกปล่อยไว้นอก upstream ของ NGINX (ไม่รับงาน) เพื่อไม่ต้องรอเปิดใหม่ตอน `c3` · ถ้าต้องการปิดจริงใช้ `KEEP_GPU1=0 bash serve/cluster.sh c1` · บันทึกเรื่องนี้ใน `SERVING.md`
- รันขั้นเดิมซ้ำได้ (`run` = 2, 3, …) แต่ `hw_checker` และ `summary.py` ใช้รอบแรกเสมอ

## ขั้น C4 · Failover (`failover` · ~3 นาที)

```bash
echo failover > ~/hw/PHASE
python loadgen/failover.py        # N_f = max(1, ⌊ความจุ c3 × 0.5⌋) · 90 วินาที · วินาทีที่ 30 สั่ง cluster.sh stop-gpu1 · วินาทีที่ 90 สั่งเปิด GPU 1 กลับ
python loadgen/summary.py         # เพิ่มบล็อก failover ใน summary.json
grep -n "8002" ~/hw/results/serving/nginx_error.log | tail -3        # ต้องมีบรรทัด connect() failed ภายใน 10 วินาทีหลัง stop_utc
```

อัด `gpu-failover.gif` ช่วงวินาทีที่ 25–45 (หน้า `/telemetry` กลุ่ม GPU 1 เป็น `down`) · `stop-gpu1` ฆ่าทุก process ของ replica GPU 1 ด้วย SIGKILL รวม `VLLM::EngineCore` (หาจาก process group และตัวแปร `HW_REPLICA=8002`) หน่วยความจำ GPU 1 จึงลดลงทันที

## ขั้นที่ 7 · ปิดงาน (`teardown` · ~10 นาที + งานหลังลบเครื่อง)

```bash
echo teardown > ~/hw/PHASE
bash serve/cluster.sh down                                   # ปิด NGINX และ replica
```

เครื่องเรา:

```bash
vastai show instance <ID> --raw > vast_instance_end.json   # ลบ extra_env jupyter_token onstart ssh_key แล้ว scp ไป ~/evidence/evidence/live/
scp -P <SSH_PORT> -r root@<SSH_HOST>:/root/hw/results ./results_from_box    # ห้ามแก้ไฟล์ใด ๆ
```

- คัดลอก `results_from_box/{train,quality,serving}` เข้า `hw/results/` ทั้งไฟล์ (ไม่แก้ 1 ไบต์) · `weights/` ไม่ commit แต่เก็บ `adapter.tar.gz` ไว้แนบ Release · ไฟล์ที่ใหญ่เกิน 50 MB ให้ `gzip -k` แล้ว commit ไฟล์ `.gz`
- บนเครื่องที่เช่า: `kill $(cat ~/recorder.pid)` (ไม่ใช้ `-9`) แล้วรอจน `~/recorder.log` ขึ้น `exit on signal ... final_push=ok` · ตรวจบน GitHub ว่า `evidence-live` มี heartbeat ช่วง `teardown`
- ลบเครื่อง → `vastai show instances` พร้อมเวลา UTC → `instances_empty.txt` · ภายใน 60 นาทีอัด `vast_backcheck.mp4` · หลัง 1–24 ชั่วโมง export `vast_billing.csv` · push 3 ไฟล์นี้ขึ้น `evidence-live` · ลบ fine-grained token · เขียน `results/cost.md`
- Release: `git tag hw-final && git push origin main hw-final` → `gh release create hw-final results_from_box/train/weights/adapter.tar.gz --title hw-final --notes "LoRA adapter (triage)"` · sha256 ต้องตรงกับ `model-card.json`

## เวลาโดยประมาณ (2× RTX 4090 ราว $0.9/ชั่วโมง)

| ช่วง | เวลา |
|---|---|
| `setup` (apt · recorder · uv · โมเดล · split · ซ้อม) | 20–30 นาที |
| `train` | 30–55 นาที |
| `eval` | 15–20 นาที |
| `serve` | 15–25 นาที |
| `load` + `failover` | 35–45 นาที |
| `teardown` | ~10 นาที |
| รวมเวลาเช่า | ~2.5–3 ชั่วโมง (≈ $2.5–3) |

## ข้อตกลงที่โค้ดตีความ (ให้ทีมเว็บและเอกสารใช้ตรงกัน)

- **`answer`**: ข้อความต้อง `json.loads` ได้เป็น object ที่ `category` `intent` `reply` เป็น string ทั้ง 3 ช่อง (ไม่ตัด code fence ให้) มิฉะนั้น `answer = null` · `conf_pct = floor(exp(ผลรวม logprob ของ token ที่ทับช่วงตัวอักษรของค่า category) × 100)` จำกัด 0–100 · ช่วงหาในข้อความที่ต่อจาก token ทั้งหมด · `raw.logprobs` เก็บเฉพาะ token เหล่านั้นตามลำดับ (`{"token","logprob"}`)
- คำตอบ 200 ที่ไม่มี logprobs หรือหาช่วง category ไม่เจอ = `answer = null` พร้อม `error`
- `truth` ใน `val_predictions.jsonl` = `{"category","intent","conf_pct":100,"reply_len"}` (รูปแบบเดียวกับ `answer`, reply ของเป้าหมาย 300 ตัวอักษร)
- ตัวชี้วัดคิดด้วยเศษส่วนแม่นยำ แล้วปัดครั้งเดียวแบบครึ่งขึ้น (0.656 · 50.0 ในตัวอย่างข้อ 6)
- `status` = 0 เมื่อเชื่อมต่อไม่ได้หรือ timeout แม้ได้ header แล้ว · `stream_broken = true` เฉพาะสตรีมที่ได้ 200 แล้วจบก่อน `[DONE]` (timeout ฝั่งเราไม่นับเป็น broken) · `t_end` บันทึกเวลาที่ฝั่งเราจบคำขอเสมอ
- loadgen หยุดส่งคำขอใหม่ที่ `level_start + 70 s` และอ่านคำขอที่ค้างจนจบ (นับตาม `t_start`) · ผู้ใช้เริ่มกระจายใน 1 วินาทีแรก (อยู่ใน warm-up)
- Failover: คำขอที่เริ่มก่อนวินาทีที่ 30 และจบหลัง `stop_utc` นับในช่วง [30, 40) · `errors_*` รวม `stream_broken_*` อยู่แล้ว
