# Multi-stage build: compiles the Backstage app from source inside the
# image, since docker-compose's build context is this directory with no
# separate pre-build step (unlike Backstage's default packages/backend
# Dockerfile, which expects `yarn build:backend` to have already produced
# packages/backend/dist/*.tar.gz on the host).
FROM node:24-bookworm-slim AS build

ENV PYTHON=/usr/bin/python3
RUN --mount=type=cache,target=/var/cache/apt,sharing=locked \
    --mount=type=cache,target=/var/lib/apt,sharing=locked \
    apt-get update && \
    apt-get install -y --no-install-recommends python3 g++ build-essential libsqlite3-dev && \
    rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY . .

RUN --mount=type=cache,target=/root/.cache/yarn,sharing=locked \
    node .yarn/releases/yarn-4.13.0.cjs install --immutable

RUN node .yarn/releases/yarn-4.13.0.cjs tsc && \
    node .yarn/releases/yarn-4.13.0.cjs build:backend

FROM node:24-bookworm-slim

ENV PYTHON=/usr/bin/python3
RUN --mount=type=cache,target=/var/cache/apt,sharing=locked \
    --mount=type=cache,target=/var/lib/apt,sharing=locked \
    apt-get update && \
    apt-get install -y --no-install-recommends python3 g++ build-essential libsqlite3-dev && \
    rm -rf /var/lib/apt/lists/*

USER node
WORKDIR /app
ENV NODE_ENV=production
ENV NODE_OPTIONS="--no-node-snapshot"

# TechDocs is configured with generator.runIn: local (see app-config.yaml),
# which shells out to the `mkdocs` CLI directly instead of spinning up a
# separate Docker container -- so mkdocs-techdocs-core must be on PATH here.
USER root
RUN --mount=type=cache,target=/var/cache/apt,sharing=locked \
    --mount=type=cache,target=/var/lib/apt,sharing=locked \
    apt-get update && \
    apt-get install -y --no-install-recommends python3-pip && \
    pip3 install --break-system-packages --no-cache-dir mkdocs-techdocs-core && \
    rm -rf /var/lib/apt/lists/*
USER node

COPY --chown=node:node --from=build /app/.yarn ./.yarn
COPY --chown=node:node --from=build /app/.yarnrc.yml ./
COPY --chown=node:node --from=build /app/backstage.json ./
COPY --chown=node:node --from=build /app/yarn.lock /app/package.json /app/packages/backend/dist/skeleton.tar.gz ./
RUN tar xzf skeleton.tar.gz && rm skeleton.tar.gz

RUN --mount=type=cache,target=/home/node/.cache/yarn,sharing=locked,uid=1000,gid=1000 \
    node .yarn/releases/yarn-4.13.0.cjs workspaces focus --all --production

COPY --chown=node:node --from=build /app/examples ./examples
COPY --chown=node:node --from=build /app/packages/backend/dist/bundle.tar.gz /app/app-config*.yaml ./
RUN tar xzf bundle.tar.gz && rm bundle.tar.gz

EXPOSE 3000

CMD ["node", "packages/backend", "--config", "app-config.yaml", "--config", "app-config.production.yaml"]
