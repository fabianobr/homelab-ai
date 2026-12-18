# GLM e Kimi locais + llama.cpp (CUDA × Vulkan) + offload de MoE — avaliação no homelab

Data: 2026-11-22 · RTX 5060 Ti 16 GB (sm_120, driver CUDA 13.2) · 29 GiB RAM · Ryzen 5 7600X
llama.cpp `b12633` (binários oficiais Vulkan e CUDA 12.8, em `~/AI/llama.cpp/`, fora do repo) ·
GGUFs em `~/AI/models/gguf/` (39 GB) · Harness: [`glm-kimi-bench/`](glm-kimi-bench/) — reusa
`lfm3-bench/lfmbench.py` (mesmos prompts de produção e dados sintéticos do estudo LFM3) + suíte nova
de **codegen** (8 tarefas com testes executáveis, validados contra soluções de referência).

## Veredito

| Pergunta | Resposta |
|---|---|
| Algum GLM/Kimi roda aqui? | Sim, dois: **GLM-4.7-Flash** (31B-A3B, MIT) e **Kimi-Linear-48B-A3B** (MIT). Os carros-chefe não: GLM-5.3/5.3-Flash (320B), Kimi K2.6/K2.7-Code (1T), K3/K3.1 (2,8T). O limite é a **RAM (29 GiB)**, não a GPU. |
| Substituem o `qwen3-coder:30b` no codegen? | **Não.** Código 8 tarefas: qwen3-coder **8/8**, GLM 4/8 (5/8 com thinking, 6 min/23k tokens), Kimi-Linear 4/8. Falhas são bugs de lógica, não de formato. |
| Servem para algo? | ETL/extração: ambos 0 alucinação/0 omissão no youtube-etl (qwen3-coder: 2/2). Kimi-Linear: classify CarWatch 100%, e quase não perde velocidade com contexto (atenção linear). GLM: tools 6/6, mais rápido em ETL. Nenhum ganho que justifique trocar o que está no ar. |
| Compilar llama.cpp com Vulkan? | **Não compensa em NVIDIA:** ~25% mais lento que CUDA no mesmo GGUF (tg 56 × 72, pp 917 × 1217). |
| Então o que é disruptivo aqui? | **Configuração, não modelo.** Aplicado em produção (2026-11-22): Ollama 0.32.15 → **0.40.14** e cota de CPU 4 → 8, contexto de 65k mantido → `qwen3-coder:30b` **30 → 51 tok/s** a 65k, densos sem mudança. O cache de experts (~77 tok/s) **não** pode ser ligado no Ollama: derruba modelos densos. Ver "Aplicado em produção". |

## Aplicado em produção (2026-11-22)

Mudança em `infra/docker/docker-compose.yml`, serviço `ollama`: imagem `0.40.14` e `cpus: "8.0"`.
`OLLAMA_CONTEXT_LENGTH=65536` **mantido** — reduzir quebraria o Claude Code via Ollama
(`~/claude-ollama.sh` não manda `num_ctx`; system prompt + tools passam de 16k) e conversas longas no
Open WebUI. Os agentes (8k) e o `qwen.py` dos SDD (24k) definem o próprio `num_ctx` e não dependem do padrão.

| Verificação pós-mudança | Antes (0.32.15, 4 CPUs) | Depois (0.40.14, 8 CPUs) |
|---|---|---|
| qwen3-coder:30b a 65k, geração | 30–32 (bench) / 39,6 (código) | **51,4** (bench) |
| qwen3-coder posição | 33% CPU | 2% CPU |
| qwen3-coder código 8 tarefas | 7/8 | 7/8 (o `topo_sort` falha nos dois; via llama-server é 8/8 — template/amostrador do Ollama) |
| llama3.2 speed / ETL | 151 / 3/3, 0 aluc. | 151,4 / 3/3, 0 aluc. |
| qwen3:14b speed / classify | 41 / 94% | 41,0 / 94% |
| gemma3:12b speed / classify | 48 / 100% | 47,8 / 100% |
| demais modelos (qwen3.8, deepseek-r1, qwen2.5vl, llama3, qwen3.5) | — | carregam e respondem |
| API Anthropic `/v1/messages` (Claude Code via Ollama) | — | OK |
| open-webui → ollama, litellm → ollama | — | HTTP 200 |

Dois achados que só apareceram aplicando:
- **A cota `cpus: "4.0"` custava ~25%:** o 0.40 com a cota de 4 dava 40 tok/s; sem cota (container
  descartável) 51. O llama-server usa 6 threads; com MoE que transborda para a CPU, a cota estrangula.
- **`LLAMA_ARG_MOE_CACHE_MIB` global derruba todo modelo denso** (`MoE cache requires a MoE model`).
  Aplicado e revertido em minutos; os testes do container descartável só tinham usado o qwen3-coder.

