# Plano — montar o MoneyPrinterTurbo (MPT) fora do homelab-ai

**Criado:** 2026-08-29
**Diagnóstico de origem:** artifact `claude.ai/code/artifact/1f73bf19-8504-497e-9f03-a8215f237e3d`
**Repo alvo:** https://github.com/harry0703/MoneyPrinterTurbo (MIT, branch `main`)
**Onde vai morar:** `~/AI/MoneyPrinterTurbo` — irmão de `~/AI/ComfyUI`, **fora** do `homelab-ai`
**Executor:** uma **nova sessão** aberta já dentro de `~/AI/MoneyPrinterTurbo` (o `CLAUDE.md` de lá dá o contexto do homelab).

---

## Princípio

`homelab-ai` é público e é **infra**. O código do MPT (repo próprio, grande, ~20 providers,
push diário) **não é vendorado** nele — mesmo padrão do ComfyUI (`COMFYUI_SOURCE_DIR` aponta
pra `~/AI/ComfyUI`, fora do repo) e da decisão do `media-meme-pipeline`.

O que entra no `homelab-ai` (um commit só): chave nova no `homelab.env`, serviço no
`docker-compose.yml` sob profile novo, `docs/moneyprinterturbo.md`, e os 4 docs de convenção
(`CLAUDE.md`, `infra/SERVICES.md`, `README.md`, tabela de portas/profiles).

---

## Serviços do homelab-ai que o MPT vai consumir

| Serviço | De dentro de outro container | Do host | Uso no MPT |
|---|---|---|---|
| Ollama | `http://ollama:11434` | `http://127.0.0.1:11434` | `llm_provider = "ollama"` (roteiro) |
| LiteLLM | `http://litellm:4000` | `http://127.0.0.1:4000` | alternativa a `llm_provider = "litellm"` |
| n8n | `http://n8n:5678` | `http://127.0.0.1:5678` | orquestração futura (opcional) |

Rede do compose: os serviços do `infra/docker/docker-compose.yml` estão na mesma rede
default do projeto. Se o MPT subir **no mesmo compose**, usa os nomes de serviço
(`ollama:11434`). Se subir em compose próprio, usa `host.docker.internal` ou
`127.0.0.1` com `network_mode` adequado — **preferir o mesmo compose** (ver Fase 2).

Modelos Ollama instalados hoje: `qwen3.8:27b-mtp-q4_K_M` (checar com
`curl -s http://localhost:11434/api/tags` na hora — pode ter mudado).

---

## Restrições desta máquina (não repetir tentativa em loop)

- **Sem TTY: `sudo` falha.** Passo de root → entregar o comando exato pro usuário rodar.
- **Arquivos dentro de container são de root.** Editar via `docker exec`, não pelo host.
- **Automação de browser não alcança `127.0.0.1`.** A WebUI `:8501` só dá pra validar por
  `curl`/API/logs, não por browser tool.
- **Portas nunca na internet.** `:8501` e `:8080` em `127.0.0.1` + Cloudflare Access.
- **RAM apertada** (~26/29 GB usados) e **disco em 81%** (133 GB livres). Render MoviePy+FFmpeg
  é CPU/RAM-intensivo. Definir `max_concurrent_tasks = 1` e limite de memória no serviço.
- **`homelab-ai` é público:** rodar `pre-commit run --all-files` antes de qualquer commit lá.
  A chave Pexels **nunca** entra no repo — vive em `~/AI/MoneyPrinterTurbo/config.toml`.

---

## Fase 0 — Pré-requisito manual do usuário

1. Criar chave grátis em https://www.pexels.com/api/ (ou Pixabay). Guardar para a Fase 3.
   (Sem chave dá pra testar só com `video_source = "local"` + uma pasta de clipes.)

---

## Fase 1 — Clonar o MPT na pasta certa

A pasta `~/AI/MoneyPrinterTurbo` já existe com `CLAUDE.md` (bootstrap desta sessão) e nada
mais. Trazer o código sem apagar o `CLAUDE.md`:

```bash
cd ~/AI/MoneyPrinterTurbo
git clone https://github.com/harry0703/MoneyPrinterTurbo.git /tmp/mpt-src
mv /tmp/mpt-src/.git .
git checkout -- .            # restaura os arquivos rastreados ao lado do CLAUDE.md
rm -rf /tmp/mpt-src
git log --oneline -1         # anotar o commit fixado
printf 'CLAUDE.md\nSETUP-NOTES.md\n' >> .git/info/exclude   # nossos arquivos ficam fora do git do MPT
```

Fixar o commit no `docs/moneyprinterturbo.md` do homelab (Fase 4). **Não** dar `git pull`
sem revisar o diff — upstream muda todo dia.

---

## Fase 2 — Wiring no homelab-ai (branch + commit único)

Trabalhar em `~/homelab-ai` numa branch nova (`feat/moneyprinterturbo`).

### 2a. `homelab.env` (raiz, gitignored)

Adicionar:
```
MPT_SOURCE_DIR=~/AI/MoneyPrinterTurbo
```

### 2b. `infra/docker/docker-compose.yml` — profile novo `video`

Espelhar o padrão do serviço `comfyui` (build com `context` externo + `dockerfile` do repo,
ou build direto do Dockerfile do próprio MPT). Duas opções:

- **Opção A (recomendada):** `build.context: ${MPT_SOURCE_DIR:?}` usando o `Dockerfile` que já
  vem no MPT (`python:3.11-slim-bullseye`, instala `git` + `ffmpeg`, expõe `8501`).
- Opção B: Dockerfile próprio em `infra/docker/moneyprinterturbo/` só se precisar customizar.

Serviços:

