from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from scan_platform.worker.processor import JobProcessor


class FakeArtifactStore:
    def __init__(self):
        self.objects: dict[str, bytes] = {}

    def job_key(self, job_id: str, name: str, *, prefix: str | None = None) -> str:
        return f"{(prefix or 'jobs').strip('/')}/{job_id}/{name}"

    def put_text(self, key: str, body: str, *, content_type: str) -> None:
        self.objects[key] = body.encode("utf-8")

    def put_bytes(self, key: str, body: bytes, *, content_type: str) -> None:
        self.objects[key] = body

    def put_json(self, key: str, payload: dict[str, Any]) -> None:
        import json

        self.objects[key] = json.dumps(payload).encode("utf-8")

    def get_text(self, key: str) -> str:
        return self.objects[key].decode("utf-8")


@dataclass
class FakeJobStore:
    jobs: dict[str, dict[str, Any]]

    def get_job(self, job_id: str) -> dict[str, Any]:
        return self.jobs[job_id]

    def mark_phase(self, job_id: str, *, status: str, progress_phase: str, worker_mode: str | None = None, artifacts: dict[str, Any] | None = None) -> dict[str, Any]:
        job = self.jobs[job_id]
        job["status"] = status
        job["progress_phase"] = progress_phase
        if worker_mode:
            job["worker_mode"] = worker_mode
        if artifacts is not None:
            job["artifacts"] = artifacts
        return job

    def mark_completed(self, job_id: str, *, result: dict[str, Any], artifacts: dict[str, Any]) -> dict[str, Any]:
        job = self.jobs[job_id]
        job["status"] = "completed"
        job["result"] = result
        job["artifacts"] = artifacts
        return job


@dataclass
class FakeQueuePublisher:
    messages: list[dict[str, Any]] = field(default_factory=list)

    def enqueue_job(self, message) -> None:
        self.messages.append({"job_id": message.job_id, "job_type": message.job_type, "hardened": message.hardened})


class FakeDomScorer:
    def score_html(self, *, html: str, source_url: str) -> dict[str, Any]:
        return {
            "prediction": "phishing" if "login" in html else "benign",
            "risk_level": "HIGH" if "login" in html else "LOW",
            "phishing_score": 0.95 if "login" in html else 0.1,
            "reconstruction_error": 0.9,
            "threshold": 0.64,
            "threshold_benign_score": 0.1,
            "classifier_benign_score": 0.2,
            "fused_benign_score": 0.15,
            "error_only_prediction": "phishing",
            "is_phishing": "login" in html,
        }


class FakeBlacklistLookup:
    def __init__(self, *, found: bool):
        self.found = found

    def lookup(self, url: str) -> dict[str, Any]:
        return {"found": self.found, "matches": [{"url": url}] if self.found else []}


class FakeVisualAnalyzer:
    def analyze(self, *, url: str, screenshot_s3_key: str, force_refresh: bool = False) -> dict[str, Any] | None:
        return {"is_phishing": True, "risk_level": "high", "summary": f"visual {url}", "key": screenshot_s3_key}


class FakeEmailAnalyzer:
    def __init__(self, *, fail: bool = False):
        self.fail = fail

    def analyze(self, **kwargs) -> dict[str, Any] | None:
        if self.fail:
            raise RuntimeError("email analyzer unavailable")
        return {
            "is_phishing": True,
            "risk_level": "high",
            "confidence": 0.88,
            "summary": "Highly suspicious email",
            "signals": [{"title": "Urgency", "detail": "Requests immediate action"}],
            "action": "Do not click links.",
        }


class FakeBrowserCollector:
    def __init__(self, *, challenge_first: bool = False):
        self.challenge_first = challenge_first

    def collect(self, *, url: str, hardened: bool = False):
        if self.challenge_first and not hardened:
            return type(
                "Result",
                (),
                {
                    "requested_url": url,
                    "final_url": url,
                    "html": "<html><body>challenge</body></html>",
                    "status_code": 403,
                    "content_type": "text/html",
                    "screenshot_bytes": b"png",
                    "screenshot_content_type": "image/png",
                    "collection_status": "challenge",
                    "collection_reason": "challenge",
                    "network_summary": {"request_total": 1},
                    "network_events": [],
                    "timings": {"elapsed_ms": 100},
                    "trace_bytes": None,
                },
            )()
        return type(
            "Result",
            (),
            {
                "requested_url": url,
                "final_url": f"{url}/landing",
                "html": "<html><body>login now</body></html>",
                "status_code": 200,
                "content_type": "text/html",
                "screenshot_bytes": b"png",
                "screenshot_content_type": "image/png",
                "collection_status": "success",
                "collection_reason": "none",
                "network_summary": {"request_total": 4},
                "network_events": [{"event": "request"}],
                "timings": {"elapsed_ms": 100},
                "trace_bytes": b"zip",
            },
        )()


def test_extension_full_scan_processor_aggregates_result() -> None:
    artifacts = FakeArtifactStore()
    job_id = "job-1"
    submitted_key = artifacts.job_key(job_id, "submitted/dom.html")
    artifacts.put_text(submitted_key, "<html><body>login</body></html>", content_type="text/html")
    jobs = FakeJobStore(
        {
            job_id: {
                "job_id": job_id,
                "job_type": "extension_full_scan",
                "requested_url": "https://example.com",
                "request_payload": {"source_url": "https://example.com", "screenshot_s3_key": "uploads/img.png"},
                "artifacts": {"submitted_html_key": submitted_key, "screenshot_key": "uploads/img.png"},
                "status": "queued",
            }
        }
    )
    container = type(
        "Container",
        (),
        {
            "artifact_store": artifacts,
            "job_store": jobs,
            "dom_scorer": FakeDomScorer(),
            "blacklist_lookup": FakeBlacklistLookup(found=False),
            "visual_analyzer": FakeVisualAnalyzer(),
            "email_analyzer": FakeEmailAnalyzer(),
            "browser_collector": FakeBrowserCollector(),
            "queue_publisher": FakeQueuePublisher(),
        },
    )()

    result = JobProcessor(container).process_message({"job_id": job_id, "job_type": "extension_full_scan"})
    assert result["status"] == "completed"
    assert result["result"]["is_phishing"] is True
    assert "manifest_key" in result["artifacts"]