Backup dos manifests pré-migração em `~/AI/ollama-manifests-backup-20261122`. Rollback: voltar a
tag para `0.32.15` (o `manifests/` v1 continua intacto; modelos baixados já no 0.40 só existirão em `manifests-v2`).

## O achado principal: o Ollama de produção está deixando 2–3× de velocidade na mesa

Mesmo GGUF (`qwen3-coder:30b` Q4_K_M), mesmo host:

| Configuração | geração tok/s | VRAM | onde está o modelo |
|---|---|---|---|
| **Produção hoje:** Ollama 0.32.15, `OLLAMA_CONTEXT_LENGTH=65536` | 30–32 | — | 33% CPU |
| Ollama 0.32.15, ctx 16k | 51–57 | — | 23% CPU |
| Ollama 0.32.15, ctx 16k + `LLAMA_ARG_N_CPU_MOE=10` + `num_gpu: 99` | 57–62 | 15 GB | 100% GPU |
| **Ollama 0.40.14, ctx 16k** | 63 | 15 GB | 99% GPU |
| **Ollama 0.40.14, ctx 16k + `LLAMA_ARG_N_CPU_MOE=10` + `num_gpu: 99`** | **69–70** | 15 GB | 100% GPU |
| llama.cpp puro, `--n-cpu-moe 10` (8 tarefas de código) | 71 | 15,4 GB | — |
| llama.cpp, `--cpu-moe --moe-cache-mib 10000` | 76 (64→87) | 12,3 GB | cache |
| **llama.cpp, `--cpu-moe --moe-cache-mib 11500`** | **92 (74→102)** | 13,8 GB | cache |
| **Ollama 0.40.14 + `LLAMA_ARG_CPU_MOE=1` + `LLAMA_ARG_MOE_CACHE_MIB=11500`** | **86–100** (1ª chamada fria: 58) | 13,8 GB | cache |

Por quê: desde a 0.30 o Ollama roda o próprio `llama-server` do llama.cpp e **herda o ambiente**, então
qualquer `LLAMA_ARG_*` vale para todos os modelos. `--n-cpu-moe` põe só os experts das primeiras N
camadas na RAM (atenção e o resto na GPU), em vez do split por camada inteira que o Ollama faz.
`--moe-cache-mib` mantém na GPU os experts mais usados e aquece com o uso — ganho de ~30% sobre
`--n-cpu-moe` em carga diversa, sem mudar a qualidade (mesmos pesos: 8/8 nos três modos via llama-server).

O primeiro número do cache (102 tok/s) veio da suíte `speed`, que repete o mesmo prompt e superestima
o hit do cache. Os números acima são das 8 tarefas de código, todas diferentes.

## Velocidade dos candidatos GLM/Kimi (llama-bench, CUDA, `-fa 1`)

| Modelo | geração | prompt | contexto 16k (geração) |
|---|---|---|---|
| GLM-4.7-Flash UD-Q4_K_XL (17,5 GB), `ncmoe 7` | 67,3 | 1236 | 48,1 (KV q8) |
| idem Vulkan | 56,6 | 789 | — |
| Kimi-Linear Q3_K_S (21,6 GB), `ncmoe 12` | 60,5 | 611 | 56,8 (KV f16) |
| qwen3-coder:30b, `ncmoe 8` | 71,6 | 1217 | — |

A medição do Kimi a 32k coincidiu com outra sessão carregando modelo no Ollama — descartada.

## Qualidade (harness LFM3: schema JSON, `think:false`, T=0.1, `repeat_penalty` 1.0)

| Modelo | classify launch/estágio | extract certos/inventados | etl aluc./omissões | RAG resp./recusa | tools | código |
|---|---|---|---|---|---|---|
| qwen3-coder:30b | 100% / 100% | 50% / 0 | 2 / 2 | 4/4 · 10/10 | 6/6 | **8/8** |
| GLM-4.7-Flash | 83% / 67% | 50% / 1 | 0 / 0 | 4/4 · 9/10 | 6/6 | 4/8 (think 5/8) |
| Kimi-Linear Q3 | 100% / 100% | 69% / 6 | 0 / 0 | 4/4 · 10/10 | 5/6 | 4/8 |
| gemma3:12b (estudo LFM3) | 100% / 100% | 69% / 4 | — | 4/4 · 9/10 | — | — |
| qwen3:14b (estudo LFM3) | 94% / 89% | 78% / 4 | — | 4/4 · 10/10 | 6/6 | — |

Mesmas ressalvas do `lfm3-avaliacao.md`: n pequeno (1 item de classify = 5,5 pontos), dados
sintéticos, uma seed. O Kimi foi testado em Q3 (o Q4 de 29–30 GB não cabe na RAM).

## Armadilhas (custaram tempo)

