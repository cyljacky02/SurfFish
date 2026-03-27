# SurfFish Firefox Extension

This folder contains a Firefox WebExtension that can be loaded temporarily for local testing.

It does three things:

- Automatically sends the current page URL plus a locally preprocessed DOM feature payload to the backend for the first-layer check
- Shows a `LOW`, `MED`, `HI`, or `ERR` badge on the browser toolbar button
- Displays an in-page risk banner and a more detailed result view in the popup
- Lets the user request a detailed check that uploads raw DOM HTML and a stitched full-page screenshot after consent
- Supports Chinese and English UI, plus a URL whitelist that skips future scans for trusted pages

The first-layer check is privacy-oriented:

- Extension first-layer scan sends `source_url` plus SpecularNet-ready graph/domain features
- Raw HTML and screenshots stay local until the user explicitly allows a detailed check

If you replace the formal SpecularNet preprocessing assets, regenerate the browser bundle:

```powershell
.\.assetgen-venv\Scripts\python.exe services\scan-platform\scripts\export_extension_preprocess_assets.py `
  --input-root packages\specularnet-assets `
  --output apps\firefox-extension\assets\specularnet_preprocess_assets.json
```

## 1. Start the Backend API First

The extension now targets the monorepo `scan_platform` service.

1. Start from the monorepo root.
2. Point `SCAN_PLATFORM_WORKSPACE_ROOT` at that root so runtime assets resolve correctly.
3. Set a local API key for the backend and extension settings.
4. Launch the API with the service package on the app path.

```bash
$env:SCAN_PLATFORM_WORKSPACE_ROOT=(Get-Location).Path
$env:SCAN_PLATFORM_API_KEY="replace-with-a-local-dev-key"
uvicorn scan_platform.api.main:app --app-dir services/scan-platform --host 127.0.0.1 --port 8000
```

## 2. Load the Extension in Firefox

1. Open `about:debugging`
2. Go to `This Firefox`
3. Click `Load Temporary Add-on...`
4. Select `manifest.json` from this folder

## 3. Adjust the Settings

After loading the extension, click the extension icon or open the options page.

Available settings:

- `API Base URL`
  Default: `http://127.0.0.1:8000`
- `Interface Language`
  Switch between Traditional Chinese and English
- `Auto scan page loads`
  Automatically scan pages after loading
- `Show in-page banner`
  Show a risk card in the top-right corner of the webpage
- `Detailed screenshot permission`
  Choose whether full-page screenshots may be uploaded `Always` or once per browser `Session`
- `Allow insecure upstream fetch`
  Tell the backend to ignore TLS certificate problems during scanning

## File Overview

- `manifest.json`
  Firefox extension manifest
- `background.js`
  Automatic scanning, badge updates, and background state management
- `content-script.js`
  In-page risk banner rendering
- `popup.html` and `popup.js`
  Toolbar popup UI
- `options.html` and `options.js`
  Extension settings page