def test_url_scan_challenge_escalates_to_hardened_queue() -> None:
    job_id = "job-2"
    artifacts = FakeArtifactStore()
    jobs = FakeJobStore(
        {
            job_id: {
                "job_id": job_id,
                "job_type": "url_scan",
                "requested_url": "https://blocked.example",
                "request_payload": {"url": "https://blocked.example"},
                "artifacts": {},
                "status": "queued",
            }
        }
    )
    queue = FakeQueuePublisher()
    container = type(
        "Container",
        (),
        {
            "artifact_store": artifacts,
            "job_store": jobs,
            "dom_scorer": FakeDomScorer(),
            "blacklist_lookup": FakeBlacklistLookup(found=False),
            "visual_analyzer": FakeVisualAnalyzer(),
            "email_analyzer": FakeEmailAnalyzer(),
            "browser_collector": FakeBrowserCollector(challenge_first=True),
            "queue_publisher": queue,
            "settings": type("Settings", (), {"email_jobs_prefix": "jobs-email"})(),
        },
    )()

    result = JobProcessor(container).process_message({"job_id": job_id, "job_type": "url_scan"})
    assert result["status"] == "escalated_hardened"
    assert queue.messages[0]["hardened"] is True


def test_extension_email_check_processor_aggregates_result() -> None:
    artifacts = FakeArtifactStore()
    job_id = "job-email-1"
    request_key = artifacts.job_key(job_id, "submitted/request.json", prefix="jobs-email")
    artifacts.put_json(
        request_key,
        {
            "provider": "gmail",
            "page_url": "https://mail.google.com/mail/u/0/#inbox/123",
            "sender_name": "Scam Team",
            "sender_email": "alert@example.test",
            "subject": "Reset your password",
            "body_text": "Click now",
            "links": [{"text": "Reset", "href": "https://phish.example/reset"}],
            "attachments": ["invoice.pdf"],
            "warnings": ["Gmail warned about this sender"],
            "page_context": {"provider": "gmail"},
            "screenshot_content_type": "image/jpeg",
        },
    )
    jobs = FakeJobStore(
        {
            job_id: {
                "job_id": job_id,
                "job_type": "extension_email_check",
                "requested_url": "https://mail.google.com/mail/u/0/#inbox/123",
                "request_payload": {"page_url": "https://mail.google.com/mail/u/0/#inbox/123"},
                "artifacts": {
                    "request_json_key": request_key,
                    "screenshot_key": "jobs-email/job-email-1/submitted/message-screenshot.jpg",
                },
                "status": "queued",
            }
        }
    )
    container = type(
        "Container",
        (),
        {
            "artifact_store": artifacts,
            "job_store": jobs,
            "dom_scorer": FakeDomScorer(),
            "blacklist_lookup": FakeBlacklistLookup(found=False),
            "visual_analyzer": FakeVisualAnalyzer(),
            "email_analyzer": FakeEmailAnalyzer(),
            "browser_collector": FakeBrowserCollector(),
            "queue_publisher": FakeQueuePublisher(),
            "settings": type("Settings", (), {"email_jobs_prefix": "jobs-email"})(),
        },
    )()

    result = JobProcessor(container).process_message({"job_id": job_id, "job_type": "extension_email_check"})
    assert result["status"] == "completed"
    assert result["result"]["is_phishing"] is True
    assert result["result"]["verdict_sources"]["email_analysis"] is True
    assert result["artifacts"]["manifest_key"].startswith("jobs-email/")


def test_extension_email_check_processor_records_analysis_error() -> None:
    artifacts = FakeArtifactStore()
    job_id = "job-email-2"
    request_key = artifacts.job_key(job_id, "submitted/request.json", prefix="jobs-email")
    artifacts.put_json(
        request_key,
        {
            "provider": "gmail",
            "page_url": "https://mail.google.com/mail/u/0/#inbox/456",
            "subject": "Alert",
            "body_text": "Read this now",
        },
    )
    jobs = FakeJobStore(
        {
            job_id: {
                "job_id": job_id,
                "job_type": "extension_email_check",
                "requested_url": "https://mail.google.com/mail/u/0/#inbox/456",
                "request_payload": {"page_url": "https://mail.google.com/mail/u/0/#inbox/456"},
                "artifacts": {
                    "request_json_key": request_key,
                },
                "status": "queued",
            }
        }
    )
    container = type(
        "Container",
        (),
        {
            "artifact_store": artifacts,
            "job_store": jobs,
            "dom_scorer": FakeDomScorer(),
            "blacklist_lookup": FakeBlacklistLookup(found=False),
            "visual_analyzer": FakeVisualAnalyzer(),
            "email_analyzer": FakeEmailAnalyzer(fail=True),
            "browser_collector": FakeBrowserCollector(),
            "queue_publisher": FakeQueuePublisher(),
            "settings": type("Settings", (), {"email_jobs_prefix": "jobs-email"})(),
        },
    )()

    result = JobProcessor(container).process_message({"job_id": job_id, "job_type": "extension_email_check"})
    assert result["status"] == "completed"
    assert result["result"]["email_analysis"] is None
    assert result["result"]["email_analysis_error"]["message"] == "email analyzer unavailable"
