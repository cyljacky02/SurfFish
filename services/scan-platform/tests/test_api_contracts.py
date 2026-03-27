from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Any

from fastapi.testclient import TestClient

from scan_platform.api.main import create_app

API_HEADERS = {"X-API-Key": os.environ["SCAN_PLATFORM_API_KEY"]}


class FakeBlacklistLookup:
    def __init__(self, *, found: bool):
        self.found = found

    def lookup(self, url: str) -> dict[str, Any]:
        return {"enabled": True, "found": self.found, "matches": [{"url": url}] if self.found else []}


class FakeDomScorer:
    def __init__(self, *, is_phishing: bool):
        self.is_phishing = is_phishing

    def score_html(self, *, html: str, source_url: str) -> dict[str, Any]:
        return self._result()

    def score_features(
        self,
        *,
        node_feature: list[list[float]],
        edge_index: list[list[int]],
        domain: list[list[float]],
        len_domain: int,
    ) -> dict[str, Any]:
        assert node_feature
        assert edge_index
        assert domain
        assert len_domain > 0
        return self._result()

    def _result(self) -> dict[str, Any]:
        return {
            "prediction": "phishing" if self.is_phishing else "benign",
            "risk_level": "HIGH" if self.is_phishing else "LOW",
            "phishing_score": 0.82 if self.is_phishing else 0.12,
            "reconstruction_error": 0.8,
            "threshold": 0.64,
            "threshold_benign_score": 0.1,
            "classifier_benign_score": 0.2,
            "fused_benign_score": 0.18,
            "error_only_prediction": "phishing" if self.is_phishing else "benign",
            "is_phishing": self.is_phishing,
        }


@dataclass
class FakeArtifactStore:
    objects: dict[str, bytes] = field(default_factory=dict)

    def presign_upload(self, *, filename: str, content_type: str) -> dict[str, Any]:
        return {"key": f"uploads/{filename}", "upload_url": "https://example.test/upload"}

    def job_key(self, job_id: str, name: str, *, prefix: str | None = None) -> str:
        return f"{(prefix or 'jobs').strip('/')}/{job_id}/{name}"

    def put_text(self, key: str, body: str, *, content_type: str) -> None:
        self.objects[key] = body.encode("utf-8")

    def put_bytes(self, key: str, body: bytes, *, content_type: str) -> None:
        self.objects[key] = body

    def put_json(self, key: str, payload: dict[str, Any]) -> None:
        import json

        self.objects[key] = json.dumps(payload).encode("utf-8")

    def get_bytes(self, key: str) -> bytes:
        return self.objects[key]


@dataclass
class FakeJobStore:
    jobs: dict[str, dict[str, Any]] = field(default_factory=dict)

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
        job = {
            "job_id": job_id,
            "job_type": job_type,
            "requested_url": requested_url,
            "status": "queued",
            "created_at": "2026-03-26T00:00:00Z",
            "updated_at": "2026-03-26T00:00:00Z",
            "artifacts": artifacts or {},
            "request_payload": request_payload,
            "result": {},
            "error": {},
            "ttl_seconds": ttl_seconds,
        }
        self.jobs[job_id] = job
        return job

    def get_job(self, job_id: str) -> dict[str, Any]:
        if job_id not in self.jobs:
            raise KeyError(job_id)
        return self.jobs[job_id]


@dataclass
class FakeQueuePublisher:
    messages: list[dict[str, Any]] = field(default_factory=list)

    def enqueue_job(self, message) -> None:
        self.messages.append({"job_id": message.job_id, "job_type": message.job_type, "hardened": message.hardened})


@dataclass
class FakeFeedbackStore:
    items: list[dict[str, Any]] = field(default_factory=list)

    def create_feedback(self, record: dict[str, Any]) -> dict[str, Any]:
        record = {**record, "feedback_id": f"fb-{len(self.items) + 1}", "created_at": "2026-03-26T00:00:00Z"}
        self.items.append(record)
        return record

    def list_feedback(self, *, limit: int = 50) -> list[dict[str, Any]]:
        return list(reversed(self.items))[:limit]

    def get_feedback(self, feedback_id: str) -> dict[str, Any] | None:
        for item in self.items:
            if item["feedback_id"] == feedback_id:
                return item
        return None


