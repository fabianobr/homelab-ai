#!/bin/bash
# uso: run_model.sh <label> <gguf> <ncmoe> <kv:q8|f16> [suites...]
set -u
label=$1; gguf=$2; ncmoe=$3; kv=$4; shift 4
suites=${*:-"classify extract etl rag tools speed code"}
here=$(cd "$(dirname "$0")" && pwd)
KVARGS=""; [ "$kv" = q8 ] && KVARGS="-ctk q8_0 -ctv q8_0"
"$here/wait_gpu.sh" || exit 1
~/AI/llama.cpp/b12633-cuda/llama-b12633/llama-server -m "$gguf" --host 127.0.0.1 --port 8091 \
  -ngl 99 --n-cpu-moe $ncmoe -fa on -c 16384 $KVARGS -t 6 --jinja -np 1 > "$here/server-$label.log" 2>&1 &
SP=$!
python3 -I "$here/shim.py" 11500 http://127.0.0.1:8091 & SH=$!
trap 'kill $SP $SH 2>/dev/null; wait 2>/dev/null' EXIT
for i in $(seq 120); do curl -sf localhost:8091/health >/dev/null && break; kill -0 $SP 2>/dev/null || { echo "server morreu"; tail -5 "$here/server-$label.log"; exit 1; }; sleep 2; done
nvidia-smi --query-gpu=memory.used --format=csv,noheader
cd "$here"
for s in $suites; do
  case $s in
    classify|extract|etl) LFM_REP=1.0 LFM_SCHEMA=1 python3 -I lfmbench.py $s "${label}_s1" http://127.0.0.1:11500 x false 2>&1 | tail -1 ;;
    rag|tools|speed) LFM_REP=1.0 python3 -I lfmbench.py $s "$label" http://127.0.0.1:11500 x false 2>&1 | tail -1 ;;
    code) python3 -I codebench.py "$label" http://127.0.0.1:11500 x false 4096 2>&1 | tail -1 ;;
    code-think) python3 -I codebench.py "${label}-think" http://127.0.0.1:11500 x true 12000 2>&1 | tail -1 ;;
  esac
done