- **`ollama ps` mente com o cache de experts:** com `LLAMA_ARG_CPU_MOE` + `MOE_CACHE_MIB` ele reporta
  **1,9 GB** enquanto a VRAM real é **13,8 GB**. O agendador do Ollama acha que sobra GPU e pode
  carregar outro modelo por cima (ou o ComfyUI tentar alocar) → OOM. Em produção, usar com
  `OLLAMA_MAX_LOADED_MODELS=1` e lembrar que o `comfyui` não convive com isso.
- **Variáveis `LLAMA_ARG_*` no Ollama valem para todo modelo.** `LLAMA_ARG_MOE_CACHE_MIB` faz
  **qualquer modelo denso falhar ao carregar** (`MoE cache requires a MoE model`) — não usar no
  Ollama compartilhado. `LLAMA_ARG_N_CPU_MOE` fixo precisa caber no **maior** `num_ctx` pedido: a 65k,
  N<20 estoura com HTTP 500 e N=20 não ganha nada sobre o padrão do 0.40.
- **Ollama 0.40 migra o diretório de modelos:** na primeira execução cria `models/manifests-v2`; com
  o diretório `:ro` responde HTTP 500 (`mkdir .../manifests-v2: read-only file system`). Subir o pin
  de produção é uma **migração do store**, não só troca de imagem — fazer backup dos manifests antes.
- **Kimi-Linear:** `n_embd_head_v=72` → **cache V em q8_0 não funciona** (no llama-bench aparece como
  "failed to create context", parece OOM). Usar f16.
- **GGUF Unsloth do GLM-4.7-Flash não tem os tensores MTP** (`nextn`), embora o modelo original tenha
  1 camada — `--spec-type draft-mtp` não se aplica a esse arquivo.
- **Vulkan enxerga a iGPU** Radeon do 7600X como `Vulkan0`; fixar `-dev Vulkan1`.
- **Build CUDA oficial:** extrair o `cudart-*` na mesma pasta dos binários (senão `--list-devices`
  mostra `(none)`); usar o de CUDA 12.8 — o de 13.5 exige driver mais novo que o 13.2 instalado.
- **A GPU é compartilhada com outras sessões Claude** que delegam codegen ao Ollama (`qwen.py` dos
  SDD). Se o Ollama carrega um modelo enquanto outro processo ocupa a VRAM, ele põe ~90% na CPU e
  **não reposiciona** até descarregar. O `wait_gpu.sh` do harness espera Ollama ocioso + GPU livre.

## Próximos passos

1. ~~Subir o Ollama para 0.40 e liberar CPU~~ — **feito** (acima). Como bônus, destrava o LFM3 (exige ≥0.40).
2. **O ganho restante (51 → ~77–82 tok/s a 65k) exige um `llama-server` dedicado ao qwen3-coder**
   com `--cpu-moe --moe-cache-mib 10000` (medido: 8/8 no código, 13,8–15,3 GB de VRAM), exposto via
   LiteLLM, com o Ollama continuando a servir os densos. Custo: um serviço a mais no compose, e os dois
   disputando a mesma GPU (precisa de política de descarga, como o `OllamaFlushVRAM` do ComfyUI).
3. Quem quiser velocidade no contexto curto pode pedir `num_ctx` menor por requisição (16k: 63 tok/s
   no 0.40) sem mexer no padrão.
4. **GLM/Kimi grandes:** a alavanca é RAM (AM5 aceita 96–128 GB DDR5), não Vulkan nem GPU. Para uso
   pontual, `glm-5.2:cloud` já está no Ollama.

## Reproduzir

```bash
cd research/sdlc-agentico/glm-kimi-bench
# bench bruto (CUDA × Vulkan, sweep de --n-cpu-moe): lb.sh <cuda|vulkan> <label> <gguf> -ngl 99 -ncmoe 8 -p 2048 -n 128
# qualidade (sobe llama-server + shim Ollama→OpenAI na :11500 e roda as suítes):
./run_model.sh glm47flash ~/AI/models/gguf/glm-4.7-flash/GLM-4.7-Flash-UD-Q4_K_XL.gguf 9 q8 classify extract etl rag tools speed code code-think
# cache de experts com carga diversa:
SUITE=code ./cachetest.sh qc-cache11g <gguf> --cpu-moe --moe-cache-mib 11500
# controle Ollama descartável (porta 11435): precisa de prompt.txt e de OLLAMA40_DIR com cópia gravável dos manifests
python3 -c "open('prompt.txt','w').write('Explique em detalhes, em português, como funciona um pipeline de CI/CD com testes, revisão de código e deploy canário. '*20+'\nResposta:')"
IMAGES=ollama/ollama:0.40.14 OLLAMA40_DIR=/caminho/gravavel ./ollama_ctrl.sh
```

`GPU_QUIET_TICKS=1` pula a espera de 5 min de Ollama ocioso no `wait_gpu.sh`.
