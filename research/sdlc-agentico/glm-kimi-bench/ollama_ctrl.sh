#!/bin/bash
# Controle: mesmo GGUF (qwen3-coder:30b) a ctx 16k em Ollama descartável, com e sem o truque do n-cpu-moe.
here=$(cd "$(dirname "$0")" && pwd); cd "$here"
run_ctr() { # $1=imagem $2=extra env
  docker rm -f ollama-moe-test >/dev/null 2>&1
  docker run -d --name ollama-moe-test --device nvidia.com/gpu=all -p 127.0.0.1:11435:11434 \
    -v ${OLLAMA40_DIR:?}/models:/root/.ollama/models -v ${OLLAMA_DIR:-$HOME/AI/ollama}/models/blobs:/root/.ollama/models/blobs:ro \
    -e OLLAMA_FLASH_ATTENTION=1 -e OLLAMA_KV_CACHE_TYPE=q8_0 -e OLLAMA_CONTEXT_LENGTH=16384 \
    -e OLLAMA_KEEP_ALIVE=60s -e OLLAMA_NUM_PARALLEL=1 $2 $1 >/dev/null
  for i in $(seq 30); do curl -sf localhost:11435/api/version >/dev/null && break; sleep 1; done
}
for img in ${IMAGES:-ollama/ollama:0.40.14}; do
  bench/wait_gpu.sh || exit 1
  run_ctr $img ""
  echo "## $img padrão"; python3 -I ollama_bench.py qwen3-coder:30b http://localhost:11435 16384 0
  docker exec ollama-moe-test ollama ps | tail -n +2
  docker exec ollama-moe-test sh -c 'ps -eo args | grep [l]lama-server | cut -c1-400'
  run_ctr $img "-e LLAMA_ARG_N_CPU_MOE=10"
  echo "## $img + LLAMA_ARG_N_CPU_MOE=10 + num_gpu=99"; python3 -I ollama_bench.py qwen3-coder:30b http://localhost:11435 16384 99
  docker exec ollama-moe-test ollama ps | tail -n +2
done
docker rm -f ollama-moe-test >/dev/null; echo CTRL_DONE