class FakeVisualAnalyzer:
    def analyze(self, *, url: str, screenshot_s3_key: str, force_refresh: bool = False) -> dict[str, Any] | None:
        return {"is_phishing": True, "risk_level": "high", "summary": f"Analyzed {url}", "key": screenshot_s3_key}


class FakeEmailAnalyzer:
    def analyze(self, **kwargs) -> dict[str, Any] | None:  # pragma: no cover
        return {"risk_level": "high", "is_phishing": True}


class FakeBrowserCollector:
    def collect(self, *, url: str, hardened: bool = False):  # pragma: no cover
        raise AssertionError("Browser collector should not be called in API contract tests.")


def build_client(*, blacklist_found: bool, specularnet_flagged: bool) -> tuple[TestClient, FakeQueuePublisher, FakeArtifactStore, FakeJobStore]:
    artifact_store = FakeArtifactStore()
    job_store = FakeJobStore()
    queue = FakeQueuePublisher()
    container = type(
        "Container",
        (),
        {
            "settings": type(
                "Settings",
                (),
                {
                    "aws_region": "us-west-2",
                    "artifacts_bucket": "scan-artifacts",
                    "jobs_table_name": "scan-jobs",
                    "blacklist_lookup_table_name": "lookup",
                    "email_jobs_prefix": "jobs-email",
                    "email_job_ttl_seconds": 86400,
                },
            )(),
            "artifact_store": artifact_store,
            "blacklist_lookup": FakeBlacklistLookup(found=blacklist_found),
            "dom_scorer": FakeDomScorer(is_phishing=specularnet_flagged),
            "job_store": job_store,
            "queue_publisher": queue,
            "feedback_store": FakeFeedbackStore(),
            "visual_analyzer": FakeVisualAnalyzer(),
            "email_analyzer": FakeEmailAnalyzer(),
            "browser_collector": FakeBrowserCollector(),
        },
    )()
    return TestClient(create_app(container=container)), queue, artifact_store, job_store


def test_sync_scan_prompts_when_blacklist_hits() -> None:
    client, _, _, _ = build_client(blacklist_found=True, specularnet_flagged=False)
    response = client.post(
        "/v1/scans/dom",
        json={
            "source_url": "https://phish.example",
            "html": "<html><body>hello</body></html>",
        },
        headers=API_HEADERS,
    )
    assert response.status_code == 200
    payload = response.json()["result"]
    assert payload["is_phishing"] is True
    assert payload["full_scan_recommended"] is True
    assert payload["verdict_sources"]["blacklist"] is True
    assert payload["verdict_sources"]["specularnet"] is False


def test_sync_scan_prompts_when_specularnet_hits() -> None:
    client, _, _, _ = build_client(blacklist_found=False, specularnet_flagged=True)
    response = client.post(
        "/v1/scans/dom",
        json={
            "source_url": "https://suspicious.example",
            "html": "<html><body>hello</body></html>",
        },
        headers=API_HEADERS,
    )
    assert response.status_code == 200
    payload = response.json()["result"]
    assert payload["full_scan_recommended"] is True
    assert payload["verdict_sources"]["specularnet"] is True


def test_feature_scan_prompts_when_specularnet_hits() -> None:
    client, _, _, _ = build_client(blacklist_found=False, specularnet_flagged=True)
    response = client.post(
        "/v1/scans/dom-features",
        json={
            "source_url": "https://suspicious.example",
            "node_feature": [[0.0, 0.0, 0.1], [1.0, 1.0, 0.2]],
            "edge_index": [[0], [1]],
            "domain": [[0.1, 0.2], [0.3, 0.4]],
            "len_domain": 2,
        },
        headers=API_HEADERS,
    )
    assert response.status_code == 200
    payload = response.json()["result"]
    assert payload["full_scan_recommended"] is True
    assert payload["verdict_sources"]["specularnet"] is True


