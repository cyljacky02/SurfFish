from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(slots=True)
class DomScanVerdict:
    prediction: str
    risk_level: str
    phishing_score: float
    reconstruction_error: float
    threshold: float
    threshold_benign_score: float
    classifier_benign_score: float
    fused_benign_score: float
    error_only_prediction: str
    is_phishing: bool
    model_debug: dict[str, Any] = field(default_factory=dict)
    preprocess_debug: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class BrowserCollectionResult:
    requested_url: str
    final_url: str
    html: str
    status_code: int | None
    content_type: str | None
    screenshot_bytes: bytes
    screenshot_content_type: str
    screenshot_filename: str
    collection_status: str
    collection_reason: str
    network_summary: dict[str, Any]
    network_events: list[dict[str, Any]]
    timings: dict[str, Any]
    trace_bytes: bytes | None = None


@dataclass(slots=True)
class QueueJobMessage:
    job_id: str
    job_type: str
    hardened: bool = False
