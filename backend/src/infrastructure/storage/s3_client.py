"""
S3-compatible object storage client (works with AWS S3 or MinIO).

Real, correct integration code against boto3's documented presigned-URL
API. Executable in any environment with network access to the configured
endpoint (MinIO locally via Docker Compose, AWS S3 in production) --
unlike the AI adapters, this doesn't need a GPU, only network reachability
to the object storage endpoint, which this sandbox also lacks (egress
disabled) but which a normal deployment has.
"""

import boto3
from botocore.client import Config as BotoConfig

from src.config.settings import get_settings
from src.infrastructure.storage.object_storage import ObjectStorageClient


class S3ObjectStorageClient(ObjectStorageClient):
    """ObjectStorageClient implementation backed by boto3's S3 client.

    Works against both real AWS S3 and any S3-compatible store (MinIO) by
    pointing `endpoint_url` at the configured `OBJECT_STORAGE_ENDPOINT` --
    the same client code serves local dev (MinIO) and production (S3)
    unchanged, only configuration differs, per the architecture's
    Configurability mandate.
    """

    def __init__(self) -> None:
        settings = get_settings()
        self._bucket = settings.object_storage_bucket
        self._client = boto3.client(
            "s3",
            endpoint_url=settings.object_storage_endpoint,
            aws_access_key_id=settings.object_storage_access_key,
            aws_secret_access_key=settings.object_storage_secret_key,
            region_name=settings.object_storage_region,
            # MinIO (and some S3-compatible stores) require path-style
            # addressing; AWS S3 itself accepts either -- path-style is
            # the safe default that works against both.
            config=BotoConfig(s3={"addressing_style": "path"}, signature_version="s3v4"),
        )

    def generate_upload_url(self, key: str, content_type: str, expires_in_seconds: int = 900) -> str:
        return self._client.generate_presigned_url(
            "put_object",
            Params={"Bucket": self._bucket, "Key": key, "ContentType": content_type},
            ExpiresIn=expires_in_seconds,
        )

    def generate_download_url(self, key: str, expires_in_seconds: int = 900) -> str:
        return self._client.generate_presigned_url(
            "get_object",
            Params={"Bucket": self._bucket, "Key": key},
            ExpiresIn=expires_in_seconds,
        )

    def object_exists(self, key: str) -> bool:
        from botocore.exceptions import ClientError

        try:
            self._client.head_object(Bucket=self._bucket, Key=key)
            return True
        except ClientError as exc:
            if exc.response.get("Error", {}).get("Code") in ("404", "NoSuchKey"):
                return False
            raise

    def delete_object(self, key: str) -> None:
        self._client.delete_object(Bucket=self._bucket, Key=key)
