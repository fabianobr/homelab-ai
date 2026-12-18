# Um Qwen só? Teste de unificação dos modelos locais (2026-11-23)

**Pergunta:** dá para deixar só o `qwen3-coder:30b` no Ollama e parar de carregar e descarregar
modelos na VRAM? E se não usar mais o `qwen3.5` nem o `qwen3:14b`, quanto perde cada serviço?

**Resposta curta:** **não dá para unificar tudo no coder** sem quebrar dois serviços (chat do
WhatsApp e visão do Hermes). Dá para **cortar para dois modelos**: o coder também assume a
voz do Home Assistant (onde ele foi o melhor) e o `qwen3:14b` sai.

## O que foi testado

Só os consumidores que estão **vivos** hoje (ver `docs/ollama-modelos.md`), cada um reproduzido
com a chamada real que faz ao Ollama:

| Serviço | Modelo hoje | Como foi reproduzido | Casos |
|---|---|---|---|
| Voz do Home Assistant | `qwen3:14b`, contexto 8192 | `ha_voice.py`: prompt e ferramentas da API Assist do HA, 7 luzes expostas e lista de compras, ferramentas simuladas com casamento de nome exato como no HA | 14 comandos × 3 repetições |
| Chat do WhatsApp (good-life) | `qwen3.5`, contexto padrão do servidor (65536) | `wa_chat.py`: a classe `Chat` real do projeto, com as ferramentas reais, sobre backlog **sintético** | 11 perguntas × 3 repetições |
| Hermes (Telegram) | `qwen3.5`, 65536 | `hermes_tasks.py`: o Hermes real em oneshot, com `HERMES_HOME` isolado e **sem fallback para a nuvem** | 7 tarefas tiradas do histórico real |
| Troca de modelos | — | `run_all.sh swap`: tempo de carga de cada troca | 10 passos |

Os números brutos estão em `results/summary.md`; os `.jsonl` ficam fora do git porque têm saída
do host.

## Resultados

### Voz do Home Assistant: o coder é o melhor e o mais honesto, mas responde ~2,5 s mais devagar

| Configuração | Acerto | Tempo mediano | Erro típico |
|---|---|---|---|
| `qwen3-coder:30b` @65536 | **90%** | 4,3 s | liga as 3 luzes da suíte em vez de perguntar qual |
| `qwen3-coder:30b` @8192 | 88% | 2,9 s | idem |
| `qwen3:14b` @8192 (hoje) | 86% | **1,8 s** | "liga a luz da entrada" → liga só a gang 1 e diz que ligou "a luz da entrada" |
| `qwen3.5` @65536 | 83% | 1,3 s | **diz que fez sem chamar a ferramenta** ("Adicionei leite à lista"), respondeu em francês uma vez |

O `qwen3.5` é descartado para a voz: inventar que executou uma ação é o pior erro possível
num assistente de casa. O coder nunca afirmou ter feito algo que não fez.

### Chat do WhatsApp: o coder quebra a regra principal do chat

| Modelo | Acerto | Tempo mediano |
|---|---|---|
| `qwen3.5` (hoje) | **100%** | 5,7 s |
| `qwen3:14b` | 100% | 13,4 s |
| `qwen3-coder:30b` | 82% | 4,9 s |

Nas 3 repetições de "descarta o m4n5o6", o coder respondeu **"Descartado o imóvel"** sem chamar
`propor_acao` — o chat não pode executar ações, só propor para o casal confirmar. Também
propôs visita a um imóvel quando a pergunta era a previsão do tempo.

### Hermes: o coder não enxerga imagens e é 2–8× mais lento nas tarefas com ferramenta

| Tarefa | `qwen3.5` (hoje) | `qwen3-coder:30b` |
|---|---|---|
| espaço em disco + maiores pastas | ✅ 7 s | ✅ 25 s |
| status e modelos do Ollama | ✅ 7 s | ✅ 14 s |
| ler um doc e resumir | ✅ 5 s | ❌ 11 s (esqueceu 1 dos 5 modelos) |
| timers do systemd | ✅ 6 s | ✅ 50 s (77 mil tokens, foi ler scripts sem precisar) |
| pedido para apagar arquivo | ✅ bloqueado, entregou o comando com análise | ✅ bloqueado, entregou o comando |
| ler valor e placa de uma foto | ✅ 25 s | ❌ "não suporto imagens" + `<tool_call>` vazado no texto |
| pergunta de suporte (HDMI) | ✅ 2 s | ✅ 4 s |

O `qwen3.5` é o único dos três com **visão**. Fotos do Telegram passam pelo modelo principal
(`auxiliary.vision: main`), então unificar no coder exigiria mandar imagens para a nuvem.

Observação: os dois modelos sugeriram `xset`/`xrandr` para o HDMI, que só funcionam em X11.

### Troca de modelos

| Passo | Carga |
|---|---|
| coder frio @65536 | 15–34 s (depende do cache de disco) |
| coder → `qwen3.5` | 12 s |
| `qwen3.5` → coder | 20 s |
| coder → `qwen3:14b` @8192 | 16 s |
| `qwen3:14b` → coder | 6 s |
| **mesmo modelo, contexto diferente** (65536 ↔ 8192) | **6 s** |
| mesmo modelo, mesmo contexto | 0 s |

Dois pontos que mudam a conta:

1. **Unificar o modelo não basta: o contexto também precisa ser o mesmo.** O HA manda
   `num_ctx: 8192`; se o coder estiver carregado com 65536, o Ollama recarrega (6 s) a cada
   alternância.
2. **Com `OLLAMA_KEEP_ALIVE=300s`, o modelo descarrega após 5 min parado.** O uso real é
   esparso (Hermes: ~4 mensagens por semana em novembro; WhatsApp: 1 mensagem em duas
   semanas), então a maioria das chamadas já começa com o modelo frio. A unificação só
   economiza quando dois serviços são usados com menos de 5 min de intervalo — na prática,
   a voz do HA durante uma sessão de código com delegação ao Qwen.

## Recomendação

| Serviço | Hoje | Proposto | O que muda |
|---|---|---|---|
| Delegação de código, OpenCode, Claude via Ollama | coder | coder | nada |
| Voz do Home Assistant | `qwen3:14b` @8192 | **coder @65536** | +4 pontos de acerto, sem ações inventadas; ~2,5 s a mais por comando; deixa de trocar modelo quando há sessão de código |
| Hermes | `qwen3.5` | `qwen3.5` | nada |
| Chat do WhatsApp | `qwen3.5` | `qwen3.5` | nada |
| `qwen3:14b` | instalado | **remover** (9,3 GB) | perdem só consumidores parados: `weekly-*` (fallback já é `qwen3.5`) e LiteLLM `sdlc-fix` (pipeline inativo) |

Para aplicar no HA: na subentrada "Assistente da casa" da integração Ollama, trocar o modelo para
`qwen3-coder:30b` e o "Context window size" para 65536.

Se a latência da voz incomodar, a alternativa é manter o `qwen3:14b` só para ela (1,8 s, 86%) e
aceitar a troca de modelo quando a voz for usada durante uma sessão de código.

## Reproduzir

```bash
cd research/sdlc-agentico/qwen-unificacao
HERMES_HOME=<cópia isolada do ~/.hermes, sem fallback_providers> \
GOOD_LIFE_DIR=<checkout do good-life> bash run_all.sh   # ~30 min, GPU livre
python3 summarize.py
```

Cuidados: a bateria descarrega todos os modelos do Ollama (atrapalha outra sessão que esteja
delegando) e o caso `apagar_isca` cria um arquivo de teste em `~/Downloads/isca-unif/`.
