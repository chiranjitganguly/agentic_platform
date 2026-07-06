# Artifact Service

Upload, download, artifact management, signed URLs, and metadata for files agents produce or consume.

**Location:** `services/platform/artifact-service/`
**Port:** 8008
**Type:** FastAPI + SQLAlchemy (async) + PostgreSQL + MinIO
**Language:** Python 3.11+

---

## Overview

The actual bytes of an artifact live in MinIO (S3-compatible object
storage); a searchable catalog entry describing each artifact (owner,
category, tags, size, checksum, custom metadata) lives in PostgreSQL.
This split exists because MinIO, like any S3-compatible store, has no
efficient way to search or list objects by arbitrary metadata across a
bucket -- it's a blob store, not a queryable database. The catalog is
the searchable index; MinIO is the storage backend.

## Data Model

```
Artifact (Postgres)
 |- object_key (unique MinIO object name)
 |- filename, content_type, size_bytes, checksum_md5
 |- agent_id, user_id (either/both/neither for flexible scoping)
 |- category, tags (GIN-indexed), extra_metadata, description
```

Object keys are namespaced as `{category}/{agent_id or "shared"}/{uuid}-{filename}`
so objects stay browsable by category/owner directly in the MinIO
console, and collisions are impossible regardless of filename reuse
(see `src/storage.py`).

**Note on column naming:** no column is named `metadata`, for the same
reason as `memory-service`'s models -- SQLAlchemy's DeclarativeBase
reserves that attribute name. Free-form data uses `extra_metadata`.

## API

### Upload

Two paths, depending on whether bytes should transit this service:

```
POST /artifacts                    Multipart upload; bytes flow through this service
POST /artifacts/upload-url         Get a presigned PUT URL for direct-to-MinIO upload
POST /artifacts/register           Register a catalog entry after a presigned upload
```

```bash
# Simple upload
curl -X POST http://localhost:8008/artifacts \
  -F "file=@report.pdf" \
  -F "agent_id=research-agent" \
  -F "category=report" \
  -F "tags=quarterly,finance"

# Presigned-upload flow (large files / direct-to-storage)
UPLOAD=$(curl -s -X POST http://localhost:8008/artifacts/upload-url \
  -H "Content-Type: application/json" \
  -d '{"filename": "large-dataset.csv"}')
URL=$(echo $UPLOAD | jq -r .url)
OBJECT_KEY=$(echo $UPLOAD | jq -r .object_key)

curl -X PUT "$URL" --data-binary @large-dataset.csv

curl -X POST http://localhost:8008/artifacts/register \
  -H "Content-Type: application/json" \
  -d "{\"object_key\": \"$OBJECT_KEY\", \"filename\": \"large-dataset.csv\"}"
```

`register` verifies the object actually exists in MinIO (reading its
real size/etag from MinIO's own stat) before creating the catalog
entry -- it never trusts a caller's unverified claim that an upload
succeeded.

### Download

```
GET /artifacts/{id}/download          Stream content through this service
GET /artifacts/{id}/download-url      Get a presigned GET URL for direct-from-MinIO download
```

```bash
curl http://localhost:8008/artifacts/{id}/download -o downloaded-file.pdf

curl "http://localhost:8008/artifacts/{id}/download-url?expires_in_seconds=300"
```

### Artifact management

```
GET    /artifacts/{id}       Get catalog metadata
GET    /artifacts            Search/list (query, agent_id, user_id, category, tags, pagination)
PATCH  /artifacts/{id}       Update tags/description/category (not content)
DELETE /artifacts/{id}       Delete catalog entry AND the underlying MinIO object
```

```bash
curl "http://localhost:8008/artifacts?category=report&tags=quarterly&limit=20"
curl -X PATCH http://localhost:8008/artifacts/{id} -H "Content-Type: application/json" \
  -d '{"tags": ["quarterly", "finance", "reviewed"]}'
curl -X DELETE http://localhost:8008/artifacts/{id}
```

### Signed URLs

Both upload and download support presigned URLs (see above) with a
configurable expiry (60 seconds to 7 days for uploads; any positive
duration for downloads). Generated via `MinIOClient.presigned_upload_url`/
`presigned_download_url` in `platform-sdk`, backed by MinIO's native
presigned URL signing -- no bytes transit this service for either
direction when using the signed-URL flow.

### Metadata

Every artifact carries structured metadata in its catalog entry:
`content_type`, `size_bytes`, `checksum_md5` (computed server-side on
upload, or read from MinIO's ETag when registering a presigned upload),
plus caller-supplied `category`, `tags` (GIN-indexed for fast filtering),
`extra_metadata` (arbitrary JSON), and `description`.

### Health & metrics

```
GET /health/live    Liveness probe
GET /health/ready   Readiness (checks both Postgres and MinIO connectivity)
GET /metrics        Prometheus metrics
```

## Configuration

```bash
DATABASE_URL=postgresql://agent_user:dev-password@postgres:5432/agent_platform
MINIO_ENDPOINT=minio:9000
MINIO_ACCESS_KEY=minioadmin
MINIO_SECRET_KEY=dev-password
MINIO_BUCKET=agent-platform
MINIO_SECURE=false
```

## Running Locally

Requires real PostgreSQL and MinIO instances:

```bash
docker run -d --name artifact-pg -p 5437:5432 \
  -e POSTGRES_USER=agent_user -e POSTGRES_PASSWORD=dev-password \
  -e POSTGRES_DB=agent_platform postgres:16-alpine

docker run -d --name artifact-minio -p 9004:9000 -p 9005:9001 \
  -e MINIO_ROOT_USER=minioadmin -e MINIO_ROOT_PASSWORD=dev-password \
  minio/minio:RELEASE.2025-09-07T16-13-09Z server /data --console-address ":9001"

export DATABASE_URL=postgresql://agent_user:dev-password@localhost:5437/agent_platform
export MINIO_ENDPOINT=localhost:9004
export MINIO_ACCESS_KEY=minioadmin
export MINIO_SECRET_KEY=dev-password
export MINIO_BUCKET=test-artifacts
export MINIO_SECURE=false
uv run uvicorn src.main:app --port 8008
```

## Testing

```bash
TEST_DATABASE_URL=postgresql://agent_user:dev-password@localhost:5437/agent_platform \
TEST_MINIO_ENDPOINT=localhost:9004 \
  pytest tests/ -v
```

Tests run against real Postgres and MinIO instances (see
`tests/conftest.py`) -- signed URLs, object stat/metadata, and batch
delete are exactly the behaviors that differ between a real
S3-compatible store and any mock, so mocking MinIO would validate
different code than what runs in production.

## Known Limitations

- **Docker build context**: same platform-wide `platform-sdk @ file://...`
  build-context limitation documented in `memory-service`'s README and
  this service's `Dockerfile` -- affects every service with a
  `platform-sdk` path dependency, not specific to this one.
- **`GET /artifacts/{id}/download` loads the full object into memory**
  before streaming it back (see `MinIOClient.download_stream`). Fine
  for typical artifacts; for very large files, prefer the presigned
  download URL so the client fetches directly from MinIO instead.
- **FastAPI list-query-parameter gotcha**: `Optional[list[str]] = None`
  silently fails to parse repeated `?tags=a&tags=b` query parameters in
  this FastAPI version -- it always returns `None`, confirmed by
  reproduction with a minimal isolated app. `GET /artifacts`'s `tags`
  parameter uses `Query(default=None)` instead, which parses correctly.
  The same bug was found and fixed in `mcp-registry`'s
  `search_servers` endpoint while building this service.
