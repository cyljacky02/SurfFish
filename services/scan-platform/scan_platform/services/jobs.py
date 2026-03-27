from __future__ import annotations

import json
from typing import Any

from ..config import Settings
from ..helpers import json_dumps, utc_epoch_seconds, utc_now_iso
from ..types import QueueJobMessage


class JobStoreUnavailable(RuntimeError):
    """Raised when the jobs table is not configured."""


class QueueUnavailable(RuntimeError):
    """Raised when SQS queues are not configured."""


class DynamoJobStore:
    def __init__(self, *, session, settings: Settings):
        self.settings = settings
        self.table = None
        if settings.jobs_table_name:
            self.table = session.resource("dynamodb").Table(settings.jobs_table_name)

    def _ensure_table(self):
        if self.table is None:
            raise JobStoreUnavailable("SCAN_PLATFORM_JOBS_TABLE is not configured.")
        return self.table

    def create_job(
        self,
        *,
        job_id: str,
        job_type: str,
        requested_url: str,
        request_payload: dict[str, Any],
        artifacts: dict[str, Any] | None = None,
        ttl_seconds: int | None = None,
    ) -> dict[str, Any]:
        table = self._ensure_table()
        now = utc_now_iso()
        item = {
            "job_id": job_id,
            "job_type": job_type,
            "requested_url": requested_url,
            "status": "queued",
            "created_at": now,
            "updated_at": now,
            "ttl": utc_epoch_seconds() + (ttl_seconds if ttl_seconds is not None else self.settings.job_ttl_seconds),
            "request_json": json_dumps(request_payload),
            "artifacts_json": json_dumps(artifacts or {}),
            "result_json": "{}",
            "error_json": "{}",
            "worker_mode": "standard",
            "progress_phase": "queued",
        }
        table.put_item(Item=item)
        return self.get_job(job_id)

    def save_job(self, job: dict[str, Any]) -> dict[str, Any]:
        table = self._ensure_table()
        table.put_item(
            Item={
                "job_id": job["job_id"],
                "job_type": job["job_type"],
                "requested_url": job["requested_url"],
                "status": job["status"],
                "created_at": job["created_at"],
                "updated_at": job["updated_at"],
                "ttl": job["ttl"],
                "request_json": json_dumps(job.get("request_payload", {})),
                "artifacts_json": json_dumps(job.get("artifacts", {})),
                "result_json": json_dumps(job.get("result", {})),
                "error_json": json_dumps(job.get("error", {})),
                "worker_mode": job.get("worker_mode", "standard"),
                "progress_phase": job.get("progress_phase", "queued"),
            }
        )
        return self.get_job(job["job_id"])

    def get_job(self, job_id: str) -> dict[str, Any]:
        table = self._ensure_table()
        item = table.get_item(Key={"job_id": job_id}).get("Item")
        if not item:
            raise KeyError(f"Unknown job_id: {job_id}")
        return self._parse(item)

    def mark_phase(
        self,
        job_id: str,
        *,
        status: str,
        progress_phase: str,
        worker_mode: str | None = None,
        artifacts: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        job = self.get_job(job_id)
        job["status"] = status
        job["progress_phase"] = progress_phase
        job["updated_at"] = utc_now_iso()
        if worker_mode:
            job["worker_mode"] = worker_mode
        if artifacts is not None:
            job["artifacts"] = artifacts
        return self.save_job(job)

    def mark_completed(self, job_id: str, *, result: dict[str, Any], artifacts: dict[str, Any]) -> dict[str, Any]:
        job = self.get_job(job_id)
        job["status"] = "completed"
        job["progress_phase"] = "completed"
        job["updated_at"] = utc_now_iso()
        job["result"] = result
        job["artifacts"] = artifacts
        job["error"] = {}
        return self.save_job(job)

    def mark_failed(self, job_id: str, *, error: dict[str, Any], artifacts: dict[str, Any] | None = None) -> dict[str, Any]:
        job = self.get_job(job_id)
        job["status"] = "failed"
        job["progress_phase"] = "failed"
        job["updated_at"] = utc_now_iso()
        job["error"] = error
        if artifacts is not None:
            job["artifacts"] = artifacts
        return self.save_job(job)

    @staticmethod
    def _parse(item: dict[str, Any]) -> dict[str, Any]:
        return {
            "job_id": item["job_id"],
            "job_type": item["job_type"],
            "requested_url": item["requested_url"],
            "status": item["status"],
            "created_at": item["created_at"],
            "updated_at": item["updated_at"],
            "ttl": int(item["ttl"]),
            "request_payload": json.loads(item.get("request_json", "{}")),
            "artifacts": json.loads(item.get("artifacts_json", "{}")),
            "result": json.loads(item.get("result_json", "{}")),
            "error": json.loads(item.get("error_json", "{}")),
            "worker_mode": item.get("worker_mode", "standard"),
            "progress_phase": item.get("progress_phase", "queued"),
        }


class SqsQueuePublisher:
    def __init__(self, *, session, settings: Settings):
        self.settings = settings
        self.sqs = session.client("sqs")

    def enqueue_job(self, message: QueueJobMessage) -> None:
        queue_url = self.settings.hardened_scan_queue_url if message.hardened else self.settings.scan_queue_url
        if not queue_url:
            raise QueueUnavailable("SQS queue URL is not configured.")
        self.sqs.send_message(
            QueueUrl=queue_url,
            MessageBody=json.dumps(
                {
                    "job_id": message.job_id,
                    "job_type": message.job_type,
                    "hardened": message.hardened,
                }
            ),
        )
