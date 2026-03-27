# Upstream Adopt Mapping

This batch adopts selected pieces from upstream `Scamscanner` `5c233de..3587eb6` into the current privacy-first platform.

## Adopted Now

- `apps/firefox-extension/content-script.js`
  - Adopt Gmail message extraction, Gmail assistant panel, dual consent copy, and reading-pane crop metadata.
- `apps/firefox-extension/popup.{html,js,css}` and `apps/firefox-extension/i18n.js`
  - Adopt Gmail popup entrypoint, exact-page whitelist action, and clearer verdict-source explanation.
- `RealFake/email_prompt.py`
  - Adopt into `services/realfake-api/src/email_prompt.py`.
- `RealFake/server.py` email route shape
  - Adapt into `services/realfake-api/src/handlers/api.py` as `POST /analyze-email`.

## Partially Adopted

- `collector/`
  - Only the idea of dedicated artifact manifests and richer runtime separation influenced this batch.
  - No collector runtime, browser pipeline, or fetch-url route was ported.
- Upstream threat database UI
  - Reframed into compact reason chips instead of detailed `Threat DB` / `DB Matches` rows.

## Explicitly Not Adopted

- Upstream monolithic backend routes under `backend/app/routes.py`
  - Rejected in favor of `scan_platform` job-based API and worker flow.
- Upstream first-layer raw `URL + DOM` submission
  - Rejected because the current first layer remains DOM-feature based and privacy-first.
- `chrome_extension/`
  - Deferred entirely for this batch.
- Upstream blocked-page interstitial flow
  - Deferred because the current branch does not yet implement that overlay.

## Current Landing Points

- Gmail email checks now flow through:
  - Firefox extension Gmail extraction
  - `services/scan-platform` `POST /v1/jobs/email-check`
  - `extension_email_check` worker processing
  - `services/realfake-api` `POST /analyze-email`
- Website scans remain:
  - DOM-feature first layer
  - consent-gated full HTML plus screenshot full check
