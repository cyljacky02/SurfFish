from __future__ import annotations

import base64
import gzip
import json
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any


def utc_now_iso() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def utc_epoch_seconds() -> int:
    return int(datetime.now(UTC).timestamp())


def json_safe(value: Any) -> Any:
    if isinstance(value, Decimal):
        return int(value) if value == value.to_integral_value() else float(value)
    if isinstance(value, Path):
        return str(value)
    if isinstance(value, Mapping):
        return {str(key): json_safe(item) for key, item in value.items()}
    if isinstance(value, Sequence) and not isinstance(value, (str, bytes, bytearray)):
        return [json_safe(item) for item in value]
    return value


def json_dumps(data: Any) -> str:
    return json.dumps(json_safe(data), ensure_ascii=False, sort_keys=True)


def decode_submitted_html(payload: Mapping[str, Any]) -> str | None:
    html = payload.get("html")
    if isinstance(html, str) and html.strip():
        return html

    encoding = str(payload.get("html_encoding", "identity") or "identity").strip().lower()
    compressed = payload.get("html_gzip_base64")
    if not isinstance(compressed, str) or not compressed.strip():
        return None

    compressed_bytes = base64.b64decode(compressed)
    if encoding in {"", "identity", "gzip+base64", "gzip-base64", "gzip"}:
        return gzip.decompress(compressed_bytes).decode("utf-8", errors="ignore")
    raise ValueError(f"Unsupported html_encoding: {encoding}")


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
