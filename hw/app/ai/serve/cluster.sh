#!/usr/bin/env bash
# vLLM replicas + NGINX on the rented box (track B: GPU 0 -> 127.0.0.1:8001, GPU 1 -> 127.0.0.1:8002).
# Every replica serves the base model (Baseline, name Qwen/Qwen3-4B-Instruct-2507) AND the LoRA `triage`.
#
#   cluster.sh key                 create the API key once: ~/.hw_api_key + /etc/nginx/hw_api_key.conf (600)
#   cluster.sh c1 | c2 | c3        bring up one serving config and point NGINX at it (waits until ready)
#        c1 = GPU0 --max-num-seqs 1 · c2 = GPU0 --max-num-seqs 256 · c3 = GPU0 + GPU1, 256 each
#        (c1/c2 leave an already running GPU1 replica up but OUTSIDE the NGINX pool; KEEP_GPU1=0 stops it)
#   cluster.sh replica <gpu> <seqs>  start one replica (no-op if it already runs with that max-num-seqs)
#   cluster.sh wait-ready [port..] wait for /v1/models (with `triage`) on 8001/8002
#   cluster.sh nginx <c1|c2|c3>    copy nginx_<cfg>.conf (c3 = nginx.conf) to /etc/nginx/hw-active.conf, start/reload
#   cluster.sh stop-gpu1           failover: SIGKILL every process of the GPU 1 replica now (prints the UTC time)
#   cluster.sh start-gpu1          start the GPU 1 replica again (does not wait)
#   cluster.sh stop [gpu]          stop replicas (all, or one) and wait until the GPU memory is released
#   cluster.sh nginx-stop | down   stop NGINX | stop NGINX and every replica
#   cluster.sh gpu-free            exit 0 only when both GPUs use < 1500 MiB (nothing lingering)
#   cluster.sh status | lbcheck
set -uo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
HWDIR=${HW_HOME:-/root/hw}
MODEL=${MODEL:-Qwen/Qwen3-4B-Instruct-2507}
ADAPTER_DIR=${ADAPTER_DIR:-$HWDIR/results/train/weights/adapter}
LORA_NAME=triage
LORA_RANK=${LORA_RANK:-16}
MAX_MODEL_LEN=${MAX_MODEL_LEN:-2048}
GPU_UTIL=${GPU_UTIL:-0.90}
SEQS_BATCH=${SEQS_BATCH:-256}
VLLM=${VLLM:-vllm}
RUN=$HWDIR/run
LOGS=$HWDIR/logs
SERVING=$HWDIR/results/serving
NGINX_ACTIVE=/etc/nginx/hw-active.conf
KEY_CONF=/etc/nginx/hw_api_key.conf
KEY_FILE=${HW_KEY_FILE:-$HOME/.hw_api_key}
FREE_MIB=${FREE_MIB:-1500}
mkdir -p "$RUN" "$LOGS" "$SERVING"

now() { date -u +%FT%T.%3NZ; }
port_of() { echo $((8001 + $1)); }
gpu_mem() { nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits -i "$1" 2>/dev/null | tr -d ' '; }
alive() { [ -s "$RUN/vllm_$1.pid" ] && kill -0 "$(cat "$RUN/vllm_$1.pid")" 2>/dev/null; }

