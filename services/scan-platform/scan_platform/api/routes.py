from __future__ import annotations

import uuid
from typing import Any

from fastapi import APIRouter, HTTPException, Request

from ..contracts import (
    CreateJobResponse,
    EmailCheckJobRequest,
    FeedbackListResponse,
    FeedbackSubmitRequest,
    FullScanJobRequest,
    JobStatusResponse,
    PresignUploadRequest,
    SyncDomFeatureScanRequest,
    SyncDomScanRequest,
    UrlScanJobRequest,
)
from ..helpers import decode_submitted_html, safe_extension, utc_now_iso
from ..services.aggregation import aggregate_sync_precheck, unavailable_specularnet_result
from ..services.dom_scoring import DomScoringUnavailable
from ..types import QueueJobMessage


router = APIRouter()


def _container(request: Request):
    return request.app.state.container


@router.get("/health")
def health(request: Request) -> dict[str, Any]:
    container = _container(request)
    return {
        "status": "ok",
        "region": container.settings.aws_region,
        "artifacts_bucket": container.settings.artifacts_bucket,
        "jobs_table": container.settings.jobs_table_name,
        "blacklist_lookup_enabled": bool(container.settings.blacklist_lookup_table_name),
    }


@router.post("/v1/scans/dom")
def sync_dom_scan(payload: SyncDomScanRequest, request: Request) -> dict[str, Any]:
    container = _container(request)
    html = decode_submitted_html(payload.model_dump(by_alias=True))
    if not html:
        raise HTTPException(status_code=400, detail="Submitted HTML was empty.")
    blacklist = container.blacklist_lookup.lookup(payload.source_url)
    try:
        specularnet = container.dom_scorer.score_html(html=html, source_url=payload.source_url)
    except DomScoringUnavailable as exc:
        specularnet = unavailable_specularnet_result(reason=str(exc))
    result = aggregate_sync_precheck(specularnet, blacklist)
    return {"result": result}


@router.post("/v1/scans/dom-features")
def sync_dom_feature_scan(payload: SyncDomFeatureScanRequest, request: Request) -> dict[str, Any]:
    container = _container(request)
    blacklist = container.blacklist_lookup.lookup(payload.source_url)
    if payload.node_feature is None:
        specularnet = unavailable_specularnet_result(
            reason="Client-side DOM preprocessing did not produce a valid graph payload."
        )
    else:
        try:
            specularnet = container.dom_scorer.score_features(
                node_feature=payload.node_feature,
                edge_index=payload.edge_index or [],
                domain=payload.domain or [],
                len_domain=payload.len_domain or 0,
            )
        except DomScoringUnavailable as exc:
            specularnet = unavailable_specularnet_result(reason=str(exc))
    result = aggregate_sync_precheck(specularnet, blacklist)
    return {"result": result}


@router.post("/v1/uploads/presign")
def presign_upload(payload: PresignUploadRequest, request: Request) -> dict[str, Any]:
    container = _container(request)
    return container.artifact_store.presign_upload(filename=payload.filename, content_type=payload.content_type)


@router.post("/v1/jobs/full-scan", response_model=CreateJobResponse)
def create_full_scan_job(payload: FullScanJobRequest, request: Request) -> CreateJobResponse:
    container = _container(request)
    job_id = uuid.uuid4().hex
    html = decode_submitted_html(payload.model_dump(by_alias=True))
    if not html:
        raise HTTPException(status_code=400, detail="Submitted HTML was empty.")

    submitted_html_key = container.artifact_store.job_key(job_id, "submitted/dom.html")
    request_json_key = container.artifact_store.job_key(job_id, "submitted/request.json")
    container.artifact_store.put_text(submitted_html_key, html, content_type="text/html; charset=utf-8")
    container.artifact_store.put_json(
        request_json_key,
        {
            **payload.model_dump(by_alias=True),
            "created_at": utc_now_iso(),
        },
    )
    container.job_store.create_job(
        job_id=job_id,
        job_type="extension_full_scan",
        requested_url=payload.source_url,
        request_payload=payload.model_dump(by_alias=True),
        artifacts={
            "request_json_key": request_json_key,
            "submitted_html_key": submitted_html_key,
            "screenshot_key": payload.screenshot_s3_key,
        },
    )
    container.queue_publisher.enqueue_job(QueueJobMessage(job_id=job_id, job_type="extension_full_scan"))
    return CreateJobResponse(job_id=job_id, status="queued")


@router.post("/v1/jobs/url-scan", response_model=CreateJobResponse)
def create_url_scan_job(payload: UrlScanJobRequest, request: Request) -> CreateJobResponse:
    container = _container(request)
    job_id = uuid.uuid4().hex
    request_json_key = container.artifact_store.job_key(job_id, "submitted/request.json")
    container.artifact_store.put_json(
        request_json_key,
        {
            "url": payload.url,
            "created_at": utc_now_iso(),
        },
    )
    container.job_store.create_job(
        job_id=job_id,
        job_type="url_scan",
        requested_url=payload.url,
        request_payload=payload.model_dump(),
        artifacts={"request_json_key": request_json_key},
    )
    container.queue_publisher.enqueue_job(QueueJobMessage(job_id=job_id, job_type="url_scan"))
    return CreateJobResponse(job_id=job_id, status="queued")


