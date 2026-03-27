---
name: surffish
description: "Detect phishing websites, scam emails, and fraudulent content using the Scamscanner API. Use when the user asks to: check if a URL or website is safe/suspicious/phishing/scam, verify whether a link is dangerous, check if an email is phishing or fraudulent, scan a page for threats. Triggers on phrases like 'is this a scam', 'check this URL', 'is this safe', 'phishing check', 'scan this site', 'is this email legit', 'is this link safe'."
metadata: {"openclaw": {"primaryEnv": "SCAMSCANNER_API_KEY"}}
---

# Surffish

VLM-based phishing and scam detection. The server fetches the page, takes a screenshot, and calls a vision language model to analyze it.

## Authentication

```
X-API-Key: $SCAMSCANNER_API_KEY
Content-Type: application/json
Base URL: $SCAMSCANNER_API_URL
```

## Decision Tree

```
Have a URL?           → POST /analyze
Have email content?   → POST /analyze-email
```

---

## POST /analyze — URL Scan

`screenshot` is optional — if omitted, the server takes its own screenshot.

```bash
# URL only
curl -s -X POST "$SCAMSCANNER_API_URL/analyze" \
  -H "X-API-Key: $SCAMSCANNER_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"url": "https://suspicious-site.com"}'

# URL + screenshot (base64-encoded image)
curl -s -X POST "$SCAMSCANNER_API_URL/analyze" \
  -H "X-API-Key: $SCAMSCANNER_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "url": "https://suspicious-site.com",
    "screenshot": "<base64>",
    "screenshot_format": "png"
  }'
```

**Response:**
```json
{
  "is_phishing": true,
  "risk_level": "HIGH",
  "confidence": 0.94,
  "summary": "...",
  "signals": [{ "title": "...", "detail": "..." }],
  "action": "...",
  "collected_evidence": {
    "final_url": "https://...",
    "redirects": [],
    "external_links": [],
    "external_script_domains": [],
    "iframes": []
  }
}
```

---

## POST /analyze-email — Email Scan

`subject` or `body_text` must be provided. `screenshot` is optional.

```bash
curl -s -X POST "$SCAMSCANNER_API_URL/analyze-email" \
  -H "X-API-Key: $SCAMSCANNER_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "provider": "gmail",
    "page_url": "https://mail.google.com",
    "sender_name": "PayPal Support",
    "sender_email": "noreply@paypa1.com",
    "subject": "Your account has been limited",
    "body_text": "Click here to verify your account immediately...",
    "links": [{"text": "Verify Now", "href": "https://suspicious.com/verify"}],
    "attachments": [],
    "warnings": []
  }'
```

**Response:**
```json
{
  "is_phishing": true,
  "risk_level": "HIGH",
  "confidence": 0.91,
  "summary": "...",
  "signals": [{ "title": "...", "detail": "..." }],
  "action": "..."
}
```

---

## Interpreting Results

| Field | Meaning |
|-------|---------|
| `is_phishing: true` | Detected as threat |
| `risk_level` | `HIGH` / `MEDIUM` / `LOW` |
| `confidence` | 0.0–1.0 |
| `signals` | List of specific scam indicators — always include top 2-3 when reporting |

## Error Handling

- `502` with `"stage": "screenshot"` — server failed to reach the URL; check if the URL is accessible
- `502` with `"stage": "bedrock"` — VLM temporarily unavailable; retry once after 5s
- `502` with `"stage": "parse"` — unexpected model output; retry once