kill_gpu_procs() { # $1 gpu: SIGKILL every process started for that replica (API server, EngineCore,
  local g=$1 p pid tag # workers, compile helpers), found by the HW_REPLICA=<port> marker they all inherit
  tag="HW_REPLICA=$(port_of "$g")"
  for p in /proc/[0-9]*; do
    pid=${p#/proc/}
    [ "$pid" = "$$" ] && continue
    { tr '\0' '\n' < "$p/environ"; } 2>/dev/null | grep -qx "$tag" || continue
    kill -9 "$pid" 2>/dev/null
  done
}

wait_gpu_free() { # $1 gpu, $2 timeout s
  local g=$1 t=${2:-60} i m
  for i in $(seq 1 "$t"); do
    m=$(gpu_mem "$g"); [ -n "$m" ] && [ "$m" -lt "$FREE_MIB" ] && return 0
    [ "$i" = 15 ] && kill_gpu_procs "$g"
    sleep 1
  done
  echo "GPU $g still uses $(gpu_mem "$g") MiB after ${t}s"; nvidia-smi; return 1
}

stop_replica() { # $1 gpu, $2 = kill for SIGKILL right away
  local g=$1 port pgid; port=$(port_of "$g")
  if [ -s "$RUN/vllm_$port.pid" ]; then
    pgid=$(cat "$RUN/vllm_$port.pgid" 2>/dev/null); [ -n "$pgid" ] || pgid=$(cat "$RUN/vllm_$port.pid")
    if [ "${2:-}" = kill ]; then
      kill -KILL -- "-$pgid" 2>/dev/null
    else
      kill -TERM -- "-$pgid" 2>/dev/null
      for _ in $(seq 1 25); do kill -0 -- "-$pgid" 2>/dev/null || break; sleep 1; done
      kill -KILL -- "-$pgid" 2>/dev/null
    fi
  fi
  kill_gpu_procs "$g"
  rm -f "$RUN/vllm_$port.pid" "$RUN/vllm_$port.pgid" "$RUN/vllm_$port.seqs"
}

start_replica() { # $1 gpu, $2 max-num-seqs
  local g=$1 seqs=$2 port pid pgid; port=$(port_of "$g")
  if alive "$port" && [ "$(cat "$RUN/vllm_$port.seqs" 2>/dev/null)" = "$seqs" ]; then
    echo "replica gpu$g :$port already running with --max-num-seqs $seqs"; return 0
  fi
  [ -f "$ADAPTER_DIR/adapter_config.json" ] || { echo "no adapter at $ADAPTER_DIR"; return 1; }
  stop_replica "$g"
  wait_gpu_free "$g" 90 || return 1
  HW_REPLICA=$port CUDA_VISIBLE_DEVICES=$g setsid nohup "$VLLM" serve "$MODEL" \
      --host 127.0.0.1 --port "$port" \
      --max-num-seqs "$seqs" --gpu-memory-utilization "$GPU_UTIL" --max-model-len "$MAX_MODEL_LEN" \
      --enable-lora --max-lora-rank "$LORA_RANK" --max-loras 1 --lora-modules "$LORA_NAME=$ADAPTER_DIR" \
      --generation-config vllm \
      >> "$LOGS/vllm_$port.log" 2>&1 < /dev/null &
  pid=$!
  echo "$pid" > "$RUN/vllm_$port.pid"; echo "$seqs" > "$RUN/vllm_$port.seqs"
  sleep 1; pgid=$(awk '{print $5}' "/proc/$pid/stat" 2>/dev/null); echo "${pgid:-$pid}" > "$RUN/vllm_$port.pgid"
  echo "$(now) started replica gpu$g :$port --max-num-seqs $seqs pid $pid (log $LOGS/vllm_$port.log)"
}

wait_ready() { # ports...
  local t0 port code ok
  t0=$(date +%s)
  for port in "$@"; do
    while :; do
      if ! alive "$port"; then echo "replica :$port died"; tail -n 30 "$LOGS/vllm_$port.log"; return 1; fi
      ok=$(curl -s -m 3 "http://127.0.0.1:$port/v1/models" 2>/dev/null | grep -c "\"$LORA_NAME\"")
      [ "${ok:-0}" -gt 0 ] && { echo "$(now) :$port ready ($(( $(date +%s) - t0 ))s)"; break; }
      [ $(( $(date +%s) - t0 )) -gt 1200 ] && { echo "timeout waiting for :$port"; return 1; }
      sleep 3
    done
  done
}

nginx_running() { [ -s /run/nginx-hw.pid ] && kill -0 "$(cat /run/nginx-hw.pid)" 2>/dev/null; }

nginx_use() { # c1|c2|c3
  local src
  case "$1" in c1) src=$HERE/nginx_c1.conf;; c2) src=$HERE/nginx_c2.conf;; c3) src=$HERE/nginx.conf;;
    *) echo "nginx <c1|c2|c3>"; return 2;; esac
  [ -s "$KEY_CONF" ] || { echo "missing $KEY_CONF: run 'cluster.sh key' first"; return 1; }
  cp "$src" "$NGINX_ACTIVE"
  nginx -t -c "$NGINX_ACTIVE" 2>&1 | tail -n 2 || return 1
  if nginx_running; then nginx -c "$NGINX_ACTIVE" -s reload; sleep 2; else nginx -c "$NGINX_ACTIVE"; sleep 1; fi
  echo "$1" > "$RUN/nginx.cfg"
  echo "$(now) nginx -> $1 ($(basename "$src"))"; lbcheck
}

