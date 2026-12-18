#!/bin/bash
# uso: cachetest.sh <label> <gguf> <args do llama-server...>
label=$1; gguf=$2; shift 2
GPU_QUIET_TICKS=1 ./wait_gpu.sh >/dev/null || exit 1
~/AI/llama.cpp/b12633-cuda/llama-b12633/llama-server -m "$gguf" --host 127.0.0.1 --port 8091 -ngl 99 -fa on -c 16384 -ctk q8_0 -ctv q8_0 -t 6 --jinja -np 1 "$@" > server-$label.log 2>&1 & SP=$!
python3 -I shim.py 11500 http://127.0.0.1:8091 & SH=$!
trap 'kill $SP $SH 2>/dev/null; wait 2>/dev/null' EXIT
for i in $(seq 90); do curl -sf localhost:8091/health >/dev/null && break; kill -0 $SP 2>/dev/null || { echo "$label: server morreu: $(grep -E ' E ' server-$label.log | tail -1)"; exit 1; }; sleep 2; done
echo "$label $* vram=$(nvidia-smi --query-gpu=memory.used --format=csv,noheader)"
case "${SUITE:-speed}" in speed) LFM_REP=1.0 python3 -I lfmbench.py speed "$label" http://127.0.0.1:11500 x false 2>&1 | tail -1 ;; code) python3 -I codebench.py "$label" http://127.0.0.1:11500 x false 4096 2>&1 | tail -1; python3 -c "import json,statistics as s; d=json.load(open(\"results/code__$label.json\")); t=[c[\"tok_s\"] for c in d[\"cases\"]]; print(\"tok_s por tarefa:\", t, \"mediana\", s.median(t))" ;; esac
