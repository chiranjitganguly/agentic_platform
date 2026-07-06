"""MinIO S3-compatible object storage client.

The `minio` package has no async variant -- every method is a blocking
synchronous call (confirmed via `inspect.iscoroutinefunction` returning
False for all of them). Wrapping those calls in `async def` without
actually offloading them, as an earlier version of this client did,
declares the methods async without making them non-blocking: the
underlying urllib3 socket I/O still runs synchronously on the event
loop thread. Per CLAUDE.md's async-first mandate, every method here
runs the actual SDK call via `asyncio.to_thread`, which hands it off to
a worker thread so the event loop stays free for other coroutines
during uploads/downloads.
"""

import asyncio
import io
from datetime import timedelta
from typing import BinaryIO, Optional

from minio import Minio
from minio.datatypes import Object
from minio.deleteobjects import DeleteObject
from minio.error import S3Error

from platform_sdk.config import Settings
from platform_sdk.logging import get_logger

logger = get_logger(__name__)


class MinIOClient:
    """MinIO S3-compatible storage client wrapper."""

    def __init__(self, settings: Settings):
        """Initialize MinIO client.

        Args:
            settings: Platform settings
        """
        self.settings = settings
        self.client = Minio(
            settings.minio_endpoint,
            access_key=settings.minio_access_key,
            secret_key=settings.minio_secret_key,
            secure=settings.minio_secure,
        )
        self.bucket = settings.minio_bucket

    async def initialize(self) -> None:
        """Ensure the configured bucket exists, creating it if not."""
        try:
            exists = await asyncio.to_thread(self.client.bucket_exists, self.bucket)
            if not exists:
                await asyncio.to_thread(self.client.make_bucket, self.bucket)
                logger.info("MinIO bucket created", bucket=self.bucket)
            else:
                logger.info("MinIO bucket already exists", bucket=self.bucket)
        except S3Error as e:
            logger.error("MinIO initialization failed", error=str(e))
            raise

    async def upload_file(
        self,
        object_name: str,
        file_path: str,
        content_type: str = "application/octet-stream",
        metadata: Optional[dict[str, str]] = None,
    ) -> None:
        """Upload a file from a local path to MinIO.

        Args:
            object_name: Name of object in bucket
            file_path: Path to file to upload
            content_type: MIME type of file
            metadata: Optional user metadata (stored as x-amz-meta-* headers)
        """
        try:
            await asyncio.to_thread(
                self.client.fput_object,
                self.bucket,
                object_name,
                file_path,
                content_type=content_type,
                metadata=metadata,
            )
            logger.info("File uploaded to MinIO", object_name=object_name)
        except S3Error as e:
            logger.error("MinIO upload failed", error=str(e))
            raise

    async def upload_stream(
        self,
        object_name: str,
        data: bytes,
        content_type: str = "application/octet-stream",
        metadata: Optional[dict[str, str]] = None,
    ) -> None:
        """Upload in-memory bytes to MinIO.

        Args:
            object_name: Name of object in bucket
            data: Raw bytes to upload
            content_type: MIME type of the content
            metadata: Optional user metadata (stored as x-amz-meta-* headers)
        """
        try:
            await asyncio.to_thread(
                self.client.put_object,
                self.bucket,
                object_name,
                io.BytesIO(data),
                length=len(data),
                content_type=content_type,
                metadata=metadata,
            )
            logger.info("Stream uploaded to MinIO", object_name=object_name, size=len(data))
        except S3Error as e:
            logger.error("MinIO stream upload failed", error=str(e))
            raise

    async def download_file(self, object_name: str, file_path: str) -> None:
        """Download an object from MinIO to a local file path.

        Args:
            object_name: Name of object in bucket
            file_path: Path to save downloaded file
        """
        try:
            await asyncio.to_thread(self.client.fget_object, self.bucket, object_name, file_path)
            logger.info("File downloaded from MinIO", object_name=object_name)
        except S3Error as e:
            logger.error("MinIO download failed", error=str(e))
            raise

    async def download_stream(self, object_name: str) -> bytes:
        """Download an object from MinIO into memory.

        Args:
            object_name: Name of object in bucket

        Returns:
            The object's full content as bytes

        Note:
            Loads the entire object into memory; fine for artifacts of
            reasonable size, not appropriate for very large objects
            (use download_file or a presigned URL for those instead).
        """

        def _read() -> bytes:
            response = self.client.get_object(self.bucket, object_name)
            try:
                return response.read()
            finally:
                response.close()
                response.release_conn()

        try:
            data = await asyncio.to_thread(_read)
            logger.info("Stream downloaded from MinIO", object_name=object_name, size=len(data))
            return data
        except S3Error as e:
            logger.error("MinIO stream download failed", error=str(e))
            raise

    async def delete_file(self, object_name: str) -> None:
        """Delete an object from MinIO.

        Args:
            object_name: Name of object to delete
        """
        try:
            await asyncio.to_thread(self.client.remove_object, self.bucket, object_name)
            logger.info("File deleted from MinIO", object_name=object_name)
        except S3Error as e:
            logger.error("MinIO delete failed", error=str(e))
            raise

    async def delete_files(self, object_names: list[str]) -> None:
        """Delete multiple objects from MinIO in a single batch request.

        Args:
            object_names: Names of objects to delete
        """
        try:
            delete_objects = (DeleteObject(name) for name in object_names)
            errors = await asyncio.to_thread(
                lambda: list(self.client.remove_objects(self.bucket, delete_objects))
            )
            if errors:
                for error in errors:
                    logger.error("MinIO batch delete error", error=str(error))
                raise S3Error(
                    code="BatchDeleteError",
                    message=f"{len(errors)} object(s) failed to delete",
                    resource=self.bucket,
                    request_id="",
                    host_id="",
                    response=None,
                )
            logger.info("Files deleted from MinIO", count=len(object_names))
        except S3Error as e:
            logger.error("MinIO batch delete failed", error=str(e))
            raise

    async def list_objects(self, prefix: str = "", recursive: bool = True) -> list[str]:
        """List object names in the bucket.

        Args:
            prefix: Optional prefix to filter objects
            recursive: Whether to list recursively into "directories" (prefix-delimited names)

        Returns:
            List of object names
        """
        try:
            objects = await asyncio.to_thread(
                lambda: list(self.client.list_objects(self.bucket, prefix=prefix, recursive=recursive))
            )
            return [obj.object_name for obj in objects]
        except S3Error as e:
            logger.error("MinIO list failed", error=str(e))
            raise

    async def stat_object(self, object_name: str) -> Object:
        """Get an object's metadata (size, content-type, last-modified, user metadata) without downloading it.

        Args:
            object_name: Name of object in bucket

        Returns:
            minio.datatypes.Object with the object's stat info

        Raises:
            S3Error: If the object doesn't exist (error code "NoSuchKey")
        """
        try:
            return await asyncio.to_thread(self.client.stat_object, self.bucket, object_name)
        except S3Error as e:
            logger.error("MinIO stat failed", object_name=object_name, error=str(e))
            raise

    async def object_exists(self, object_name: str) -> bool:
        """Check whether an object exists.

        Args:
            object_name: Name of object in bucket

        Returns:
            True if the object exists, False otherwise
        """
        try:
            await self.stat_object(object_name)
            return True
        except S3Error as e:
            if e.code == "NoSuchKey":
                return False
            raise

    async def presigned_download_url(self, object_name: str, expires_seconds: int = 3600) -> str:
        """Generate a presigned URL for downloading an object directly from MinIO.

        Args:
            object_name: Name of object in bucket
            expires_seconds: How long the URL remains valid

        Returns:
            A presigned GET URL
        """
        try:
            return await asyncio.to_thread(
                self.client.presigned_get_object,
                self.bucket,
                object_name,
                expires=timedelta(seconds=expires_seconds),
            )
        except S3Error as e:
            logger.error("MinIO presigned download URL generation failed", error=str(e))
            raise

    async def presigned_upload_url(self, object_name: str, expires_seconds: int = 3600) -> str:
        """Generate a presigned URL a client can use to upload an object directly to MinIO.

        Args:
            object_name: Name of object in bucket
            expires_seconds: How long the URL remains valid

        Returns:
            A presigned PUT URL
        """
        try:
            return await asyncio.to_thread(
                self.client.presigned_put_object,
                self.bucket,
                object_name,
                expires=timedelta(seconds=expires_seconds),
            )
        except S3Error as e:
            logger.error("MinIO presigned upload URL generation failed", error=str(e))
            raise

    async def health_check(self) -> bool:
        """Check MinIO connectivity.

        Returns:
            True if MinIO is accessible, False otherwise
        """
        try:
            await asyncio.to_thread(self.client.bucket_exists, self.bucket)
            return True
        except S3Error as e:
            logger.error("MinIO health check failed", error=str(e))
            return False


__all__ = ["MinIOClient"]
