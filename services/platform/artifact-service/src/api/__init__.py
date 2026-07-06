"""API routes for the Artifact Service.

Two upload paths:
  - POST /artifacts (multipart/form-data): bytes flow through this
    service, which uploads to MinIO and registers the catalog entry
    atomically. Simple, but every byte transits this service.
  - POST /artifacts/upload-url + POST /artifacts/register: the caller
    gets a presigned PUT URL, uploads directly to MinIO, then registers
    the catalog entry. Better for large files or when the caller
    shouldn't route bytes through this service at all.

Download similarly offers both a direct streaming download and a
presigned GET URL.
"""

import hashlib
from typing import AsyncGenerator, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, UploadFile, status
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from platform_sdk import MinIOClient, get_logger, tracer

from src.database import ArtifactAlreadyExistsError, ArtifactCatalog
from src.schemas import (
    ArtifactResponse,
    ListArtifactsResponse,
    PresignedDownloadUrlResponse,
    PresignedUploadUrlResponse,
    RegisterArtifactRequest,
    RequestUploadUrlRequest,
    UpdateArtifactRequest,
)
from src.storage import generate_object_key

logger = get_logger(__name__)

router = APIRouter(prefix="/artifacts", tags=["artifacts"])


async def get_session(request: Request) -> AsyncGenerator[AsyncSession, None]:
    """FastAPI dependency yielding a database session scoped to this request.

    Uses Depends(get_session) with an async generator, not a bare
    Depends(Database) or a manually-drained `async for ... : return`
    (both are documented, reproduced session-lifecycle bugs from
    earlier services in this platform -- see
    services/control-plane/mcp-registry/src/api's get_session docstring).
    """
    pool = request.app.state.postgres_pool
    async for session in pool.get_session():
        yield session


def get_minio_client(request: Request) -> MinIOClient:
    """FastAPI dependency retrieving the app-level MinIOClient."""
    return request.app.state.minio_client


# ---------------------------------------------------------------------------
# Upload
# ---------------------------------------------------------------------------


@router.post("", response_model=ArtifactResponse, status_code=status.HTTP_201_CREATED)
async def upload_artifact(
    file: UploadFile = File(...),
    agent_id: Optional[str] = Form(None),
    user_id: Optional[str] = Form(None),
    category: str = Form("general"),
    tags: str = Form("", description="Comma-separated tags"),
    description: Optional[str] = Form(None),
    db_session: AsyncSession = Depends(get_session),
    minio_client: MinIOClient = Depends(get_minio_client),
) -> ArtifactResponse:
    """Upload a file, storing its bytes in MinIO and registering a catalog entry.

    The file is read fully into memory to compute its MD5 checksum and
    size before upload; fine for typical artifacts, but callers with
    very large files should use the presigned-upload-URL flow instead
    (POST /artifacts/upload-url) so bytes never transit this service.
    """
    with tracer.start_as_current_span("upload_artifact"):
        content = await file.read()
        size_bytes = len(content)
        checksum = hashlib.md5(content).hexdigest()

        object_key = generate_object_key(file.filename or "unnamed", category=category, agent_id=agent_id)
        content_type = file.content_type or "application/octet-stream"

        await minio_client.upload_stream(object_key, content, content_type=content_type)

        catalog = ArtifactCatalog(db_session)
        parsed_tags = [t.strip() for t in tags.split(",") if t.strip()]

        try:
            artifact = await catalog.register(
                object_key=object_key,
                filename=file.filename or "unnamed",
                content_type=content_type,
                size_bytes=size_bytes,
                checksum_md5=checksum,
                agent_id=agent_id,
                user_id=user_id,
                category=category,
                tags=parsed_tags,
                extra_metadata={},
                description=description,
            )
        except ArtifactAlreadyExistsError:
            # Should be unreachable: generate_object_key includes a
            # random UUID segment, so a collision here would indicate a
            # UUID collision, not a real duplicate upload. Clean up the
            # orphaned MinIO object rather than leaving it dangling.
            await minio_client.delete_file(object_key)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Object key collision during upload; please retry",
            )

        logger.info("artifact_uploaded", artifact_id=artifact.id, size_bytes=size_bytes)
        return artifact


