"""API request/response schemas for the Artifact Service."""

from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, Field


class ArtifactResponse(BaseModel):
    """An artifact's catalog entry."""

    id: str
    object_key: str
    filename: str
    content_type: str
    size_bytes: int
    checksum_md5: Optional[str]
    agent_id: Optional[str]
    user_id: Optional[str]
    category: str
    tags: list[str]
    extra_metadata: dict[str, Any]
    description: Optional[str]
    created_at: datetime
    updated_at: datetime


class UpdateArtifactRequest(BaseModel):
    """Request to update an artifact's catalog metadata (not its content)."""

    tags: Optional[list[str]] = None
    extra_metadata: Optional[dict[str, Any]] = None
    description: Optional[str] = None
    category: Optional[str] = None


class ListArtifactsResponse(BaseModel):
    """Paginated artifact listing."""

    total: int
    limit: int
    offset: int
    artifacts: list[ArtifactResponse]


class PresignedDownloadUrlResponse(BaseModel):
    """A time-limited URL for downloading an artifact directly from MinIO."""

    url: str
    expires_in_seconds: int


class RequestUploadUrlRequest(BaseModel):
    """Request to obtain a presigned URL for uploading a new artifact directly to MinIO.

    Used for large-file / client-side-direct-upload flows where the
    caller uploads straight to MinIO without routing bytes through this
    service. The caller must register the artifact's catalog entry
    separately (POST /artifacts/register) after a successful upload,
    since this service has no way to know the upload succeeded or what
    the object's metadata should be until told.
    """

    filename: str = Field(..., description="Intended filename; used to derive the object key")
    content_type: str = Field(default="application/octet-stream")
    expires_in_seconds: int = Field(default=3600, ge=60, le=604800, description="URL validity, 1 min to 7 days")


class PresignedUploadUrlResponse(BaseModel):
    """A presigned URL for uploading directly to MinIO, plus the object key to register afterward."""

    url: str
    object_key: str
    expires_in_seconds: int


class RegisterArtifactRequest(BaseModel):
    """Request to register a catalog entry for an object already uploaded to MinIO.

    Used after a successful presigned-URL upload (see
    RequestUploadUrlRequest) to record the artifact's metadata; the
    service verifies the object actually exists in MinIO before
    creating the catalog entry, rather than trusting the caller's claim.
    """

    object_key: str = Field(..., description="The object key returned by the presigned upload URL request")
    filename: str
    content_type: str = Field(default="application/octet-stream")
    agent_id: Optional[str] = None
    user_id: Optional[str] = None
    category: str = Field(default="general")
    tags: list[str] = Field(default_factory=list)
    extra_metadata: dict[str, Any] = Field(default_factory=dict)
    description: Optional[str] = None


__all__ = [
    "ArtifactResponse",
    "UpdateArtifactRequest",
    "ListArtifactsResponse",
    "PresignedDownloadUrlResponse",
    "RequestUploadUrlRequest",
    "PresignedUploadUrlResponse",
    "RegisterArtifactRequest",
]
