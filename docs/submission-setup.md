# Submission Setup

Use these files as the public-safe configuration starting point:

- `services/scan-platform/.env.example`
- `apps/realfaker-web/.env.example`

## Backend

Required for local startup:

- `SCAN_PLATFORM_WORKSPACE_ROOT`
- `SCAN_PLATFORM_API_KEY`

Recommended:

- `SCAN_PLATFORM_ALLOWED_ORIGINS`
- `AWS_REGION`

Example:

```powershell
$env:SCAN_PLATFORM_WORKSPACE_ROOT=(Get-Location).Path
$env:SCAN_PLATFORM_API_KEY="replace-with-a-strong-shared-key"
uvicorn scan_platform.api.main:app --app-dir services/scan-platform --host 127.0.0.1 --port 8000
```

## Frontend

Set these before running `apps/realfaker-web`:

- `VITE_API_BASE_URL`
- `VITE_API_KEY`

Those values should point at the backend above and reuse the same shared key.

## Notes

- The repo no longer contains a committed fallback API key.
- Historical archives and the full research snapshot are stored in `../kiro_hackathon_2026_attic/`, outside the submission repo.
