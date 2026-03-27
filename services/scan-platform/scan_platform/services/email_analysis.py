from __future__ import annotations

import json
from typing import Any

import requests

from ..config import Settings


class EmailAnalyzerClient:
    def __init__(self, *, session, settings: Settings):
        self.settings = settings
        self.lambda_client = session.client("lambda")

    def analyze(
        self,
        *,
        provider: str,
        page_url: str,
        sender_name: str,
        sender_email: str,
        subject: str,
        body_text: str,
        links: list[dict[str, Any]],
        attachments: list[str],
        warnings: list[str],
        screenshot_s3_key: str | None,
        screenshot_format: str | None = None,
        force_refresh: bool = False,
    ) -> dict[str, Any] | None:
        mode = self.settings.email_analyzer_mode
        if mode == "lambda" and self.settings.email_analyzer_lambda_name:
            return self._invoke_lambda(
                provider=provider,
                page_url=page_url,
                sender_name=sender_name,
                sender_email=sender_email,
                subject=subject,
                body_text=body_text,
                links=links,
                attachments=attachments,
                warnings=warnings,
                screenshot_s3_key=screenshot_s3_key,
                screenshot_format=screenshot_format,
                force_refresh=force_refresh,
            )
        if self.settings.email_analyzer_api_url:
            return self._invoke_http(
                provider=provider,
                page_url=page_url,
                sender_name=sender_name,
                sender_email=sender_email,
                subject=subject,
                body_text=body_text,
                links=links,
                attachments=attachments,
                warnings=warnings,
                screenshot_s3_key=screenshot_s3_key,
                screenshot_format=screenshot_format,
                force_refresh=force_refresh,
            )
        return None

    def _build_payload(
        self,
        *,
        provider: str,
        page_url: str,
        sender_name: str,
        sender_email: str,
        subject: str,
        body_text: str,
        links: list[dict[str, Any]],
        attachments: list[str],
        warnings: list[str],
        screenshot_s3_key: str | None,
        screenshot_format: str | None,
        force_refresh: bool,
    ) -> dict[str, Any]:
        payload = {
            "provider": provider,
            "page_url": page_url,
            "sender_name": sender_name,
            "sender_email": sender_email,
            "subject": subject,
            "body_text": body_text,
            "links": links,
            "attachments": attachments,
            "warnings": warnings,
            "force_refresh": force_refresh,
        }
        if screenshot_s3_key:
            payload["screenshot_s3_key"] = screenshot_s3_key
        if screenshot_format:
            payload["screenshot_format"] = screenshot_format
        return payload

    def _invoke_http(self, **kwargs) -> dict[str, Any]:
        response = requests.post(
            f"{self.settings.email_analyzer_api_url.rstrip('/')}/analyze-email",
            json=self._build_payload(**kwargs),
            timeout=60,
        )
        payload = self._read_json_response(response, "Email analyzer")
        if not response.ok:
            raise RuntimeError(
                payload.get("error")
                or payload.get("detail")
                or f"Email analyzer failed with {response.status_code}."
            )
        return payload

    def _invoke_lambda(self, **kwargs) -> dict[str, Any]:
        event = {
            "version": "2.0",
            "routeKey": "POST /analyze-email",
            "rawPath": "/analyze-email",
            "headers": {"content-type": "application/json"},
            "requestContext": {"http": {"method": "POST", "path": "/analyze-email"}},
            "isBase64Encoded": False,
            "body": json.dumps(self._build_payload(**kwargs)),
        }
        response = self.lambda_client.invoke(
            FunctionName=self.settings.email_analyzer_lambda_name,
            InvocationType="RequestResponse",
            Payload=json.dumps(event).encode("utf-8"),
        )
        payload = json.loads(response["Payload"].read().decode("utf-8"))
        body = payload.get("body")
        if isinstance(body, str):
            body = json.loads(body)
        if payload.get("statusCode", 500) >= 400:
            raise RuntimeError((body or {}).get("error") or (body or {}).get("detail") or "Email analyzer failed.")
        return body

    @staticmethod
    def _read_json_response(response: requests.Response, label: str) -> dict[str, Any]:
        try:
            return response.json()
        except ValueError as exc:
            preview = response.text[:240].replace("\n", " ").strip()
            raise RuntimeError(
                f"{label} returned non-JSON response ({response.status_code}): {preview or '[empty body]'}"
            ) from exc
