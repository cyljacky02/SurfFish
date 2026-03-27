from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pytest
from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import sync_playwright


REPO_ROOT = Path(__file__).resolve().parents[3]
LEGACY_SCORER_ROOT = REPO_ROOT / "packages" / "legacy-dom-scorer"
if str(LEGACY_SCORER_ROOT) not in sys.path:
    sys.path.insert(0, str(LEGACY_SCORER_ROOT))


TEST_URL = "https://example.com/login"
TEST_HTML = """<!DOCTYPE html>
<html lang="en">
  <head>
    <meta charset="utf-8" />
    <title>Secure Login</title>
    <script src="/app.js"></script>
    <script>window.inlineBoot = true;</script>
  </head>
  <body>
    <!-- login-card -->
    <main id="root">
      <section class="hero">
        <div class="card" data-suspicious="1">
          <form action="/session" method="post">
            <label for="user-email">Email</label>
            <input id="user-email" name="email" type="email" placeholder="name@example.com" autocomplete="email" />
            <label for="user-pass">Password</label>
            <input id="user-pass" name="password" type="password" placeholder="Password" />
            <button type="submit" class="primary">Continue</button>
          </form>
          <a href="/help" aria-describedby="help-copy">Need help?</a>
          <iframe src="/widget"></iframe>
        </div>
      </section>
    </main>
  </body>
</html>
"""


def _load_extension_assets() -> dict:
    return json.loads(
        (REPO_ROOT / "apps" / "firefox-extension" / "assets" / "specularnet_preprocess_assets.json").read_text(
            encoding="utf-8"
        )
    )


def _load_extension_script() -> str:
    return (REPO_ROOT / "apps" / "firefox-extension" / "specularnet-preprocess.js").read_text(encoding="utf-8")


def _build_python_graph(html_content: str) -> dict:
    try:
        from legacy_dom_scorer.preprocessor import URLPreprocessor  # noqa: WPS433
    except Exception as exc:  # pragma: no cover - environment-specific skip
        pytest.skip(f"Scamscanner preprocessing runtime unavailable: {exc}")

    preprocessor = URLPreprocessor(
        word2vec_tree_path=str(REPO_ROOT / "packages" / "specularnet-assets" / "word2vec_dom_tree.model"),
        word2vec_domain_path=str(REPO_ROOT / "packages" / "specularnet-assets" / "word2vec_domain_name.model"),
        tags_path=str(REPO_ROOT / "packages" / "specularnet-assets" / "tags_html.pickle"),
        attrs_path=str(REPO_ROOT / "packages" / "specularnet-assets" / "attributes_html.pickle"),
        save_raw_html=False,
        raw_html_dir=str(REPO_ROOT / "tmp" / "scan_platform_html"),
    )
    return preprocessor.process_html(html_content, source_url=TEST_URL, with_domain=True, debug=True)


def _build_browser_graph() -> tuple[dict, str]:
    asset_payload = _load_extension_assets()
    script_source = _load_extension_script()

    def fulfill_test_route(route) -> None:
        url = route.request.url
        if url == TEST_URL:
            route.fulfill(status=200, content_type="text/html; charset=utf-8", body=TEST_HTML)
            return
        if url == "https://example.com/app.js":
            route.fulfill(status=200, content_type="application/javascript", body="window.scriptLoaded = true;")
            return
        if url == "https://example.com/widget":
            route.fulfill(
                status=200,
                content_type="text/html; charset=utf-8",
                body="<html><body><div id='widget-root'>Support Widget</div></body></html>",
            )
            return
        route.abort()

    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch()
            page = browser.new_page()
            page.route("**/*", fulfill_test_route)
            page.add_init_script(f"window.__SURFPHISH_TEST_ASSET_PAYLOAD = {json.dumps(asset_payload)};")
            page.goto(TEST_URL, wait_until="domcontentloaded")
            page.add_script_tag(content=script_source)
            payload = page.evaluate(
                """async () => {
                  return await window.SurfFishSpecularnetPreprocess.buildDomFeaturePayload();
                }"""
            )
            html_snapshot = page.content()
            browser.close()
    except PlaywrightError as exc:  # pragma: no cover - environment-specific skip
        pytest.skip(f"Playwright browser runtime unavailable: {exc}")

    assert payload["preprocessStatus"] == "ok", payload
    return {
        "node_feature": np.asarray(payload["nodeFeature"], dtype=np.float32),
        "edge_index": np.asarray(payload["edgeIndex"], dtype=np.int64),
        "domain": np.asarray(payload["domain"], dtype=np.float32),
        "len_domain": int(payload["lenDomain"]),
        "feature_stats": payload.get("featureStats") or {},
    }, html_snapshot


def test_extension_dom_preprocess_matches_python_runtime() -> None:
    browser_graph, html_snapshot = _build_browser_graph()
    python_graph = _build_python_graph(html_snapshot)

    assert browser_graph["node_feature"].shape == python_graph["node_feature"].shape
    assert browser_graph["edge_index"].shape == python_graph["edge_index"].shape
    assert browser_graph["domain"].shape == python_graph["domain"].shape
    assert browser_graph["len_domain"] == int(python_graph["len_domain"])

    np.testing.assert_allclose(browser_graph["node_feature"], python_graph["node_feature"], rtol=1e-6, atol=1e-6)
    np.testing.assert_array_equal(browser_graph["edge_index"], python_graph["edge_index"])
    np.testing.assert_allclose(browser_graph["domain"], python_graph["domain"], rtol=1e-6, atol=1e-6)

    debug = python_graph.get("debug") or {}
    stats = browser_graph["feature_stats"]
    assert stats.get("nodeCountWithDummy") == debug.get("node_count_with_dummy")
    assert stats.get("edgeCount") == debug.get("edge_count")
    assert stats.get("domainTokenCount") == debug.get("domain_token_count")

