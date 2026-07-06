# Backstage Developer Portal

Control-plane developer portal for the Agent Platform, built on
[Backstage](https://backstage.io) (legacy/classic frontend system,
scaffolded via `create-app --legacy`).

## Plugins

Six custom plugins live under `plugins/`, wired into the sidebar and
`packages/app/src/App.tsx`:

| Plugin | What it does |
|---|---|
| `agent-registry` | Table of registered agents (name, owner, version, health, tags, capabilities), calling Agent Registry's `POST /api/v1/search` via the backend proxy. |
| `mcp-registry` | Servers/Tools tabs, calling MCP Registry's `GET /api/v1/search/servers` and `GET /api/v1/search/tools`. |
| `temporal` | Link-out card to the Temporal Web UI (`temporal-ui` container) -- intentionally thin since Temporal already ships a full UI. |
| `langfuse` | Link-out card to the Langfuse dashboard -- same reasoning as Temporal. |
| `litellm` | Status widget (provider health + configured models via `GET /health/ready` and `GET /config`) plus a link-out to LiteLLM's own docs/UI. |
| `kubernetes-status` | Static/informational page. There's no live Kubernetes cluster in this repo yet (`infrastructure/kubernetes` is "not yet implemented"), so this deliberately isn't wired to `@backstage/plugin-kubernetes`. |

Documentation is handled by Backstage's built-in **TechDocs** plugin
(`/docs` route), not a custom plugin -- see below.

## Backend proxy

`app-config.yaml`'s `proxy.endpoints` block routes frontend calls through
the backend to the platform's own services (`agent-registry`,
`mcp-registry`, `temporal-ui`, `langfuse`, `litellm-service`), using
in-network Docker Compose hostnames. This avoids CORS and keeps service
URLs server-side-configured rather than baked into the frontend bundle.

The Temporal/Langfuse/LiteLLM link-out cards instead read
`temporal.uiUrl` / `langfuse.uiUrl` / `litellm.uiUrl` from config (see each
plugin's `config.d.ts`), since those need a browser-reachable, host-mapped
URL (e.g. `http://localhost:8080`), not an in-network one.

## TechDocs

Configured with `generator.runIn: local` (not `docker`), since running the
`docker` generator mode would require Docker-in-Docker socket access that
isn't wired into `docker-compose.yml`. The image installs
`mkdocs-techdocs-core` directly instead (see `Dockerfile`).

TechDocs reads from the repo's root `mkdocs.yml` and `docs/`, referenced by
the `backstage.io/techdocs-ref: dir:.` annotation in the repo-root
`catalog-info.yaml`. Since the Docker build context is this directory (not
the whole repo), `docker-compose.yml` bind-mounts `docs/`, `mkdocs.yml`,
and `catalog-info.yaml` read-only into the container at `/repo/`, and
`app-config.production.yaml`'s catalog location points there.

## Database

Uses the `backstage` Postgres database already provisioned by
`infrastructure/postgres/init.sql`, via the `POSTGRES_HOST`/`POSTGRES_USER`/
`POSTGRES_PASSWORD`/`POSTGRES_DB` env vars docker-compose.yml passes in.

## Running

Via Docker Compose (recommended -- this is what's actually tested):

```bash
docker compose --profile platform up -d postgres backstage
```

Available at `http://localhost:3000`. Requires `postgres` to be healthy
first (compose handles the dependency).

Locally via `yarn start` (frontend on 3000, backend on 7007) -- note this
uses the base `app-config.yaml` (sqlite-free Postgres config still
applies, so a local Postgres must be reachable), and the catalog's
`catalog-info.yaml` location will need adjusting from `/repo/catalog-info.yaml`
to the real relative path documented inline in `app-config.yaml`:

```bash
yarn install
yarn start
```

## Building the Docker image

The Dockerfile is a self-contained multi-stage build (compiles from source
inside the image) rather than Backstage's default `packages/backend/Dockerfile`
pattern (which expects a pre-built `dist/*.tar.gz` produced on the host
first) -- this matches how `docker-compose.yml` invokes it, with a build
context of this directory and no separate pre-build step:

```bash
docker compose build backstage
```
