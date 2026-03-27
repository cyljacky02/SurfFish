from __future__ import annotations

import re
from typing import Any

from bs4 import BeautifulSoup


RENDER_HTTP_STATUSES = {202, 401, 403, 407, 409, 425, 429, 500, 502, 503, 504}
CHALLENGE_HTTP_STATUSES = {401, 403, 407, 429}
CHALLENGE_TITLE_MARKERS = (
    "just a moment",
    "attention required",
    "verify you are human",
    "security check",
    "checking your browser",
)
REDIRECT_STUB_TITLE_MARKERS = (
    "301 moved permanently",
    "302 found",
    "moved permanently",
    "object moved",
    "redirecting",
)
CHALLENGE_TEXT_MARKERS = (
    "verify you are human",
    "checking your browser",
    "enable javascript and cookies to continue",
    "please stand by while we are checking your browser",
    "sorry, you have been blocked",
    "attention required",
    "security check",
    "please complete the security check",
    "press and hold",
)
CHALLENGE_DOM_MARKERS = (
    "cf-browser-verification",
    "cf-challenge",
    "challenge-form",
    "challenge-running",
    "cf-please-wait",
    "ray id",
)
WIDGET_HINTS = {
    "turnstile": {
        "classes": (".cf-turnstile", "[name='cf-turnstile-response']"),
        "script_substrings": ("challenges.cloudflare.com/turnstile",),
    },
    "recaptcha": {
        "classes": (".g-recaptcha", "[name='g-recaptcha-response']"),
        "script_substrings": ("google.com/recaptcha/api.js", "recaptcha.net/recaptcha/api.js"),
    },
    "hcaptcha": {
        "classes": (".h-captcha", "[name='h-captcha-response']"),
        "script_substrings": ("js.hcaptcha.com/1/api.js", "hcaptcha.com"),
    },
}


def is_html_content_type(content_type: str | None) -> bool:
    if not content_type:
        return True
    lowered = content_type.lower()
    return "text/html" in lowered or "application/xhtml" in lowered


def analyze_html(html: str) -> dict[str, Any]:
    soup = BeautifulSoup(html or "", "html.parser")
    title = soup.title.string.strip() if soup.title and soup.title.string else None
    tags = soup.find_all(True)
    text_content = " ".join(soup.get_text(" ", strip=True).split())
    lowered = (html or "").lower()
    title_lowered = (title or "").strip().lower()
    text_lowered = text_content.lower()
    script_srcs = [str(script.get("src", "")).lower() for script in soup.find_all("script") if script.get("src")]

    embedded_widget_signals: list[str] = []
    for provider, config in WIDGET_HINTS.items():
        selector_match = any(soup.select(selector) for selector in config["classes"])
        script_match = any(any(marker in src for marker in config["script_substrings"]) for src in script_srcs)
        if selector_match or script_match:
            embedded_widget_signals.append(provider)

    anti_bot_signals: list[str] = []
    has_challenge_title = any(marker in title_lowered for marker in CHALLENGE_TITLE_MARKERS)
    has_challenge_text = any(marker in text_lowered for marker in CHALLENGE_TEXT_MARKERS)
    has_challenge_dom = any(marker in lowered for marker in CHALLENGE_DOM_MARKERS)
    sparse_gate_like = len(text_content) <= 256 and len(tags) <= 120
    generic_title = title is None or title_lowered in CHALLENGE_TITLE_MARKERS

    if has_challenge_dom and (sparse_gate_like or generic_title):
        anti_bot_signals.append("challenge_dom")
    if has_challenge_title:
        anti_bot_signals.append("challenge_title")
    if has_challenge_text and (sparse_gate_like or generic_title):
        anti_bot_signals.append("challenge_text")
    if any(signal in embedded_widget_signals for signal in ("turnstile", "recaptcha", "hcaptcha")) and (
        sparse_gate_like and (has_challenge_text or generic_title)
    ):
        anti_bot_signals.append("challenge_widget_gate")

    return {
        "page_title": title,
        "text_char_count": len(text_content),
        "tag_count": len(tags),
        "script_count": len(soup.find_all("script")),
        "form_count": len(soup.find_all("form")),
        "input_count": len(soup.find_all("input")),
        "iframe_count": len(soup.find_all("iframe")),
        "anchor_count": len(soup.find_all("a")),
        "meta_refresh": any((meta.get("http-equiv") or "").lower() == "refresh" for meta in soup.find_all("meta")),
        "anti_bot_signals": anti_bot_signals,
        "embedded_widget_signals": embedded_widget_signals,
    }


def infer_challenge_reasons(*, status_code: int | None, signals: dict[str, Any]) -> list[str]:
    reasons = list(signals.get("anti_bot_signals") or [])
    if status_code in CHALLENGE_HTTP_STATUSES:
        reasons.append(f"http-status-{status_code}")
    if int(signals.get("text_char_count", 0)) <= 32 and int(signals.get("script_count", 0)) >= 5:
        reasons.append("low-text-script-shell")
    if bool(signals.get("meta_refresh")) and int(signals.get("text_char_count", 0)) < 256:
        reasons.append("meta-refresh-interstitial")
    if str(signals.get("page_title") or "").strip() == "" and int(signals.get("script_count", 0)) >= 8:
        reasons.append("empty-title-script-heavy")
    deduped: list[str] = []
    for reason in reasons:
        if reason not in deduped:
            deduped.append(reason)
    return deduped


def classify_final_status(
    *,
    status_code: int | None,
    content_type: str | None,
    html: str,
    signals: dict[str, Any],
) -> tuple[str, str]:
    if not html.strip():
        return "fetch_failed", "empty_body"
    if not is_html_content_type(content_type):
        return "non_html", "non_html"
    challenge_reasons = infer_challenge_reasons(status_code=status_code, signals=signals)
    if status_code in CHALLENGE_HTTP_STATUSES:
        return "blocked", "blocked_status"
    if challenge_reasons:
        return "challenge", "challenge"
    return "success", "none"
