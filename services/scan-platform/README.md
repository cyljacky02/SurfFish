# Scan Platform

`services/scan-platform` is the backend-first service layer for the hybrid AWS deployment.

## What it includes
- `scan_platform.api`: FastAPI service for sync DOM scans, presigned uploads, async job creation, job polling, and feedback storage.
- `scan_platform.worker`: SQS-driven worker for `extension_full_scan`, `url_scan`, and hardened retry jobs.
- `services/scan-platform/scan_platform/services`: AWS storage adapters, blacklist lookup, DOM scoring, visual-analyzer invocation, and Playwright browser collection.
- `services/scan-platform/runtime_inventory.md`: explicit list of missing model/runtime artifacts that still need packaging work.

## API routes
- `GET /health`
- `POST /v1/scans/dom`
- `POST /v1/scans/dom-features`
- `POST /v1/uploads/presign`
- `POST /v1/jobs/full-scan`
- `POST /v1/jobs/email-check`
- `POST /v1/jobs/url-scan`
- `GET /v1/jobs/{job_id}`
- `POST /v1/feedback`
- `GET /v1/admin/feedback`
- `GET /v1/admin/feedback/{feedback_id}`

## Key env vars
- `AWS_REGION=us-west-2`
- `SCAN_PLATFORM_ARTIFACTS_BUCKET`
- `SCAN_PLATFORM_JOBS_TABLE`
- `SCAN_PLATFORM_FEEDBACK_TABLE`
- `SCAN_PLATFORM_SCAN_QUEUE_URL`
- `SCAN_PLATFORM_HARDENED_SCAN_QUEUE_URL`
- `SCAN_PLATFORM_BLACKLIST_LOOKUP_TABLE`
- `SCAN_PLATFORM_EMAIL_JOBS_PREFIX`
- `SCAN_PLATFORM_EMAIL_JOB_TTL_SECONDS`
- `SCAN_PLATFORM_VISUAL_ANALYZER_MODE`
- `SCAN_PLATFORM_VISUAL_ANALYZER_LAMBDA`
- `SCAN_PLATFORM_VISUAL_ANALYZER_API_URL`
- `SCAN_PLATFORM_EMAIL_ANALYZER_MODE`
- `SCAN_PLATFORM_EMAIL_ANALYZER_LAMBDA`
- `SCAN_PLATFORM_EMAIL_ANALYZER_API_URL`
- `SCAN_PLATFORM_API_KEY`
- `SCAN_PLATFORM_SCORER_MODEL_PATH`
- `SCAN_PLATFORM_SCORER_ASSETS_BUCKET`
- `SCAN_PLATFORM_SCORER_ASSETS_PREFIX`

## Local validation
```powershell
pytest services/scan-platform/tests -q
python -m compileall services/scan-platform/scan_platform packages/legacy-dom-scorer
```

## Local startup
```powershell
$env:SCAN_PLATFORM_WORKSPACE_ROOT=(Get-Location).Path
$env:SCAN_PLATFORM_API_KEY="replace-with-a-local-dev-key"
uvicorn scan_platform.api.main:app --app-dir services/scan-platform --host 127.0.0.1 --port 8000
```

## Uploading scorer assets to S3
```powershell
python services\scan-platform\scripts\upload_runtime_assets.py `
  --bucket <bucket-name> `
  --prefix runtime-assets `
  --profile hackathon `
  --model <path-to-epoch=4-step=6525.ckpt> `
  --word2vec-tree <path-to-word2vec_dom_tree.model> `
  --word2vec-domain <path-to-word2vec_domain_name.model> `
  --tags <path-to-tags_html.pickle> `
  --attrs <path-to-attributes_html.pickle>
```

## Exporting extension preprocessing assets
```powershell
.\.assetgen-venv\Scripts\python.exe services\scan-platform\scripts\export_extension_preprocess_assets.py `
  --input-root packages\specularnet-assets `
  --output apps\firefox-extension\assets\specularnet_preprocess_assets.json
```

## Notes
- The sync extension path now supports a privacy-oriented first layer where the extension can send SpecularNet-ready DOM features instead of raw HTML.
- The sync extension path uses `SpecularNet OR blacklist` to recommend Full Scan.
- The async web path is browser-first and can escalate to the hardened queue on challenge or blocked pages.
- The current MVP protects API routes with a shared `X-API-Key` instead of Cognito because the Event Engine environment cannot provide the domain and certificate flow needed for an HTTPS ALB listener.
- If the scorer checkpoint or preprocessing assets are not baked into the image, the service now supports pulling them from S3 at runtime via `SCAN_PLATFORM_SCORER_ASSETS_BUCKET` and `SCAN_PLATFORM_SCORER_ASSETS_PREFIX`.
