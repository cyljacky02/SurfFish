from __future__ import annotations

import base64
import binascii
import json
import os
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import boto3
from aws_lambda_powertools import Logger, Tracer
from aws_lambda_powertools.event_handler import APIGatewayHttpResolver, Response
from aws_lambda_powertools.logging import correlation_paths
from aws_lambda_powertools.utilities.typing import LambdaContext
from botocore.config import Config
from pydantic import BaseModel, Field, ValidationError, model_validator

from email_prompt import EMAIL_SYSTEM_PROMPT, build_email_user_prompt

from realfake_runtime import (
    BEDROCK_MODEL_ID,
    LOOKUP_METADATA_KEY,
    SYSTEM_PROMPT,
    build_analysis_cache_key,
    build_lookup_candidates,
    build_user_prompt,
    call_bedrock,
    extract_html_signals,
    fetch_page,
    get_url_intelligence,
    json_safe,
    normalize_image_format,
    normalize_target_url,
    parse_vlm_response,
    sha256_hex,
)


logger = Logger()
tracer = Tracer()
app = APIGatewayHttpResolver()

UPLOADS_BUCKET = os.getenv("UPLOADS_BUCKET", "").strip()
CACHE_TABLE_NAME = os.getenv("CACHE_TABLE", "").strip()
CACHE_TTL_SECONDS = int(os.getenv("CACHE_TTL_SECONDS", "86400"))
UPLOAD_URL_EXPIRATION_SECONDS = int(os.getenv("UPLOAD_URL_EXPIRATION_SECONDS", "900"))
MAX_SCREENSHOT_BYTES = int(os.getenv("MAX_SCREENSHOT_BYTES", "5242880"))
BLACKLIST_LOOKUP_TABLE_NAME = os.getenv("BLACKLIST_LOOKUP_TABLE", "").strip()

s3_client = boto3.client("s3", config=Config(retries={"max_attempts": 3, "mode": "standard"}))
dynamodb = boto3.resource("dynamodb", config=Config(retries={"max_attempts": 3, "mode": "standard"}))
cache_table = dynamodb.Table(CACHE_TABLE_NAME) if CACHE_TABLE_NAME else None
blacklist_lookup_table = dynamodb.Table(BLACKLIST_LOOKUP_TABLE_NAME) if BLACKLIST_LOOKUP_TABLE_NAME else None


class AnalyzeRequest(BaseModel):
    url: str
    screenshot: str | None = None
    screenshot_s3_key: str | None = None
    screenshot_format: str | None = None
    force_refresh: bool = False

    @model_validator(mode="after")
    def validate_sources(self) -> "AnalyzeRequest":
        if self.screenshot and self.screenshot_s3_key:
            raise ValueError("Provide either screenshot or screenshot_s3_key, not both.")
        return self


class PresignRequest(BaseModel):
    filename: str = "screenshot.png"
    content_type: str = "image/png"


class EmailLink(BaseModel):
    text: str | None = None
    href: str


class AnalyzeEmailRequest(BaseModel):
    provider: str = "gmail"
    page_url: str
    sender_name: str | None = None
    sender_email: str | None = None
    subject: str | None = None
    body_text: str | None = None
    links: list[EmailLink] = Field(default_factory=list)
    attachments: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    screenshot: str | None = None
    screenshot_s3_key: str | None = None
    screenshot_format: str | None = None
    force_refresh: bool = False

    @model_validator(mode="after")
    def validate_sources(self) -> "AnalyzeEmailRequest":
        if self.screenshot and self.screenshot_s3_key:
            raise ValueError("Provide either screenshot or screenshot_s3_key, not both.")
        if not str(self.subject or "").strip() and not str(self.body_text or "").strip():
            raise ValueError("Provide subject or body_text.")
        return self


def now_iso() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def json_response(status_code: int, payload: dict[str, Any]) -> Response:
    return Response(
        status_code=status_code,
        content_type="application/json; charset=utf-8",
        body=json.dumps(json_safe(payload), ensure_ascii=False),
    )


def load_screenshot_bytes(payload: AnalyzeRequest | AnalyzeEmailRequest) -> bytes | None:
    if payload.screenshot:
        try:
            decoded = base64.b64decode(payload.screenshot, validate=True)
        except binascii.Error as exc:
            raise ValueError(f"invalid screenshot base64: {exc}") from exc
        if len(decoded) > MAX_SCREENSHOT_BYTES:
            raise ValueError("screenshot exceeds max allowed size")
        return decoded

    if payload.screenshot_s3_key:
        if not UPLOADS_BUCKET:
            raise ValueError("UPLOADS_BUCKET is not configured")
        response = s3_client.get_object(Bucket=UPLOADS_BUCKET, Key=payload.screenshot_s3_key)
        body = response["Body"].read()
        if len(body) > MAX_SCREENSHOT_BYTES:
            raise ValueError("uploaded screenshot exceeds max allowed size")
        return body

    return None


