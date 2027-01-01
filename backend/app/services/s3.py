"""S3 / Garage object storage helpers for presigned uploads and Nginx media-auth."""

import mimetypes
from typing import Any

import boto3
import botocore.auth
import botocore.awsrequest
import botocore.client
from botocore.credentials import Credentials

from app.core.config import Settings, get_settings


class S3StorageService:
    """Thin S3/Garage wrapper for presigned upload URLs and SigV4 media-auth headers."""

    def __init__(self, settings: Settings | None = None) -> None:
        self._settings = settings or get_settings()

    def build_client(self, *, override_domain: bool = False) -> Any:
        """Create a boto3 S3 client configured for Garage/S3."""
        endpoint = (
            self._settings.AWS_S3_DOMAIN_REPLACE
            if override_domain and self._settings.AWS_S3_DOMAIN_REPLACE
            else self._settings.AWS_S3_ENDPOINT_URL
        )
        return boto3.client(
            "s3",
            aws_access_key_id=self._settings.AWS_S3_ACCESS_KEY_ID,
            aws_secret_access_key=self._settings.AWS_S3_SECRET_ACCESS_KEY,
            endpoint_url=endpoint,
            config=botocore.client.Config(
                region_name=self._settings.AWS_S3_REGION_NAME,
                signature_version=self._settings.AWS_S3_SIGNATURE_VERSION,
                s3={"addressing_style": "path"},
            ),
        )

    def generate_presigned_upload_url(self, temporary_key: str) -> str:
        """Generate a presigned PUT URL for direct browser upload."""
        client = self.build_client(override_domain=True)
        return client.generate_presigned_url(
            ClientMethod="put_object",
            Params={
                "Bucket": self._settings.AWS_STORAGE_BUCKET_NAME,
                "Key": temporary_key,
                "ACL": "private",
            },
            ExpiresIn=self._settings.AWS_S3_UPLOAD_POLICY_EXPIRATION,
        )

    def generate_media_auth_headers(self, key: str) -> dict[str, str]:
        """Compute SigV4 `X-Amz-*` & `Authorization` headers for Nginx `auth_request`."""
        endpoint = (self._settings.AWS_S3_ENDPOINT_URL or "").rstrip("/")
        bucket = self._settings.AWS_STORAGE_BUCKET_NAME
        clean_key = key.lstrip("/")
        url = f"{endpoint}/{bucket}/{clean_key}"

        aws_req = botocore.awsrequest.AWSRequest(method="GET", url=url)
        creds = Credentials(
            access_key=self._settings.AWS_S3_ACCESS_KEY_ID,
            secret_key=self._settings.AWS_S3_SECRET_ACCESS_KEY,
        )
        signer = botocore.auth.S3SigV4Auth(
            creds,
            "s3",
            self._settings.AWS_S3_REGION_NAME,
        )
        signer.add_auth(aws_req)
        return {str(k): str(v) for k, v in aws_req.headers.items()}

    def finalize_uploaded_file(self, temporary_key: str, final_key: str) -> tuple[int, bytes]:
        """Copy uploaded object from tmp key to final key and return `(size_bytes, head_bytes)`."""
        client = self.build_client(override_domain=False)
        bucket = self._settings.AWS_STORAGE_BUCKET_NAME
        client.copy_object(
            Bucket=bucket,
            Key=final_key,
            CopySource={"Bucket": bucket, "Key": temporary_key},
        )
        head = client.head_object(Bucket=bucket, Key=final_key)
        size_bytes = int(head["ContentLength"])
        if size_bytes > 2048:
            obj = client.get_object(Bucket=bucket, Key=final_key, Range="bytes=0-2047")
        else:
            obj = client.get_object(Bucket=bucket, Key=final_key)
        head_bytes = obj["Body"].read()
        return size_bytes, head_bytes


def detect_file_mimetype(head_bytes: bytes, filename: str) -> str:
    """Detect MIME type from magic header signatures with extension fallback."""
    if head_bytes.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if head_bytes.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if len(head_bytes) >= 12 and head_bytes[:4] == b"RIFF" and head_bytes[8:12] == b"WEBP":
        return "image/webp"

    guessed, _ = mimetypes.guess_file_type(filename, strict=False)
    return guessed or "application/octet-stream"
