# Ollama — modelos instalados e histórico

Fonte de verdade de **quais modelos ficam no Ollama do host e por quê**. Antes de puxar ou
remover um modelo, confira quem o usa de verdade (config + serviço/timer no ar), não só as
menções em docs: em 2026-11-23 metade dos modelos instalados não tinha mais nenhum consumidor
vivo.

Conferir o estado atual:

```bash
curl -s http://localhost:11434/api/tags | python3 -c \
  "import json,sys;[print(m['name'],round(m['size']/1e9,1),'GB') for m in json.load(sys.stdin)['models']]"
```

## Modelos mantidos (2026-11-23)

| Modelo | Tamanho | Consumidores vivos |
|---|---|---|
| `qwen3-coder:30b` | 18,6 GB | delegação de código das sessões Claude (`qwen-delegate`), OpenCode, Claude Code via Ollama; LiteLLM `sdlc-codegen`/`sdlc-test` (pipeline SDLC inativo) |
| `qwen3:14b` | 9,3 GB | assistente de voz do Home Assistant (túnel USB para o celular); LiteLLM `sdlc-fix`; `weekly-*` (timers parados) |
| `qwen3.5:latest` | 6,6 GB | Hermes (Telegram); chat do WhatsApp do projeto good-life; fallback dos `weekly-*` |

Os três usam `num_ctx` 65536 (padrão do servidor, `OLLAMA_CONTEXT_LENGTH`). Ver
`research/sdlc-agentico/glm-kimi-local-avaliacao.md` para a medição de desempenho.

## Removidos em 2026-11-23

O `media-pipeline` (repo `media-meme-pipeline`) está **desligado**: último commit em
2026-08-29, sem timer, e o próprio modelo de escrita dele (`qwen3:8b`) já não estava
instalado. Os timers de `youtube-etl`, `weekly-sdlc-research` e `weekly-cost-benefit`
foram removidos em 2026-11-22 (~20h09). Com isso, cinco modelos ficaram sem consumidor:

| Modelo | Tamanho | Digest | Último consumidor | Para voltar |
|---|---|---|---|---|
| `gemma3:12b` | 8,2 GB | `b92b218582c5` | media-meme-pipeline (crítico de fonte e humor); fallback local do CarWatch só existia como plano | `ollama pull gemma3:12b` |
| `qwen2.5vl:7b` | 6,0 GB | `5ced39dfa4ba` | media-meme-pipeline (visão); último chat no Open WebUI em 2026-10-04 | `ollama pull qwen2.5vl:7b` |
| `llama3.2:latest` | 2,0 GB | `a80c4f17acd5` | `youtube-etl` (timer parado) | `ollama pull llama3.2` |
| `llama3:latest` | 4,7 GB | `365c0bd3c000` | OpenClaw, sem uso desde 2026-05 (o modelo principal dele, `qwen2.5-coder`, nem existe aqui) | `ollama pull llama3` |
| `deepseek-r1:8b` | 5,2 GB | `6995872bfe4c` | nenhum encontrado | `ollama pull deepseek-r1:8b` |

Total liberado: ~26 GB. Também saíram os manifests órfãos (sem blobs) de
`glm-5.2:cloud`, `deepseek-v4-flash:cloud` (Ollama Cloud: pede créditos / aposentado em
2026-09-25) e `qwen3.8:27b-mtp-q4_K_M` (não reinstalado após 2026-11-22), que só geravam
`failed to describe model` no log.

Os digests acima são os da versão restaurada em 2026-11-22 (depois que o store foi apagado
por engano). Um `pull` novo pode trazer build mais recente do mesmo tag.

**Para religar o media-pipeline:** puxar `qwen3:8b`, `qwen2.5vl:7b` e `gemma3:12b`
(`infra/models.lock.yaml` do repo do pipeline) e conferir com
`infra/scripts/check-media-pipeline-contract.sh`. Os workflows `media-pipeline-comfyui-01`
e `-02` foram despublicados no n8n em 2026-11-23; para religar:
`docker exec n8n n8n publish:workflow --id=media-pipeline-comfyui-01` (idem `-02`).

**OpenClaw:** o serviço de usuário `openclaw-gateway` (porta 18789) foi parado e
desabilitado em 2026-11-23 — sem uso desde 2026-05. Config intacta; para religar:
`systemctl --user enable --now openclaw-gateway`.