lbcheck() {
  local k with without
  k=$(cat "$KEY_FILE" 2>/dev/null)
  with=$(curl -s -o /dev/null -m 5 -w '%{http_code}' -H "Authorization: Bearer $k" http://127.0.0.1:8080/v1/models)
  without=$(curl -s -o /dev/null -m 5 -w '%{http_code}' http://127.0.0.1:8080/v1/models)
  echo "LB with_key=$with no_key=$without"
  [ "$with" = 200 ] && [ "$without" = 401 ]
}

cmd=${1:-}; shift || true
case "$cmd" in
  key)
    if [ -s "$KEY_FILE" ] && [ -s "$KEY_CONF" ]; then echo "API key: reusing $KEY_FILE"; exit 0; fi
    ( umask 077
      [ -s "$KEY_FILE" ] || echo "sk-hw-$(openssl rand -hex 24)" > "$KEY_FILE"
      mkdir -p /etc/nginx
      printf 'set $hw_api_key "%s";\n' "$(cat "$KEY_FILE")" > "$KEY_CONF" )
    chmod 600 "$KEY_FILE" "$KEY_CONF"; echo "API key: created $KEY_FILE and $KEY_CONF (not printed)";;
  replica) start_replica "$1" "$2";;
  wait-ready) [ $# -gt 0 ] || set -- 8001 8002; wait_ready "$@";;
  c1|c2)
    seqs=1; [ "$cmd" = c2 ] && seqs=$SEQS_BATCH
    start_replica 0 "$seqs" || exit 1
    [ "${KEEP_GPU1:-1}" = 0 ] && { stop_replica 1; wait_gpu_free 1 60; }
    wait_ready 8001 || exit 1
    nginx_use "$cmd";;
  c3)
    start_replica 0 "$SEQS_BATCH" || exit 1
    start_replica 1 "$SEQS_BATCH" || exit 1
    wait_ready 8001 8002 || exit 1
    nginx_use c3;;
  nginx) nginx_use "$1";;
  stop-gpu1)
    t=$(now); stop_replica 1 kill; echo "STOPPED gpu1 127.0.0.1:8002 at $t";;
  start-gpu1) start_replica 1 "$SEQS_BATCH";;
  stop)
    if [ $# -gt 0 ]; then stop_replica "$1"; wait_gpu_free "$1" 60
    else stop_replica 0; stop_replica 1; wait_gpu_free 0 60; wait_gpu_free 1 60; fi;;
  nginx-stop) nginx_running && nginx -c "$NGINX_ACTIVE" -s quit; rm -f "$RUN/nginx.cfg"; echo "nginx stopped";;
  down) bash "$0" nginx-stop; bash "$0" stop;;
  gpu-free)
    rc=0
    for g in $(nvidia-smi --query-gpu=index --format=csv,noheader); do
      m=$(gpu_mem "$g"); echo "gpu$g ${m} MiB used"; [ "${m:-99999}" -lt "$FREE_MIB" ] || rc=1
    done; exit $rc;;
  status)
    for g in 0 1; do p=$(port_of $g)
      if alive $p; then s="running (max-num-seqs $(cat $RUN/vllm_$p.seqs))"; else s="down"; fi
      echo "replica gpu$g :$p $s · /health $(curl -s -o /dev/null -m 3 -w '%{http_code}' http://127.0.0.1:$p/health)"
    done
    echo "nginx: $(nginx_running && echo "running ($(cat $RUN/nginx.cfg 2>/dev/null))" || echo stopped)"
    nvidia-smi --query-gpu=index,memory.used,utilization.gpu --format=csv,noheader;;
  lbcheck) lbcheck;;
  *) sed -n '2,19p' "$0"; exit 2;;
esac
