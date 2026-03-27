from __future__ import annotations

import contextlib
import tempfile
import time
from pathlib import Path

from .browser_runtime import analyze_html, classify_final_status
from ..config import Settings
from ..types import BrowserCollectionResult


class BrowserCollectionUnavailable(RuntimeError):
    """Raised when the browser collector cannot run."""


class PlaywrightBrowserCollector:
    def __init__(self, *, settings: Settings):
        self.settings = settings

    @staticmethod
    def _wait_for_dom_stability(page, *, timeout_seconds: int) -> int:
        deadline = time.monotonic() + min(timeout_seconds, 5)
        stable_count = 0
        last_signature = None
        while time.monotonic() < deadline:
            ready_state, tag_count, text_count = page.evaluate(
                """() => {
                    const body = document.body;
                    const text = body ? body.innerText || "" : "";
                    return [document.readyState, document.getElementsByTagName('*').length, text.trim().length];
                }"""
            )
            signature = (ready_state, int(tag_count), int(text_count))
            if ready_state in {"interactive", "complete"} and signature == last_signature:
                stable_count += 1
                if stable_count >= 3:
                    break
            else:
                stable_count = 1 if ready_state in {"interactive", "complete"} else 0
                last_signature = signature
            page.wait_for_timeout(250)
        return int(max(0.0, deadline - time.monotonic()) * 1000)

    def collect(self, *, url: str, hardened: bool = False) -> BrowserCollectionResult:
        try:
            from playwright.sync_api import sync_playwright
        except Exception as exc:  # noqa: BLE001
            raise BrowserCollectionUnavailable("playwright is not available.") from exc

        network_events: list[dict] = []
        network_summary = {
            "request_total": 0,
            "request_failed": 0,
            "xhr_fetch_total": 0,
            "script_request_total": 0,
            "websocket_seen": False,
        }
        timeout_ms = self.settings.browser_timeout_seconds * 1000

        with sync_playwright() as playwright:
            launch_args = [
                "--disable-blink-features=AutomationControlled",
                "--no-default-browser-check",
                "--disable-dev-shm-usage",
            ]
            if hardened:
                launch_args.extend(
                    [
                        "--disable-features=IsolateOrigins,site-per-process",
                        "--disable-web-security",
                    ]
                )

            browser = playwright.chromium.launch(headless=self.settings.browser_headless, args=launch_args)
            context = browser.new_context(ignore_https_errors=False, locale="en-US")
            page = context.new_page()

            def on_request(request):
                network_summary["request_total"] += 1
                if request.resource_type in {"xhr", "fetch"}:
                    network_summary["xhr_fetch_total"] += 1
                if request.resource_type == "script":
                    network_summary["script_request_total"] += 1
                network_events.append(
                    {
                        "event": "request",
                        "url": request.url,
                        "method": request.method,
                        "resource_type": request.resource_type,
                    }
                )

            def on_response(response):
                with contextlib.suppress(Exception):
                    network_events.append(
                        {
                            "event": "response",
                            "url": response.url,
                            "status": response.status,
                            "resource_type": response.request.resource_type,
                        }
                    )

            def on_request_failed(request):
                network_summary["request_failed"] += 1
                network_events.append(
                    {
                        "event": "request_failed",
                        "url": request.url,
                        "resource_type": request.resource_type,
                    }
                )

            def on_websocket(websocket):
                network_summary["websocket_seen"] = True
                network_events.append({"event": "websocket", "url": websocket.url})

            page.on("request", on_request)
            page.on("response", on_response)
            page.on("requestfailed", on_request_failed)
            page.on("websocket", on_websocket)

            response = None
            trace_bytes = None
            with tempfile.TemporaryDirectory(prefix="scan-platform-trace-") as temp_dir:
                trace_path = Path(temp_dir) / "trace.zip"
                context.tracing.start(screenshots=True, snapshots=True)
                started = time.perf_counter()
                try:
                    response = page.goto(url, wait_until="domcontentloaded", timeout=timeout_ms)
                    with contextlib.suppress(Exception):
                        page.wait_for_load_state("load", timeout=min(timeout_ms, 8000))
                    settle_ms = self._wait_for_dom_stability(page, timeout_seconds=self.settings.browser_timeout_seconds)
                    html = page.content()
                    screenshot_bytes = page.screenshot(full_page=True, type="png")
                finally:
                    with contextlib.suppress(Exception):
                        context.tracing.stop(path=str(trace_path))
                    if trace_path.exists():
                        trace_bytes = trace_path.read_bytes()

            elapsed_ms = int((time.perf_counter() - started) * 1000)
            content_type = None
            status_code = None
            if response is not None:
                with contextlib.suppress(Exception):
                    status_code = response.status
                with contextlib.suppress(Exception):
                    content_type = response.headers.get("content-type")
            final_signals = analyze_html(html)
            collection_status, collection_reason = classify_final_status(
                status_code=status_code,
                content_type=content_type,
                html=html,
                signals=final_signals,
            )

            nav_entry = None
            with contextlib.suppress(Exception):
                nav_entry = page.evaluate(
                    """() => {
                        const nav = performance.getEntriesByType('navigation')[0];
                        if (!nav) return null;
                        return {
                            navigation_ms: nav.duration,
                            domcontentloaded_ms: nav.domContentLoadedEventEnd,
                            load_ms: nav.loadEventEnd
                        };
                    }"""
                )

            final_url = page.url
            browser.close()
            timings = {
                "elapsed_ms": elapsed_ms,
                "settle_ms": settle_ms,
            }
            if isinstance(nav_entry, dict):
                timings.update(nav_entry)
            return BrowserCollectionResult(
                requested_url=url,
                final_url=final_url,
                html=html,
                status_code=status_code,
                content_type=content_type,
                screenshot_bytes=screenshot_bytes,
                screenshot_content_type="image/png",
                screenshot_filename="full-page.png",
                collection_status=collection_status.value if hasattr(collection_status, "value") else str(collection_status),
                collection_reason=collection_reason.value if hasattr(collection_reason, "value") else str(collection_reason),
                network_summary=network_summary,
                network_events=network_events,
                timings=timings,
                trace_bytes=trace_bytes,
            )
