FROM node:24.22.3-bookworm-slim@sha256:dc26ae92c9fb15cf6b1d63e20f0944b2efe0f115b20e00be48fb23fceb061c54

ARG DSH_VERSION=0.2.2-rc.5

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        bash \
        ca-certificates \
        curl \
        g++ \
        git \
        make \
        python3 \
    && npm install -g --foreground-scripts "@deepseek-ai/dsh@${DSH_VERSION}" \
    && rm -rf /var/lib/apt/lists/* /root/.npm

RUN mkdir -p /workspace /dsh-home/.npm \
    && chown -R node:node /workspace /dsh-home

COPY --chown=node:node supervisor.mjs /usr/local/lib/deepseek-harness/supervisor.mjs

USER node
WORKDIR /workspace

ENV HOME=/dsh-home \
    DSH_HOME=/dsh-home \
    npm_config_cache=/dsh-home/.npm \
    DSH_TELEMETRY_DISABLED=1
