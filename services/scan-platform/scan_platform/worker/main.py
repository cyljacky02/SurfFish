from __future__ import annotations

import json
import os
import time

from ..bootstrap import build_default_container
from .processor import JobProcessor


def run_worker() -> None:
    container = build_default_container()
    processor = JobProcessor(container)
    worker_mode = os.getenv("SCAN_PLATFORM_WORKER_MODE", "standard").strip().lower()
    queue_url = (
        container.settings.hardened_scan_queue_url
        if worker_mode == "hardened"
        else container.settings.scan_queue_url
    )
    if not queue_url:
        raise RuntimeError("No SQS queue configured for the worker.")
    sqs = container.queue_publisher.sqs
    while True:
        response = sqs.receive_message(
            QueueUrl=queue_url,
            MaxNumberOfMessages=1,
            WaitTimeSeconds=20,
            VisibilityTimeout=120,
        )
        messages = response.get("Messages", [])
        if not messages:
            time.sleep(1)
            continue
        for message in messages:
            body = json.loads(message["Body"])
            try:
                processor.process_message(body)
            except Exception as exc:  # noqa: BLE001
                job_id = str(body.get("job_id", "") or "")
                if job_id:
                    try:
                        job = container.job_store.get_job(job_id)
                        container.job_store.mark_failed(
                            job_id,
                            error={
                                "type": exc.__class__.__name__,
                                "message": str(exc),
                            },
                            artifacts=job.get("artifacts") or {},
                        )
                    except Exception:
                        pass
                raise
            sqs.delete_message(QueueUrl=queue_url, ReceiptHandle=message["ReceiptHandle"])


if __name__ == "__main__":
    run_worker()
