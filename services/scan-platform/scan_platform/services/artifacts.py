from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from ..config import Settings
from ..helpers import json_dumps, safe_extension


class ArtifactStoreUnavailable(RuntimeError):
    """Raised when artifact storage is not configured."""


class S3ArtifactStore:
    def __init__(self, *, session, settings: Settings):
        self.settings = settings
        self.s3 = session.client("s3")

    def _bucket(self) -> str:
        if not self.settings.artifacts_bucket:
            raise ArtifactStoreUnavailable("SCAN_PLATFORM_ARTIFACTS_BUCKET is not configured.")
        return self.settings.artifacts_bucket

    def job_key(self, job_id: str, name: str, *, prefix: str | None = None) -> str:
        base_prefix = (prefix or self.settings.jobs_prefix).strip().strip("/")
        return f"{base_prefix}/{job_id}/{name.lstrip('/')}"

    def presign_upload(self, *, filename: str, content_type: str) -> dict[str, Any]:
        bucket = self._bucket()
        today = datetime.now(UTC)
        object_key = (
            f"{self.settings.uploads_prefix}/{today:%Y/%m/%d}/"
            f"{uuid.uuid4().hex}{safe_extension(filename, content_type)}"
        )
        upload_url = self.s3.generate_presigned_url(
            ClientMethod="put_object",
            Params={
                "Bucket": bucket,
                "Key": object_key,
                "ContentType": content_type,
            },
            ExpiresIn=self.settings.presign_expiration_seconds,
        )
        return {
            "bucket": bucket,
            "key": object_key,
            "upload_method": "PUT",
            "upload_url": upload_url,
            "required_headers": {"Content-Type": content_type},
            "expires_in": self.settings.presign_expiration_seconds,
            "max_upload_bytes": self.settings.max_upload_bytes,
        }

    def put_bytes(self, key: str, body: bytes, *, content_type: str) -> None:
        self.s3.put_object(Bucket=self._bucket(), Key=key, Body=body, ContentType=content_type)

    def put_text(self, key: str, body: str, *, content_type: str = "text/plain; charset=utf-8") -> None:
        self.put_bytes(key, body.encode("utf-8"), content_type=content_type)

    def put_json(self, key: str, payload: dict[str, Any]) -> None:
        self.put_text(key, json_dumps(payload), content_type="application/json; charset=utf-8")

    def get_text(self, key: str) -> str:
        response = self.s3.get_object(Bucket=self._bucket(), Key=key)
        return response["Body"].read().decode("utf-8", errors="ignore")

    def get_bytes(self, key: str) -> bytes:
        response = self.s3.get_object(Bucket=self._bucket(), Key=key)
        return response["Body"].read()

    def delete(self, key: str) -> None:
        self.s3.delete_object(Bucket=self._bucket(), Key=key)
