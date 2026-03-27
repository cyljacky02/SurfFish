from __future__ import annotations

import json
from typing import Any

from ..services.aggregation import (
    aggregate_email_check_result,
    aggregate_full_scan_result,
    unavailable_specularnet_result,
)
from ..services.dom_scoring import DomScoringUnavailable
from ..types import QueueJobMessage


class JobProcessor:
    def __init__(self, container):
        self.container = container

    def process_message(self, payload: dict[str, Any]) -> dict[str, Any]:
        message = QueueJobMessage(
            job_id=str(payload["job_id"]),
            job_type=str(payload["job_type"]),
            hardened=bool(payload.get("hardened", False)),
        )
        if message.job_type == "extension_full_scan":
            return self._process_extension_full_scan(message)
        if message.job_type == "extension_email_check":
            return self._process_extension_email_check(message)
        if message.job_type == "url_scan":
            return self._process_url_scan(message)
        raise ValueError(f"Unsupported job_type: {message.job_type}")

    def _process_extension_full_scan(self, message: QueueJobMessage) -> dict[str, Any]:
        job = self.container.job_store.mark_phase(
            message.job_id,
            status="running",
            progress_phase="running_extension_full_scan",
            worker_mode="hardened" if message.hardened else "standard",
        )
        request_payload = job["request_payload"]
        artifacts = dict(job.get("artifacts") or {})
        submitted_html = self.container.artifact_store.get_text(artifacts["submitted_html_key"])
        try:
            specularnet = self.container.dom_scorer.score_html(html=submitted_html, source_url=request_payload["source_url"])
        except DomScoringUnavailable as exc:
            specularnet = unavailable_specularnet_result(reason=str(exc))
        blacklist = self.container.blacklist_lookup.lookup(request_payload["source_url"])
        visual = self.container.visual_analyzer.analyze(
            url=request_payload["source_url"],
            screenshot_s3_key=request_payload["screenshot_s3_key"],
        )
        manifest_key = self.container.artifact_store.job_key(message.job_id, "result/manifest.json")
        result = aggregate_full_scan_result(
            job_type=message.job_type,
            requested_url=request_payload["source_url"],
            final_url=request_payload["source_url"],
            specularnet=specularnet,
            blacklist=blacklist,
            visual_analysis=visual,
            collection=None,
            artifacts=artifacts,
        )
        artifacts["manifest_key"] = manifest_key
        self.container.artifact_store.put_json(manifest_key, result)
        return self.container.job_store.mark_completed(message.job_id, result=result, artifacts=artifacts)

    def _process_extension_email_check(self, message: QueueJobMessage) -> dict[str, Any]:
        self.container.job_store.mark_phase(
            message.job_id,
            status="running",
            progress_phase="running_email_analysis",
            worker_mode="hardened" if message.hardened else "standard",
        )
        job = self.container.job_store.get_job(message.job_id)
        artifacts = dict(job.get("artifacts") or {})
        request_payload = json.loads(self.container.artifact_store.get_text(artifacts["request_json_key"]))

        email_analysis = None
        email_analysis_error = None
        try:
            email_analysis = self.container.email_analyzer.analyze(
                provider=str(request_payload.get("provider", "gmail") or "gmail"),
                page_url=str(request_payload["page_url"]),
                sender_name=str(request_payload.get("sender_name", "") or ""),
                sender_email=str(request_payload.get("sender_email", "") or ""),
                subject=str(request_payload.get("subject", "") or ""),
                body_text=str(request_payload.get("body_text", "") or ""),
                links=list(request_payload.get("links") or []),
                attachments=list(request_payload.get("attachments") or []),
                warnings=list(request_payload.get("warnings") or []),
                screenshot_s3_key=artifacts.get("screenshot_key"),
                screenshot_format=request_payload.get("screenshot_content_type"),
            )
        except Exception as exc:  # noqa: BLE001
            email_analysis_error = {
                "type": exc.__class__.__name__,
                "message": str(exc),
            }

        manifest_key = self.container.artifact_store.job_key(
            message.job_id,
            "result/manifest.json",
            prefix=self.container.settings.email_jobs_prefix,
        )
        result = aggregate_email_check_result(
            job_type=message.job_type,
            requested_url=str(request_payload["page_url"]),
            provider=str(request_payload.get("provider", "gmail") or "gmail"),
            email_analysis=email_analysis,
            email_analysis_error=email_analysis_error,
            artifacts=artifacts,
            page_context=request_payload.get("page_context"),
        )
        artifacts["manifest_key"] = manifest_key
        self.container.artifact_store.put_json(manifest_key, result)
        return self.container.job_store.mark_completed(message.job_id, result=result, artifacts=artifacts)

    def _process_url_scan(self, message: QueueJobMessage) -> dict[str, Any]:
        self.container.job_store.mark_phase(
            message.job_id,
            status="running",
            progress_phase="running_browser_collection",
            worker_mode="hardened" if message.hardened else "standard",
        )
        job = self.container.job_store.get_job(message.job_id)
        requested_url = job["requested_url"]
        artifacts = dict(job.get("artifacts") or {})
        collection = self.container.browser_collector.collect(url=requested_url, hardened=message.hardened)

        final_html_key = self.container.artifact_store.job_key(message.job_id, "collected/final.html")
        screenshot_key = self.container.artifact_store.job_key(message.job_id, "collected/full-page.png")
        network_key = self.container.artifact_store.job_key(message.job_id, "collected/network.json")
        trace_key = self.container.artifact_store.job_key(message.job_id, "collected/trace.zip")
        manifest_key = self.container.artifact_store.job_key(message.job_id, "result/manifest.json")

        self.container.artifact_store.put_text(final_html_key, collection.html, content_type="text/html; charset=utf-8")
        self.container.artifact_store.put_bytes(screenshot_key, collection.screenshot_bytes, content_type=collection.screenshot_content_type)
        self.container.artifact_store.put_json(
            network_key,
            {
                "summary": collection.network_summary,
                "events": collection.network_events,
                "timings": collection.timings,
            },
        )
        if collection.trace_bytes:
            self.container.artifact_store.put_bytes(trace_key, collection.trace_bytes, content_type="application/zip")
            artifacts["trace_key"] = trace_key

        artifacts.update(
            {
                "final_html_key": final_html_key,
                "screenshot_key": screenshot_key,
                "network_key": network_key,
            }
        )

        if collection.collection_status in {"challenge", "blocked"} and not message.hardened:
            self.container.job_store.mark_phase(
                message.job_id,
                status="escalated_hardened",
                progress_phase="escalated_hardened",
                worker_mode="hardened",
                artifacts=artifacts,
            )
            self.container.queue_publisher.enqueue_job(
                QueueJobMessage(job_id=message.job_id, job_type=message.job_type, hardened=True)
            )
            return self.container.job_store.get_job(message.job_id)

        try:
            specularnet = self.container.dom_scorer.score_html(html=collection.html, source_url=collection.final_url)
        except DomScoringUnavailable as exc:
            specularnet = unavailable_specularnet_result(reason=str(exc))
        blacklist = self.container.blacklist_lookup.lookup(collection.final_url)
        visual = self.container.visual_analyzer.analyze(
            url=collection.final_url,
            screenshot_s3_key=screenshot_key,
        )
        collection_payload = {
            "requested_url": collection.requested_url,
            "final_url": collection.final_url,
            "status_code": collection.status_code,
            "content_type": collection.content_type,
            "collection_status": collection.collection_status,
            "collection_reason": collection.collection_reason,
            "network_summary": collection.network_summary,
            "timings": collection.timings,
        }
        result = aggregate_full_scan_result(
            job_type=message.job_type,
            requested_url=requested_url,
            final_url=collection.final_url,
            specularnet=specularnet,
            blacklist=blacklist,
            visual_analysis=visual,
            collection=collection_payload,
            artifacts=artifacts,
        )
        artifacts["manifest_key"] = manifest_key
        self.container.artifact_store.put_json(manifest_key, result)
        return self.container.job_store.mark_completed(message.job_id, result=result, artifacts=artifacts)