@router.post("/upload-url", response_model=PresignedUploadUrlResponse)
async def request_upload_url(
    body: RequestUploadUrlRequest,
    minio_client: MinIOClient = Depends(get_minio_client),
) -> PresignedUploadUrlResponse:
    """Get a presigned URL for uploading a new artifact directly to MinIO.

    The caller must upload to this URL, then call POST /artifacts/register
    with the returned object_key to create the catalog entry -- this
    endpoint only reserves an object key and a URL, it doesn't know
    whether the upload ever happens.
    """
    with tracer.start_as_current_span("request_upload_url"):
        object_key = generate_object_key(body.filename, category="general")
        url = await minio_client.presigned_upload_url(object_key, expires_seconds=body.expires_in_seconds)

        return PresignedUploadUrlResponse(url=url, object_key=object_key, expires_in_seconds=body.expires_in_seconds)


@router.post("/register", response_model=ArtifactResponse, status_code=status.HTTP_201_CREATED)
async def register_artifact(
    body: RegisterArtifactRequest,
    db_session: AsyncSession = Depends(get_session),
    minio_client: MinIOClient = Depends(get_minio_client),
) -> ArtifactResponse:
    """Register a catalog entry for an object already uploaded to MinIO via a presigned URL.

    Verifies the object actually exists in MinIO (and reads its real
    size from MinIO's own stat, not a client-supplied value) before
    creating the catalog entry, rather than trusting the caller's claim
    that the upload succeeded.
    """
    with tracer.start_as_current_span("register_artifact"):
        try:
            stat = await minio_client.stat_object(body.object_key)
        except Exception as e:  # noqa: BLE001 - minio.error.S3Error and friends
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Object not found in storage: {body.object_key} ({e})",
            ) from e

        catalog = ArtifactCatalog(db_session)
        try:
            artifact = await catalog.register(
                object_key=body.object_key,
                filename=body.filename,
                content_type=body.content_type,
                size_bytes=stat.size,
                checksum_md5=stat.etag,
                agent_id=body.agent_id,
                user_id=body.user_id,
                category=body.category,
                tags=body.tags,
                extra_metadata=body.extra_metadata,
                description=body.description,
            )
        except ArtifactAlreadyExistsError as e:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e)) from e

        logger.info("artifact_registered_from_presigned_upload", artifact_id=artifact.id)
        return artifact


# ---------------------------------------------------------------------------
# Download
# ---------------------------------------------------------------------------


@router.get("/{artifact_id}/download")
async def download_artifact(
    artifact_id: str,
    db_session: AsyncSession = Depends(get_session),
    minio_client: MinIOClient = Depends(get_minio_client),
) -> StreamingResponse:
    """Stream an artifact's content directly through this service.

    For most callers, a presigned download URL (GET
    /artifacts/{id}/download-url) is more efficient since it lets the
    client fetch directly from MinIO. This endpoint exists for callers
    that can't follow a redirect to a different host/require the
    content to come from this service's own domain.
    """
    with tracer.start_as_current_span("download_artifact"):
        catalog = ArtifactCatalog(db_session)
        artifact = await catalog.get(artifact_id)
        if artifact is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Artifact not found: {artifact_id}")

        content = await minio_client.download_stream(artifact.object_key)

        async def _stream() -> AsyncGenerator[bytes, None]:
            yield content

        return StreamingResponse(
            _stream(),
            media_type=artifact.content_type,
            headers={"Content-Disposition": f'attachment; filename="{artifact.filename}"'},
        )