def load_cached_response(request_key: str) -> dict[str, Any] | None:
    if cache_table is None:
        return None
    response = cache_table.get_item(Key={"request_key": request_key})
    item = response.get("Item")
    if not item:
        return None
    payload = json.loads(item["response_json"])
    payload["cache"] = {"hit": True, "request_key": request_key}
    return payload


def save_cached_response(request_key: str, payload: dict[str, Any]) -> None:
    if cache_table is None:
        return
    cache_payload = dict(payload)
    cache_payload.pop("cache", None)
    ttl = int(datetime.now(UTC).timestamp()) + CACHE_TTL_SECONDS
    cache_table.put_item(
        Item={
            "request_key": request_key,
            "created_at": now_iso(),
            "ttl": ttl,
            "response_json": json.dumps(cache_payload, ensure_ascii=False),
            "model_id": BEDROCK_MODEL_ID,
        }
    )


def lookup_blacklist(url: str) -> dict[str, Any]:
    if blacklist_lookup_table is None:
        return {"enabled": False, "matches": [], "index_metadata": None}

    candidates = build_lookup_candidates(url)
    matches: list[dict[str, Any]] = []
    for candidate in candidates:
        response = blacklist_lookup_table.get_item(Key={"indicator_key": candidate["indicator_key"]})
        item = response.get("Item")
        if not item:
            continue
        match = dict(item)
        match["matched_via"] = candidate["matched_via"]
        matches.append(json_safe(match))

    metadata_response = blacklist_lookup_table.get_item(Key={"indicator_key": LOOKUP_METADATA_KEY})
    return {
        "enabled": True,
        "candidate_count": len(candidates),
        "matches": matches,
        "index_metadata": json_safe(metadata_response.get("Item")),
    }


def build_collected_evidence(
    page_data: dict[str, Any],
    html_signals: dict[str, Any],
    blacklist_context: dict[str, Any],
) -> dict[str, Any]:
    return {
        "redirects": page_data.get("redirects", []),
        "final_url": page_data.get("final_url"),
        "external_links": html_signals.get("external_links", []),
        "external_script_domains": html_signals.get("external_script_domains", []),
        "iframes": html_signals.get("iframes", []),
        "blacklist": blacklist_context,
    }


def build_email_collected_evidence(payload: AnalyzeEmailRequest) -> dict[str, Any]:
    return {
        "provider": payload.provider,
        "page_url": payload.page_url,
        "sender_name": payload.sender_name,
        "sender_email": payload.sender_email,
        "subject": payload.subject,
        "links": [link.model_dump() for link in payload.links],
        "attachments": payload.attachments,
        "warnings": payload.warnings,
    }


def build_email_cache_key(payload: AnalyzeEmailRequest, screenshot_hash: str) -> str:
    cache_payload = {
        "provider": payload.provider,
        "page_url": payload.page_url,
        "sender_name": payload.sender_name or "",
        "sender_email": payload.sender_email or "",
        "subject": payload.subject or "",
        "body_text": payload.body_text or "",
        "links": [link.model_dump() for link in payload.links],
        "attachments": payload.attachments,
        "warnings": payload.warnings,
        "screenshot_hash": screenshot_hash,
        "model_id": BEDROCK_MODEL_ID,
    }
    return sha256_hex(json.dumps(cache_payload, sort_keys=True, ensure_ascii=False).encode("utf-8"))


def safe_extension(filename: str, content_type: str) -> str:
    suffix = Path(filename).suffix.lower()
    if suffix in {".png", ".jpg", ".jpeg", ".webp"}:
        return suffix
    if content_type == "image/png":
        return ".png"
    if content_type == "image/jpeg":
        return ".jpg"
    if content_type == "image/webp":
        return ".webp"
    return ".bin"


@app.get("/healthz")
def healthz() -> dict[str, Any]:
    return {
        "ok": True,
        "service": "surffish-serverless",
        "model_id": BEDROCK_MODEL_ID,
        "uploads_bucket_configured": bool(UPLOADS_BUCKET),
        "blacklist_lookup_enabled": bool(blacklist_lookup_table),
    }


@app.post("/uploads/presign")
def presign_upload() -> Response | dict[str, Any]:
    if not UPLOADS_BUCKET:
        return json_response(500, {"error": "uploads-not-configured"})

    try:
        payload = PresignRequest.model_validate(app.current_event.json_body or {})
    except ValidationError as exc:
        return json_response(400, {"error": "invalid-request", "detail": exc.errors()})

    if not payload.content_type.startswith("image/"):
        return json_response(400, {"error": "content_type must start with image/"})

    today = datetime.now(UTC)
    extension = safe_extension(payload.filename, payload.content_type)
    object_key = f"uploads/{today:%Y/%m/%d}/{uuid.uuid4().hex}{extension}"
    upload_url = s3_client.generate_presigned_url(
        ClientMethod="put_object",
        Params={
            "Bucket": UPLOADS_BUCKET,
            "Key": object_key,
            "ContentType": payload.content_type,
        },
        ExpiresIn=UPLOAD_URL_EXPIRATION_SECONDS,
    )
    return {
        "bucket": UPLOADS_BUCKET,
        "key": object_key,
        "upload_method": "PUT",
        "upload_url": upload_url,
        "required_headers": {"Content-Type": payload.content_type},
        "expires_in": UPLOAD_URL_EXPIRATION_SECONDS,
        "max_screenshot_bytes": MAX_SCREENSHOT_BYTES,
    }