```yaml
  mpt-webui:
    profiles: [video]
    build:
      context: ${MPT_SOURCE_DIR:?set MPT_SOURCE_DIR in homelab.env}
    container_name: mpt-webui
    restart: unless-stopped
    ports:
      - "127.0.0.1:8501:8501"
    volumes:
      - ${MPT_SOURCE_DIR:?}:/MoneyPrinterTurbo
    # sem GPU — só whisper usaria, e o default é subtitle_provider=edge
    deploy:
      resources:
        limits:
          memory: 6g
    # depends_on ollama? só se o profile video for sempre subido junto de media-pipeline.
    # Se não, deixar sem depends_on e apontar a URL do Ollama pelo config.

  mpt-api:
    profiles: [video]
    build:
      context: ${MPT_SOURCE_DIR:?}
    container_name: mpt-api
    restart: unless-stopped
    command: ["python3", "main.py"]
    ports:
      - "127.0.0.1:8080:8080"
    volumes:
      - ${MPT_SOURCE_DIR:?}:/MoneyPrinterTurbo
    deploy:
      resources:
        limits:
          memory: 6g
```

**Cuidado de porta:** `:8080` já é usado pelo SearXNG no host (`127.0.0.1:8080`). O
`mpt-api` **não pode** publicar `:8080` no host. Opções: publicar `127.0.0.1:8081:8080`,
ou não publicar a API (só WebUI) na primeira iteração. **Decidir e registrar.**

**Ollama de dentro do container:** se `mpt-*` sobe no mesmo compose e o profile `video` for
usado junto de `media-pipeline`, `ollama` resolve pelo nome. Se não, no `config.toml` usar
`ollama_base_url = "http://host.docker.internal:11434"` e adicionar
`extra_hosts: ["host.docker.internal:host-gateway"]` ao serviço.

### 2c. Verificar

```bash
cd ~/homelab-ai
docker compose --env-file homelab.env -f infra/docker/docker-compose.yml config --services
# deve listar mpt-webui e mpt-api quando --profile video
```

---

## Fase 3 — Config do MPT (fora do repo)

`~/AI/MoneyPrinterTurbo/config.toml` (copiar de `config.example.toml`), setar no mínimo:

```toml
[app]
  llm_provider = "ollama"
  ollama_base_url = "http://ollama:11434"      # ou host.docker.internal, ver 2b
  ollama_model_name = "qwen3.8:27b-mtp-q4_K_M" # confirmar com /api/tags
  pexels_api_keys = ["<CHAVE_DA_FASE_0>"]
  subtitle_provider = "edge"
  max_concurrent_tasks = 1
  video_source = "pexels"
[whisper]
  # deixar como está; não usado no modo edge
```

Esse arquivo é gitignored no MPT por padrão — confirmar no `.gitignore` dele.

---

## Fase 4 — Subir e validar

```bash
cd ~/homelab-ai
docker compose --env-file homelab.env -f infra/docker/docker-compose.yml \
  --profile media-pipeline --profile video up -d --build
# media-pipeline sobe o ollama; video sobe o mpt

docker compose ... ps            # mpt-webui healthy?
curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8501/_stcore/health
docker logs mpt-webui --tail 50
```

Gerar 1 vídeo curto em PT-BR pela WebUI (ou pela API se publicada). Critérios de aceite:
- roteiro sai coerente do Ollama local (sem estourar timeout);
- material Pexels baixa;
- legenda queima em sincronia aceitável;
- MP4 final abre.

Avaliar **voz TTS PT-BR** e **timing de legenda** — decidem se vale investir em TTS local
(Chatterbox) ou modo `whisper` depois.

---

## Fase 5 — Documentar no homelab-ai (mesmo commit da Fase 2)

- `docs/moneyprinterturbo.md` — runbook: o que é, commit fixado do upstream, como subir,
  porta escolhida pra API, como trocar o modelo Ollama, política de retenção dos MP4s.
- `CLAUDE.md` — nova linha no **Mapa das 4 trilhas** ou numa seção "Ferramentas externas
  hospedadas"; tabela **Subir a stack** ganha `mpt-webui`/`mpt-api` + profile `video` + portas;
  árvore de diretórios se criar `infra/docker/moneyprinterturbo/`.
- `infra/SERVICES.md` e `README.md` — mesma tabela de serviços/portas, manter de acordo.
- Seção **Portas nunca expostas** — adicionar a porta da API do MPT.
- `pre-commit run --all-files` antes do commit. Commit PT-BR: `feat(video): monta MoneyPrinterTurbo sob profile video`.

---

## Fase 6 — (Opcional, sessão futura) Agente autônomo

Só se a Fase 4 provar valor. Seguir o molde do `agents/youtube-etl/`:
`agents/mpt-video/` com `run.sh` (chama a API do MPT), `systemd/` (timer do usuário),
notificação via `agents/lib/telegram_notify.py` (bot Hermes, credencial de `$HOME/.hermes/.env`),
**política de retenção de MP4 explícita** (o `weekly-disk-guardian` não apaga nada sozinho),
e entrada na tabela de rotinas do `CLAUDE.md`. Estimativa: ~1 dia.

---

## Riscos / pontos de decisão em aberto

| Item | Decisão a tomar na execução |
|---|---|
| Conflito de porta `:8080` (SearXNG) | publicar API em `:8081` ou não publicar API na v1 |
| Ollama: nome de serviço vs `host.docker.internal` | depende se o profile `video` sempre sobe junto de `media-pipeline` |
| RAM: 6g de limite é chute | ajustar vendo `docker stats` durante um render real |
| `depends_on: ollama` | não adicionar se `video` puder subir sozinho |
| Modelo Ollama grande (27B) pode ser lento p/ roteiro | testar; cair pra um modelo menor se o timeout do MPT estourar |
