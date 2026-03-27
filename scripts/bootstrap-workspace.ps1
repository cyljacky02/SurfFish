param(
    [switch]$InstallPlaywright
)

$ErrorActionPreference = "Stop"
$repoRoot = Split-Path -Parent $PSScriptRoot

Push-Location $repoRoot
try {
    python -m pip install -r requirements-workspace.txt

    npm install --prefix apps/realfaker-web
    npm install --prefix infra/platform-cdk

    if ($InstallPlaywright) {
        python -m playwright install chromium
    }
}
finally {
    Pop-Location
}
