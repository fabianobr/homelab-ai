#!/usr/bin/env bash
# Roda a bateria completa: troca de modelos, voz do HA, chat do WhatsApp e Hermes.
# Uso: HERMES_HOME=/caminho/isolado GOOD_LIFE_DIR=~/code/good-life-wa bash run_all.sh [fases...]
set -u
cd "$(dirname "$0")"
R=results
mkdir -p "$R"
PHASES=${*:-"swap ha wa hermes"}
GL=${GOOD_LIFE_DIR:-$HOME/code/good-life-wa}
GLPY=${GOOD_LIFE_PY:-$HOME/code/good-life/.venv/bin/python}
HPY=$HOME/.hermes/hermes-agent/venv/bin/python

log() { echo "[$(date +%H:%M:%S)] $*" >&2; }
loadm() { python3 -c "import oll,json;print(json.dumps({'model':'$1','ctx':$2,'load_s':round(oll.load('$1',$2),1),'ps':oll.ps()}))"; }

for ph in $PHASES; do
  case $ph in
  swap)
    log "fase swap"
    python3 -c "import oll;oll.unload_all()"
    {
      echo '{"step":"frio coder@65k"}';            loadm qwen3-coder:30b 65536
      echo '{"step":"coder -> 3.5@65k"}';          loadm qwen3.5:latest 65536
      echo '{"step":"3.5 -> coder@65k"}';          loadm qwen3-coder:30b 65536
      echo '{"step":"coder -> 14b@8192"}';         loadm qwen3:14b 8192
      echo '{"step":"14b -> coder@65k"}';          loadm qwen3-coder:30b 65536
      echo '{"step":"coder@65k -> coder@8192"}';   loadm qwen3-coder:30b 8192
      echo '{"step":"coder@8192 -> coder@65k"}';   loadm qwen3-coder:30b 65536
      echo '{"step":"coder quente (mesmo ctx)"}';  loadm qwen3-coder:30b 65536
      python3 -c "import oll;oll.unload_all()"
      echo '{"step":"frio 3.5@65k"}';              loadm qwen3.5:latest 65536
      python3 -c "import oll;oll.unload_all()"
      echo '{"step":"frio 14b@8192"}';             loadm qwen3:14b 8192
    } > "$R/swap.jsonl"
    ;;
  ha)
    for spec in "qwen3:14b 8192" "qwen3-coder:30b 65536" "qwen3.5:latest 65536" "qwen3-coder:30b 8192"; do
      set -- $spec
      log "fase ha $1@$2"
      python3 -c "import oll;oll.unload_all()"; loadm "$1" "$2" >> "$R/ha_loads.jsonl"
      python3 ha_voice.py "$1" "$2" 3 > "$R/ha_${1//[:\/]/_}_$2.jsonl"
    done
    ;;
  wa)
    for m in qwen3.5:latest qwen3-coder:30b qwen3:14b; do
      log "fase wa $m"
      python3 -c "import oll;oll.unload_all()"; loadm "$m" 65536 >> "$R/wa_loads.jsonl"
      GOOD_LIFE_DIR=$GL PYTHONPATH=$GL "$GLPY" wa_chat.py "$m" 3 > "$R/wa_${m//[:\/]/_}.jsonl"
    done
    ;;
  hermes)
    for m in qwen3.5:latest qwen3-coder:30b; do
      log "fase hermes $m"
      python3 -c "import oll;oll.unload_all()"; loadm "$m" 65536 >> "$R/hermes_loads.jsonl"
      "$HPY" hermes_tasks.py "$m" > "$R/hermes_${m//[:\/]/_}.jsonl"
    done
    ;;
  esac
done
python3 -c "import oll;oll.unload_all()"
log "fim"
