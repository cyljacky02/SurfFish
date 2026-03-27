from __future__ import annotations

import json
from typing import Any

import requests

from ..config import Settings


class VisualAnalyzerClient:
    def __init__(self, *, session, settings: Settings):
        self.settings = settings
        self.lambda_client = session.client("lambda")

    def analyze(
        self,
        *,
        url: str,
        screenshot_s3_key: str,
        force_refresh: bool = False,
    ) -> dict[str, Any] | None:
        if not screenshot_s3_key:
            return None
        mode = self.settings.visual_analyzer_mode
        if mode == "lambda" and self.settings.visual_analyzer_lambda_name:
            return self._invoke_lambda(url=url, screenshot_s3_key=screenshot_s3_key, force_refresh=force_refresh)
        if self.settings.visual_analyzer_api_url:
            return self._invoke_http(url=url, screenshot_s3_key=screenshot_s3_key, force_refresh=force_refresh)
        return None

    def _invoke_http(self, *, url: str, screenshot_s3_key: str, force_refresh: bool) -> dict[str, Any]:
        response = requests.post(
            f"{self.settings.visual_analyzer_api_url.rstrip('/')}/analyze",
            json={
                "url": url,
                "screenshot_s3_key": screenshot_s3_key,
                "force_refresh": force_refresh,
            },
            timeout=60,
        )
        payload = self._read_json_response(response, "Visual analyzer")
        if not response.ok:
            raise RuntimeError(payload.get("error") or payload.get("detail") or f"Visual analyzer failed with {response.status_code}.")
        return payload

    def _invoke_lambda(self, *, url: str, screenshot_s3_key: str, force_refresh: bool) -> dict[str, Any]:
        event = {
            "version": "2.0",
            "routeKey": "POST /analyze",
            "rawPath": "/analyze",
            "headers": {"content-type": "application/json"},
            "requestContext": {"http": {"method": "POST", "path": "/analyze"}},
            "isBase64Encoded": False,
            "body": json.dumps(
                {
                    "url": url,
                    "screenshot_s3_key": screenshot_s3_key,
                    "force_refresh": force_refresh,
                }
            ),
        }
        response = self.lambda_client.invoke(
            FunctionName=self.settings.visual_analyzer_lambda_name,
            InvocationType="RequestResponse",
            Payload=json.dumps(event).encode("utf-8"),
        )
        payload = json.loads(response["Payload"].read().decode("utf-8"))
        body = payload.get("body")
        if isinstance(body, str):
            body = json.loads(body)
        if payload.get("statusCode", 500) >= 400:
            raise RuntimeError((body or {}).get("error") or (body or {}).get("detail") or "Visual analyzer failed.")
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
