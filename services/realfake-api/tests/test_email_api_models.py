from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest
from pydantic import ValidationError

os.environ.setdefault("AWS_REGION", "us-west-2")
os.environ.setdefault("AWS_DEFAULT_REGION", "us-west-2")
os.environ.setdefault("AWS_EC2_METADATA_DISABLED", "true")


ROOT = Path(__file__).resolve().parents[3]
SRC_ROOT = ROOT / "services" / "realfake-api" / "src"
if str(SRC_ROOT) not in sys.path:
    sys.path.insert(0, str(SRC_ROOT))

pytest.importorskip("aws_lambda_powertools")

from handlers.api import AnalyzeEmailRequest  # noqa: E402


def test_email_request_requires_subject_or_body() -> None:
    with pytest.raises(ValidationError):
        AnalyzeEmailRequest.model_validate({
            "provider": "gmail",
            "page_url": "https://mail.google.com/mail/u/0/#inbox/abc",
        })


def test_email_request_rejects_multiple_screenshot_sources() -> None:
    with pytest.raises(ValidationError):
        AnalyzeEmailRequest.model_validate({
            "provider": "gmail",
            "page_url": "https://mail.google.com/mail/u/0/#inbox/abc",
            "subject": "Reset password",
            "screenshot": "abcd",
            "screenshot_s3_key": "uploads/email.jpg",
        })
