#!/usr/bin/env bash
# Phase `train` in one command: GPUs free -> PHASE=train -> train_qlora.py (DDP on all GPUs) -> PHASE=eval.
#   bash train/run_train.sh                 # 2 GPUs if present, else 1
#   NPROC=1 bash train/run_train.sh         # force 1 GPU
#   NEXT_PHASE= bash train/run_train.sh     # do not switch the phase afterwards
# Extra arguments go to train_qlora.py. A re-run inside the same train phase keeps the first start time,
# so the 55-minute guard always counts from the moment PHASE became `train`.
set -uo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
AI=$(dirname "$HERE")
HWDIR=${HW_HOME:-$HOME/hw}
PHASE_FILE=$HWDIR/PHASE
START_FILE=$HWDIR/work/train_phase_start
NEXT_PHASE=${NEXT_PHASE-eval}
PY=${PYTHON:-python}
mkdir -p "$HWDIR/work" "$HWDIR/logs"

bash "$AI/serve/cluster.sh" gpu-free || { echo "GPUs are not free (lingering vLLM?): bash serve/cluster.sh stop"; exit 1; }

NGPU=$(nvidia-smi -L | wc -l)
NPROC=${NPROC:-$(( NGPU >= 2 ? 2 : 1 ))}

if [ "$(cat "$PHASE_FILE" 2>/dev/null)" = train ] && [ -s "$START_FILE" ]; then
  T0=$(cat "$START_FILE"); echo "re-run inside the train phase that started at $(date -u -d @"${T0%.*}" +%FT%TZ)"
else
  T0=$(date +%s.%N); echo "$T0" > "$START_FILE"; echo train > "$PHASE_FILE"
  echo "PHASE=train at $(date -u +%FT%T.%3NZ)"
fi

# small /dev/shm (docker default 64 MB) breaks NCCL's shared-memory transport
SHM_MB=$(df -Pm /dev/shm 2>/dev/null | awk 'NR==2{print $2}')
if [ "$NPROC" -gt 1 ] && [ "${SHM_MB:-0}" -lt 1024 ]; then export NCCL_SHM_DISABLE=1; echo "NCCL_SHM_DISABLE=1 (/dev/shm ${SHM_MB} MB)"; fi
export TOKENIZERS_PARALLELISM=false PYTHONUNBUFFERED=1

cd "$AI"
if [ "$NPROC" -gt 1 ]; then
  $PY -m torch.distributed.run --standalone --nproc_per_node "$NPROC" train/train_qlora.py --phase-start "$T0" "$@" \
    2>&1 | tee -a "$HWDIR/logs/train.log"
else
  $PY train/train_qlora.py --phase-start "$T0" "$@" 2>&1 | tee -a "$HWDIR/logs/train.log"
fi
rc=${PIPESTATUS[0]}
if [ "$rc" -ne 0 ]; then
  echo "TRAIN FAILED rc=$rc (phase stays train; elapsed $(( $(date +%s) - ${T0%.*} ))s of 3600s)"; exit "$rc"
fi
if [ -n "$NEXT_PHASE" ]; then echo "$NEXT_PHASE" > "$PHASE_FILE"; echo "PHASE=$NEXT_PHASE at $(date -u +%FT%T.%3NZ)"; fi
echo "train phase lasted $(( $(date +%s) - ${T0%.*} ))s"
