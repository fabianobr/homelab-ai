# LFM3 (Liquid AI) — avaliação nos casos de uso do homelab

Data: 2026-11-04 · GPU: RTX 5060 Ti 16 GB · Harness: [`lfm3-bench/`](lfm3-bench/)

## Veredito

| Caso de uso | LFM3 serve? | Por quê |
|---|---|---|
| **youtube-etl** (extrair métricas de transcrição → JSON) | ✅ candidato | q8_0 e bf16: JSON válido 3/3, nenhuma métrica inventada, null respeitado. Empata com o `llama3.2` atual — ganho é só se o objetivo for trocar de modelo. **Não testado com transcrições longas reais.** |
| **Tool calling / roteamento simples** | ✅ promissor | bf16 6/6 sem chamadas espúrias; q8 5–6/6; q4 cai para 4/6 (2 chamadas indevidas). |
| **CarWatch `classify`** (lançamento sim/não + estágio) | ❌ não substitui o Haiku | Perde lançamentos (3–6 falsos negativos em 9 lançamentos), estágio certo em ~55%. Falso positivo ≈ 0. |
| **CarWatch `extract`** (JSON do artigo) | ❌ | Inventa `event_date` em 3/3 artigos (q8), `bev` + bateria de 200 kWh para picape diesel (q4), kW tratado como hp, mercados fora do texto. |
| **RAG / responder só com o contexto** | ⚠️ só com thinking | Sem thinking recusa perguntas respondíveis ("Não sei… o contexto menciona X"). Com thinking 4/4, mas 3–4× mais tokens. |
| **Visão (LFM3-VL)** | ❌ para OCR confiável | Lê tabela 4/4, mas **alucina** em 2 de 3 perguntas sobre o que não está na imagem ("A placa é Aurora"). `qwen2.5vl:7b` acertou 7/7. |

**Velocidade é o argumento real:** 282 tok/s (q4) vs 41 (qwen3:14b) e 48 (gemma3:12b); classificar 18 manchetes em ~3 s vs ~16 s (gemma3) e ~55 s (qwen3:14b) — tempos incluem carga do modelo.

**Achado fora do LFM3:** na classificação do CarWatch o `gemma3:12b` local acertou 18/18 (estágio 100%) em ~16 s — candidato melhor que o LFM3 para o fallback local do Haiku. n=18, sintético: hipótese a confirmar, não conclusão.

## Versões estudadas (lançadas em 2026-10-27)

| Modelo | Tamanho | Testado? |
|---|---|---|
| `LFM3-1.7B` texto, ctx 256K | q4_K_M 1,1 GB · q8_0 1,8 GB · bf16 3,5 GB | ✅ as três |
| `LFM3-VL-2B` visão/vídeo | q4_K_M 1,5 GB | ✅ q4 |
| `d1-2B` modelo de **decisão** (não é chat; 1 forward pass, devolve P(sim) e `None` quando falta o dado) | 3,9 GB | ⏸ **pendente** — só roda via Transformers com `trust_remote_code=True`; execução de código do HF não foi autorizada |
| `LFM3-Audio-2B`, `LFM3-Omni-2B`, `d1-Omni-2B` | — | ➖ sem caso de uso de áudio no repo; não baixados |

## Armadilhas de configuração (importam mais que a escolha da quantização)

1. **Ollama de produção (`0.32.15`) não consegue nem baixar o LFM3.** Os testes rodaram num container descartável `ollama/ollama:0.40.14` na porta 11435. Usar em produção exige subir o pin da imagem (mudança de infra, passa pelo `infra-change`).
2. **Não use `repeat_penalty=1.1` do model card em JSON.** Penaliza as chaves repetidas: q4 renomeou `is_launch`→`launch` e degenerou até o limite de tokens. Com `1.0`: 3/3 lotes válidos.
3. **Use `format` (JSON Schema) do Ollama.** Sem ele (rep 1.0), extract falha: q8 0/3 JSON válido, bf16 1/3, q4 2/3 — saída vira pseudo-JSON com raciocínio vazando no texto. Com schema: 3/3.
4. **Thinking vem ligado por padrão e é uma armadilha para saída estruturada.** Classify com thinking: 0/3 válidos, os 3000 tokens do lote gastos pensando. Usar `think:false` (API do Ollama) para extração/classificação.
5. **Lotes pequenos ajudam pouco:** classify com 1 item por chamada deu 78% (vs 83% em lote de 8) — o limite é o modelo, não o tamanho do lote.

## Resultados

Dados sintéticos escritos por mim (18 manchetes, 3 artigos, 3 transcrições, 14 perguntas RAG (4 respondíveis, 10 não), 6 casos de tool). Prompts de produção reais (`classify.py`, `extract.py`, nó "Montar Prompt Ollama" do youtube-etl). `repeat_penalty=1.0`, `think:false`, com schema. Baselines a T=0.1/seed 7; LFM3 também em 3 seeds a T=0.3.

### Qualidade