@app.post("/analyze")
def analyze() -> Response | dict[str, Any]:
    try:
        payload = AnalyzeRequest.model_validate(app.current_event.json_body or {})
    except ValidationError as exc:
        return json_response(400, {"error": "invalid-request", "detail": exc.errors()})

    try:
        normalized_url = normalize_target_url(payload.url)
    except ValueError as exc:
        return json_response(400, {"error": "invalid-url", "detail": str(exc)})

    try:
        screenshot_bytes = load_screenshot_bytes(payload)
    except Exception as exc:  # noqa: BLE001
        return json_response(
            400,
            {
                "error": "screenshot-load-failed",
                "stage": "screenshot",
                "detail": str(exc),
            },
        )

    screenshot_hash = sha256_hex(screenshot_bytes) if screenshot_bytes else "no-image"
    request_key = build_analysis_cache_key(normalized_url, screenshot_hash)
    if not payload.force_refresh:
        cached = load_cached_response(request_key)
        if cached is not None:
            return cached

    blacklist_context = lookup_blacklist(normalized_url)
    page_data = fetch_page(normalized_url)
    html_signals = extract_html_signals(page_data["html"], page_data["final_url"])
    url_intel = get_url_intelligence(normalized_url)
    user_prompt = build_user_prompt(
        normalized_url,
        page_data,
        html_signals,
        url_intel,
        blacklist_context=blacklist_context,
    )

    try:
        raw = call_bedrock(
            SYSTEM_PROMPT,
            user_prompt,
            screenshot_bytes,
            image_format=normalize_image_format(payload.screenshot_format, default="png"),
        )
    except Exception as exc:  # noqa: BLE001
        return json_response(
            502,
            {
                "error": "model-call-failed",
                "stage": "bedrock",
                "detail": str(exc),
            },
        )

    try:
        result = parse_vlm_response(raw)
    except json.JSONDecodeError:
        return json_response(
            502,
            {
                "error": "invalid-model-json",
                "stage": "parse",
                "detail": raw[:500],
            },
        )

    result["collected_evidence"] = build_collected_evidence(page_data, html_signals, blacklist_context)
    result["analysis_metadata"] = {
        "normalized_url": normalized_url,
        "request_key": request_key,
        "cache_hit": False,
        "used_image": bool(screenshot_bytes),
        "model_id": BEDROCK_MODEL_ID,
    }

    save_cached_response(request_key, result)
    return result


@app.post("/analyze-email")
def analyze_email() -> Response | dict[str, Any]:
    try:
        payload = AnalyzeEmailRequest.model_validate(app.current_event.json_body or {})
    except ValidationError as exc:
        return json_response(400, {"error": "invalid-request", "detail": exc.errors()})

    try:
        screenshot_bytes = load_screenshot_bytes(payload)
    except Exception as exc:  # noqa: BLE001
        return json_response(
            400,
            {
                "error": "screenshot-load-failed",
                "stage": "screenshot",
                "detail": str(exc),
            },
        )

    screenshot_hash = sha256_hex(screenshot_bytes) if screenshot_bytes else "no-image"
    request_key = build_email_cache_key(payload, screenshot_hash)
    if not payload.force_refresh:
        cached = load_cached_response(request_key)
        if cached is not None:
            return cached

    user_prompt = build_email_user_prompt(
        provider=payload.provider,
        page_url=payload.page_url,
        sender_name=payload.sender_name or "",
        sender_email=payload.sender_email or "",
        subject=payload.subject or "",
        body_text=payload.body_text or "",
        links=[link.model_dump() for link in payload.links],
        attachments=payload.attachments,
        warnings=payload.warnings,
    )

    try:
        raw = call_bedrock(
            EMAIL_SYSTEM_PROMPT,
            user_prompt,
            screenshot_bytes,
            image_format=normalize_image_format(payload.screenshot_format, default="jpeg"),
        )
    except Exception as exc:  # noqa: BLE001
        return json_response(
            502,
            {
                "error": "model-call-failed",
                "stage": "bedrock",
                "detail": str(exc),
            },
        )

    try:
        result = parse_vlm_response(raw)
    except json.JSONDecodeError:
        return json_response(
            502,
            {
                "error": "invalid-model-json",
                "stage": "parse",
                "detail": raw[:500],
            },
        )

    result["collected_evidence"] = build_email_collected_evidence(payload)
    result["analysis_metadata"] = {
        "request_key": request_key,
        "cache_hit": False,
        "used_image": bool(screenshot_bytes),
        "model_id": BEDROCK_MODEL_ID,
    }
    save_cached_response(request_key, result)
    return result


@logger.inject_lambda_context(correlation_id_path=correlation_paths.API_GATEWAY_HTTP, log_event=False)
@tracer.capture_lambda_handler
def lambda_handler(event: dict[str, Any], context: LambdaContext) -> dict[str, Any]:
    return app.resolve(event, context)
