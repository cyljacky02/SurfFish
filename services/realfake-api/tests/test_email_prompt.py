from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

os.environ.setdefault("AWS_REGION", "us-west-2")
os.environ.setdefault("AWS_DEFAULT_REGION", "us-west-2")
os.environ.setdefault("AWS_EC2_METADATA_DISABLED", "true")


ROOT = Path(__file__).resolve().parents[3]
SRC_ROOT = ROOT / "services" / "realfake-api" / "src"
if str(SRC_ROOT) not in sys.path:
    sys.path.insert(0, str(SRC_ROOT))

pytest.importorskip("tldextract")

from email_prompt import build_email_user_prompt  # noqa: E402
from realfake_runtime import normalize_image_format  # noqa: E402


def test_build_email_user_prompt_includes_core_sections() -> None:
    prompt = build_email_user_prompt(
        provider="gmail",
        page_url="https://mail.google.com/mail/u/0/#inbox/abc",
        sender_name="Example Support",
        sender_email="alerts@example.com",
        subject="Reset password",
        body_text="Click the secure link below to verify your account.",
        links=[{"text": "Reset", "href": "https://example.com/reset"}],
        attachments=["invoice.pdf"],
        warnings=["This message looks dangerous"],
    )
    assert "郵件基本資訊" in prompt
    assert "平台警告" in prompt
    assert "郵件中的連結" in prompt
    assert "附件名稱" in prompt
    assert "郵件正文" in prompt


def test_normalize_image_format_accepts_content_type() -> None:
    assert normalize_image_format("image/jpeg", default="png") == "jpeg"
    assert normalize_image_format("jpg", default="png") == "jpeg"
    assert normalize_image_format("", default="webp") == "webp"