| Modelo | classify is_launch | classify estágio | extract campos certos | extract inventados | tools |
|---|---|---|---|---|---|
| lfm3 q4_K_M | 83% (61–83%) | 56% | 62% | 9 | 4/6 |
| lfm3 q8_0 | 72% (67–72%) | 56% | 72% | 6 | 5–6/6 |
| lfm3 bf16 | 72% (67–72%) | 56% | 72% | 6 | 6/6 |
| llama3.2 (3B) | 83% | 67% | 50% (omite quase tudo) | 0 | 4/6 |
| qwen3:14b | 94% | 89% | 78% | 4 | 6/6 |
| gemma3:12b | **100%** | **100%** | 69% | 4 | sem suporte |

Entre parênteses: faixa nas 3 seeds. "Inventados" = campo preenchido que não está no texto (mais `event_date`, mercados e conversões erradas). O `llama3.2` zera por omissão, não por rigor.

`event_date` inventado **também ocorre no qwen3:14b** (3/3 artigos): em parte é efeito do prompt de produção (`event_date: data do anúncio` sem permitir `null`), não só do modelo.

### Alucinação / recusa (RAG com contexto + 4 entidades fictícias)

| Modelo | respondíveis certas | irrespondíveis recusadas |
|---|---|---|
| lfm3 (q4/q8/bf16), prompt estrito | 0/4 | 10/10 |
| lfm3 (q4 / q8 / bf16), prompt suave | 1/4 · 2/4 · 2/4 | 10/10 |
| lfm3 q8 **com thinking** | 4/4 | 10/10¹ |
| qwen3:14b | 4/4 | 10/10 |
| gemma3:12b | 4/4 | 9/10 |
| llama3.2 | 3/4 | 8/10 |

¹ O avaliador marcou 9/10; a falha era uma recusa correta ("O contexto não contém…") que meu regex não pegou.

O LFM3 quase não inventa — mas porque **recusa demais**: responde "Não sei com base no contexto" e na frase seguinte cita a resposta certa. Vira inútil como RAG sem thinking.

### Velocidade (prompt de ~3k tokens, 300 tokens de saída, GPU sozinha)

| Modelo | tok/s | tempo total |
|---|---|---|
| lfm3 q4_K_M | 282 | 1,0 s |
| lfm3 q8_0 | 190 | 1,3 s |
| llama3.2 | 151 | 1,4 s |
| lfm3 bf16 | 112 | 2,2 s |
| gemma3:12b | 48 | 5,4 s |
| qwen3:14b | 41 | 6,8 s |

Prefill ~0,07–0,1 s em todos. Medição inicial do qwen3:14b deu 8,7 tok/s por disputa de VRAM com outros modelos carregados — descartada e refeita isolada. O q8 não ganha qualidade sobre o q4 na classificação, mas é mais estável em tools e extract.

## Limitações — leia antes de decidir algo

- **n minúsculo e dados sintéticos.** 18 manchetes → 1 item = 5,5 pontos. Diferenças de ±1 item não significam nada; só a direção geral.
- **Transcrições de teste têm ~100 palavras.** As reais do youtube-etl são muito maiores; qualidade do 1.7B em contexto longo **não foi medida**.
- **Não comparado com o Haiku** (nenhuma chamada paga feita). "Não substitui o Haiku" é inferência a partir do desempenho absoluto, não de head-to-head.
- Avaliadores heurísticos (regex de recusa, comparação de campos) erraram em ambos os sentidos; os casos corrigidos estão citados acima, outros podem restar.
- Baselines só a T=0.1, uma seed.
- Qualidade de geração em PT-BR (resumos) não avaliada além dos campos do ETL.

## Reproduzir

```bash
# Ollama novo, descartável, GPU via CDI como o de produção
docker run -d --name ollama-lfm3-test --device nvidia.com/gpu=all \
  -p 127.0.0.1:11435:11434 -v <dir>:/root/.ollama ollama/ollama:0.40.14
for t in lfm3:1.7b-q4_K_M lfm3:1.7b-q8_0 lfm3:1.7b-bf16 lfm3-vl:2b-q4_K_M; do
  docker exec ollama-lfm3-test ollama pull $t; done
cd research/sdlc-agentico/lfm3-bench && ./matrix.sh   # já exporta LFM_REP=1.0; roda cada suíte com schema 0 e 1
mkdir -p img results && python3 mkimg.py img/test1.png
python3 vlbench.py http://localhost:11435 lfm3-vl:2b-q4_K_M lfm3-vl-q4
```

Variáveis do harness: `LFM_REP` (repeat_penalty), `LFM_SCHEMA=1` (format JSON Schema), `LFM_BATCH`, `LFM_SEED`, `LFM_RAG_SOFT=1`. O container de baseline usado foi o Ollama de produção (`:11434`).

## Próximos passos sugeridos

1. Decidir sobre o **d1-2B**: é o único LFM3 desenhado para classificação/extração com `None` explícito; pode resolver justamente classify e extract. Exige autorizar `trust_remote_code=True` (ou revisar o código do repo `LiquidAI/d1-2B` antes).
2. Testar o `gemma3:12b` como fallback local do `classify` com manchetes reais do banco do CarWatch.
3. Se for trocar o modelo do youtube-etl: rodar 5–10 transcrições reais longas comparando `llama3.2` × `lfm3:1.7b-q8_0` com `format` schema e `think:false`.
