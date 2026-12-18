#!/bin/bash
# uso: lb.sh <backend cuda|vulkan> <label> <model.gguf> [extra llama-bench args...]
be=$1; label=$2; m=$3; shift 3
D=""; [ "$be" = vulkan ] && D="-dev Vulkan1"
out=$(~/AI/llama.cpp/b12633-$be/llama-b12633/llama-bench -m "$m" $D -fa 1 -t 6 -r 3 -o jsonl "$@" 2>${SCRATCH:-.}/lb.err)
[ -z "$out" ] && { echo "$be $label $* -> FALHOU: $(grep -iE 'error|alloc|memory' ${SCRATCH:-.}/lb.err | tail -1)"; exit; }
echo "$out" | sed "s/^{/{\"label\":\"$label\",\"be\":\"$be\",/" >> results.jsonl
echo "$out" | python3 -c "
import json,sys
r=[json.loads(l) for l in sys.stdin]
s=' | '.join(f\"{'pp'+str(x['n_prompt']) if x['n_prompt'] else 'tg'+str(x['n_gen'])}{'@d'+str(x['n_depth']) if x.get('n_depth') else ''} {x['avg_ts']:.1f}±{x['stddev_ts']:.1f}\" for x in r)
print('$be','$label','$*','->',s)"
