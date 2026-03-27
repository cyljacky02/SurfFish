# Scamscanner API — Full Field Reference

## POST /analyze — Request Fields

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `url` | string | Yes | URL to analyze (http/https; bare domain also accepted) |
| `screenshot` | string | No | Base64-encoded screenshot. If omitted, server takes its own. |
| `screenshot_format` | string | No | `"png"` (default) \| `"jpeg"` \| `"webp"` |

## POST /analyze-email — Request Fields

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `provider` | string | No | `"gmail"` (default) |
| `page_url` | string | Yes | URL of the mail client (e.g. `https://mail.google.com`) |
| `sender_name` | string | No | Display name of sender |
| `sender_email` | string | No | Sender email address |
| `subject` | string | No* | Email subject (*subject or body_text required) |
| `body_text` | string | No* | Plain text email body |
| `links` | array | No | `[{"text": "...", "href": "..."}]` |
| `attachments` | array | No | List of attachment filenames |
| `warnings` | array | No | Pre-detected warnings to pass as context |
| `screenshot` | string | No | Base64-encoded screenshot of the email |
| `screenshot_format` | string | No | `"jpeg"` (default) \| `"png"` |

## Response Fields (both endpoints)

| Field | Type | Description |
|-------|------|-------------|
| `is_phishing` | bool | Final verdict |
| `risk_level` | string | `"HIGH"` \| `"MEDIUM"` \| `"LOW"` |
| `confidence` | float | 0.0–1.0 |
| `summary` | string | One-sentence conclusion |
| `signals` | array | `[{"title": "...", "detail": "..."}]` — specific scam indicators |
| `action` | string | What the user should do now |
| `collected_evidence` | object | `/analyze`: redirects, final_url, external_links, scripts, iframes. `/analyze-email`: provider, sender, subject, links. |