def _sanitize_email_job_payload(payload: EmailCheckJobRequest) -> dict[str, Any]:
    return {
        "provider": payload.provider,
        "page_url": payload.page_url,
        "sender_name": payload.sender_name,
        "sender_email": payload.sender_email,
        "subject": payload.subject,
        "body_text_chars": len(payload.body_text or ""),
        "link_count": len(payload.links),
        "attachment_count": len(payload.attachments),
        "warning_count": len(payload.warnings),
        "page_context": payload.page_context,
        "screenshot_present": bool(payload.screenshot_s3_key),
        "screenshot_capture_mode": payload.screenshot_capture_mode,
    }


@router.post("/v1/jobs/email-check", response_model=CreateJobResponse)
def create_email_check_job(payload: EmailCheckJobRequest, request: Request) -> CreateJobResponse:
    container = _container(request)
    job_id = uuid.uuid4().hex
    artifacts: dict[str, Any] = {
        "artifact_prefix": container.settings.email_jobs_prefix,
    }

    copied_screenshot_key = None
    if payload.screenshot_s3_key:
        content_type = payload.screenshot_content_type or "image/jpeg"
        extension = safe_extension("message-screenshot", content_type)
        copied_screenshot_key = container.artifact_store.job_key(
            job_id,
            f"submitted/message-screenshot{extension}",
            prefix=container.settings.email_jobs_prefix,
        )
        try:
            screenshot_bytes = container.artifact_store.get_bytes(payload.screenshot_s3_key)
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(status_code=400, detail=f"Unable to read uploaded screenshot: {exc}") from exc
        container.artifact_store.put_bytes(copied_screenshot_key, screenshot_bytes, content_type=content_type)
        artifacts["screenshot_key"] = copied_screenshot_key
        artifacts["uploaded_screenshot_key"] = payload.screenshot_s3_key

    request_json_key = container.artifact_store.job_key(
        job_id,
        "submitted/request.json",
        prefix=container.settings.email_jobs_prefix,
    )
    full_request = {
        **payload.model_dump(by_alias=True),
        "created_at": utc_now_iso(),
        "screenshot_s3_key": copied_screenshot_key,
    }
    container.artifact_store.put_json(request_json_key, full_request)
    artifacts["request_json_key"] = request_json_key

    container.job_store.create_job(
        job_id=job_id,
        job_type="extension_email_check",
        requested_url=payload.page_url,
        request_payload=_sanitize_email_job_payload(payload),
        artifacts=artifacts,
        ttl_seconds=container.settings.email_job_ttl_seconds,
    )
    container.queue_publisher.enqueue_job(QueueJobMessage(job_id=job_id, job_type="extension_email_check"))
    return CreateJobResponse(job_id=job_id, status="queued")


@router.get("/v1/jobs/{job_id}", response_model=JobStatusResponse)
def get_job(job_id: str, request: Request) -> JobStatusResponse:
    container = _container(request)
    try:
        job = container.job_store.get_job(job_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="job not found") from exc
    return JobStatusResponse(
        job_id=job["job_id"],
        job_type=job["job_type"],
        status=job["status"],
        requested_url=job["requested_url"],
        created_at=job["created_at"],
        updated_at=job["updated_at"],
        result=job.get("result") or None,
        artifacts=job.get("artifacts") or None,
        error=job.get("error") or None,
    )


@router.post("/v1/feedback")
def submit_feedback(payload: FeedbackSubmitRequest, request: Request) -> dict[str, Any]:
    container = _container(request)
    html = decode_submitted_html(payload.model_dump(by_alias=True))
    artifact_refs: dict[str, Any] = {}
    if html and html.strip():
        feedback_html_key = container.artifact_store.job_key(uuid.uuid4().hex, "feedback/source.html")
        container.artifact_store.put_text(feedback_html_key, html, content_type="text/html; charset=utf-8")
        artifact_refs["submitted_html_key"] = feedback_html_key
    record = container.feedback_store.create_feedback(
        {
            **payload.model_dump(by_alias=True),
            "artifact_refs": artifact_refs,
        }
    )
    return {"ok": True, "record": record}


@router.get("/v1/admin/feedback", response_model=FeedbackListResponse)
def list_feedback(request: Request, limit: int = 50) -> FeedbackListResponse:
    container = _container(request)
    return FeedbackListResponse(items=container.feedback_store.list_feedback(limit=limit))


@router.get("/v1/admin/feedback/{feedback_id}")
def get_feedback(feedback_id: str, request: Request) -> dict[str, Any]:
    container = _container(request)
    item = container.feedback_store.get_feedback(feedback_id)
    if item is None:
        raise HTTPException(status_code=404, detail="feedback not found")
    return {"item": item}
