"""MinIO S3-compatible object storage client."""

from typing import Optional

from minio import Minio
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
        """Initialize MinIO bucket."""
        try:
            # Check if bucket exists, create if not
            if not self.client.bucket_exists(self.bucket):
                self.client.make_bucket(self.bucket)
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
    ) -> None:
        """Upload file to MinIO.

        Args:
            object_name: Name of object in bucket
            file_path: Path to file to upload
            content_type: MIME type of file
        """
        try:
            self.client.fput_object(
                self.bucket,
                object_name,
                file_path,
                content_type=content_type,
            )
            logger.info("File uploaded to MinIO", object_name=object_name)
        except S3Error as e:
            logger.error("MinIO upload failed", error=str(e))
            raise

    async def download_file(self, object_name: str, file_path: str) -> None:
        """Download file from MinIO.

        Args:
            object_name: Name of object in bucket
            file_path: Path to save downloaded file
        """
        try:
            self.client.fget_object(self.bucket, object_name, file_path)
            logger.info("File downloaded from MinIO", object_name=object_name)
        except S3Error as e:
            logger.error("MinIO download failed", error=str(e))
            raise

    async def delete_file(self, object_name: str) -> None:
        """Delete file from MinIO.

        Args:
            object_name: Name of object to delete
        """
        try:
            self.client.remove_object(self.bucket, object_name)
            logger.info("File deleted from MinIO", object_name=object_name)
        except S3Error as e:
            logger.error("MinIO delete failed", error=str(e))
            raise

    async def list_objects(self, prefix: str = "") -> list[str]:
        """List objects in bucket.

        Args:
            prefix: Optional prefix to filter objects

        Returns:
            List of object names
        """
        try:
            objects = self.client.list_objects(self.bucket, prefix=prefix)
            return [obj.object_name for obj in objects]
        except S3Error as e:
            logger.error("MinIO list failed", error=str(e))
            raise

    async def health_check(self) -> bool:
        """Check MinIO connectivity.

        Returns:
            True if MinIO is accessible, False otherwise
        """
        try:
            self.client.bucket_exists(self.bucket)
            return True
        except S3Error as e:
            logger.error("MinIO health check failed", error=str(e))
            return False