@router.get("/{artifact_id}/download-url", response_model=PresignedDownloadUrlResponse)
async def get_download_url(
    artifact_id: str,
    expires_in_seconds: int = 3600,
    db_session: AsyncSession = Depends(get_session),
    minio_client: MinIOClient = Depends(get_minio_client),
) -> PresignedDownloadUrlResponse:
    """Get a presigned URL for downloading an artifact directly from MinIO."""
    with tracer.start_as_current_span("get_download_url"):
        catalog = ArtifactCatalog(db_session)
        artifact = await catalog.get(artifact_id)
        if artifact is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Artifact not found: {artifact_id}")

        url = await minio_client.presigned_download_url(artifact.object_key, expires_seconds=expires_in_seconds)
        return PresignedDownloadUrlResponse(url=url, expires_in_seconds=expires_in_seconds)


# ---------------------------------------------------------------------------
# Artifact management
# ---------------------------------------------------------------------------


@router.get("/{artifact_id}", response_model=ArtifactResponse)
async def get_artifact(artifact_id: str, db_session: AsyncSession = Depends(get_session)) -> ArtifactResponse:
    """Get an artifact's catalog entry (metadata) by ID."""
    with tracer.start_as_current_span("get_artifact"):
        catalog = ArtifactCatalog(db_session)
        artifact = await catalog.get(artifact_id)
        if artifact is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Artifact not found: {artifact_id}")
        return artifact


@router.get("", response_model=ListArtifactsResponse)
async def list_artifacts(
    query: Optional[str] = None,
    agent_id: Optional[str] = None,
    user_id: Optional[str] = None,
    category: Optional[str] = None,
    # `Optional[list[str]] = None` silently fails to parse repeated
    # ?tags=a&tags=b query params in this FastAPI version -- it always
    # returns None regardless of what's sent (confirmed by reproduction
    # with a minimal isolated FastAPI app). Query(default=None) parses
    # correctly while still distinguishing "no filter" (None) from an
    # explicit empty list.
    tags: Optional[list[str]] = Query(default=None),
    limit: int = 50,
    offset: int = 0,
    db_session: AsyncSession = Depends(get_session),
) -> ListArtifactsResponse:
    """Search/list artifacts by owner, category, tags, or free-text query."""
    with tracer.start_as_current_span("list_artifacts"):
        catalog = ArtifactCatalog(db_session)
        artifacts, total = await catalog.search(
            query=query,
            agent_id=agent_id,
            user_id=user_id,
            category=category,
            tags=tags,
            limit=limit,
            offset=offset,
        )
        return ListArtifactsResponse(total=total, limit=limit, offset=offset, artifacts=artifacts)


@router.patch("/{artifact_id}", response_model=ArtifactResponse)
async def update_artifact(
    artifact_id: str,
    body: UpdateArtifactRequest,
    db_session: AsyncSession = Depends(get_session),
) -> ArtifactResponse:
    """Update an artifact's catalog metadata (tags, description, category) -- not its content."""
    with tracer.start_as_current_span("update_artifact"):
        catalog = ArtifactCatalog(db_session)
        artifact = await catalog.update(artifact_id, body)
        if artifact is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Artifact not found: {artifact_id}")
        return artifact


@router.delete("/{artifact_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_artifact(
    artifact_id: str,
    db_session: AsyncSession = Depends(get_session),
    minio_client: MinIOClient = Depends(get_minio_client),
) -> None:
    """Delete an artifact: removes both its catalog entry and its MinIO object.

    Deletes the catalog entry first, then the MinIO object -- if the
    MinIO delete fails, the artifact is still gone from the catalog
    (won't show up in listings/search), which is the safer failure
    mode: an orphaned MinIO object costs storage space but a dangling
    catalog entry pointing at nothing would surface as broken downloads.
    """
    with tracer.start_as_current_span("delete_artifact"):
        catalog = ArtifactCatalog(db_session)
        deleted = await catalog.delete(artifact_id)
        if deleted is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Artifact not found: {artifact_id}")

        await minio_client.delete_file(deleted.object_key)


__all__ = ["router"]
