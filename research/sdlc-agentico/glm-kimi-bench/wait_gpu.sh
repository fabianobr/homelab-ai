#!/bin/bash
# Espera a GPU ficar livre E a outra sessão (qwen.py via Ollama) ficar quieta por 5 min seguidos.
quiet=0
for i in $(seq 1440); do
  loaded=$(docker exec ollama ollama ps 2>/dev/null | tail -n +2 | wc -l)
  used=$(nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits)
  busy=$(pgrep -fc "sdd/.*/qwen.py")
  if [ "$loaded" = 0 ] && [ "$used" -lt 1000 ] && [ "$busy" = 0 ]; then quiet=$((quiet+1)); else quiet=0; fi
  [ $quiet -ge ${GPU_QUIET_TICKS:-30} ] && { echo "GPU livre e Ollama quieto (ticks=${GPU_QUIET_TICKS:-30}) ($used MiB) $(date +%T)"; exit 0; }
  sleep 10
done
echo "timeout esperando GPU"; exit 1