def test_feature_scan_falls_back_to_blacklist_when_client_has_no_graph() -> None:
    client, _, _, _ = build_client(blacklist_found=True, specularnet_flagged=False)
    response = client.post(
        "/v1/scans/dom-features",
        json={
            "source_url": "https://phish.example",
        },
        headers=API_HEADERS,
    )
    assert response.status_code == 200
    payload = response.json()["result"]
    assert payload["is_phishing"] is True
    assert payload["verdict_sources"]["blacklist"] is True
    assert payload["verdict_sources"]["specularnet"] is False


def test_create_full_scan_job_persists_html_and_enqueues() -> None:
    client, queue, artifacts, jobs = build_client(blacklist_found=False, specularnet_flagged=True)
    response = client.post(
        "/v1/jobs/full-scan",
        json={
            "source_url": "https://suspicious.example",
            "html": "<html><body>hello</body></html>",
            "screenshot_s3_key": "uploads/screenshot.jpg",
        },
        headers=API_HEADERS,
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "queued"
    assert payload["job_id"] in jobs.jobs
    assert queue.messages[0]["job_type"] == "extension_full_scan"
    saved_keys = list(artifacts.objects.keys())
    assert any(key.endswith("/submitted/dom.html") for key in saved_keys)


def test_feedback_submit_stores_record() -> None:
    client, _, _, _ = build_client(blacklist_found=False, specularnet_flagged=False)
    response = client.post(
        "/v1/feedback",
        json={
            "kind": "false_positive",
            "url": "https://example.com",
            "source": "extension",
            "html": "<html>ok</html>",
        },
        headers=API_HEADERS,
    )
    assert response.status_code == 200
    assert response.json()["ok"] is True


def test_create_email_check_job_copies_artifacts_and_sanitizes_payload() -> None:
    client, queue, artifacts, jobs = build_client(blacklist_found=False, specularnet_flagged=False)
    artifacts.objects["uploads/email.jpg"] = b"jpg"
    response = client.post(
        "/v1/jobs/email-check",
        json={
            "provider": "gmail",
            "page_url": "https://mail.google.com/mail/u/0/#inbox/abc",
            "sender_name": "Scam Team",
            "sender_email": "alert@example.test",
            "subject": "Reset your password",
            "body_text": "Click this link right now.",
            "links": [{"text": "Reset", "href": "https://phish.example/reset"}],
            "attachments": ["invoice.pdf"],
            "warnings": ["This message looks dangerous"],
            "page_context": {"provider": "gmail"},
            "screenshot_s3_key": "uploads/email.jpg",
            "screenshot_content_type": "image/jpeg",
        },
        headers=API_HEADERS,
    )
    assert response.status_code == 200
    payload = response.json()
    job = jobs.jobs[payload["job_id"]]
    assert job["job_type"] == "extension_email_check"
    assert job["ttl_seconds"] == 86400
    assert "body_text" not in job["request_payload"]
    assert job["request_payload"]["link_count"] == 1
    assert queue.messages[0]["job_type"] == "extension_email_check"
    saved_keys = list(artifacts.objects.keys())
    assert any(key.startswith(f"jobs-email/{payload['job_id']}/submitted/request.json") for key in saved_keys)
    assert any("message-screenshot" in key for key in saved_keys)


def test_health_is_exempt_from_api_key() -> None:
    client, _, _, _ = build_client(blacklist_found=False, specularnet_flagged=False)
    response = client.get("/health")
    assert response.status_code == 200


def test_sync_scan_rejects_missing_api_key() -> None:
    client, _, _, _ = build_client(blacklist_found=False, specularnet_flagged=False)
    response = client.post(
        "/v1/scans/dom",
        json={
            "source_url": "https://example.com",
            "html": "<html><body>hello</body></html>",
        },
    )
    assert response.status_code == 401
