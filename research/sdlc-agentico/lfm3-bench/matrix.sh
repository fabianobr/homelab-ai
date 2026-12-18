#!/bin/bash
# label|url|model|think
MODELS=(
 "lfm3-q4|http://localhost:11435|lfm3:1.7b-q4_K_M|false"
 "lfm3-q8|http://localhost:11435|lfm3:1.7b-q8_0|false"
 "lfm3-bf16|http://localhost:11435|lfm3:1.7b-bf16|false"
 "llama3.2|http://localhost:11434|llama3.2:latest|default"
 "qwen3-14b|http://localhost:11434|qwen3:14b|false"
 "gemma3-12b|http://localhost:11434|gemma3:12b|default"
)
export LFM_REP=1.0
for spec in "${MODELS[@]}"; do
  IFS='|' read -r label url model think <<< "$spec"
  for suite in classify extract etl; do
    for sch in 0 1; do
      LFM_SCHEMA=$sch python3 -I lfmbench.py $suite "${label}_s${sch}" $url $model $think 2>&1 | tail -1
    done
  done
  for suite in rag tools speed; do
    python3 -I lfmbench.py $suite "${label}" $url $model $think 2>&1 | tail -1
  done
done
echo MATRIX_DONE
