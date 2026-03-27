param(
    [switch]$SkipSamBuild
)

$ErrorActionPreference = "Stop"
$repoRoot = Split-Path -Parent $PSScriptRoot

function Get-PythonVersionString {
    try {
        return (& python --version 2>&1)
    }
    catch {
        return ""
    }
}

Push-Location $repoRoot
try {
    pytest services/scan-platform/tests -q
    pytest services/realfake-api/tests -q

    node --check apps/firefox-extension/background.js
    node --check apps/firefox-extension/content-script.js
    node --check apps/firefox-extension/popup.js

    Push-Location infra/platform-cdk
    try {
        npm run build -- --noEmit
    }
    finally {
        Pop-Location
    }

    if (-not $SkipSamBuild) {
        Push-Location services/realfake-api
        try {
            $pythonVersion = Get-PythonVersionString
            $dockerAvailable = $null -ne (Get-Command docker -ErrorAction SilentlyContinue)

            if ($pythonVersion -match "^Python 3\\.12\\.") {
                sam build
            }
            elseif ($dockerAvailable) {
                sam build --use-container
            }
            else {
                Write-Warning "Skipping 'sam build' because python3.12 and Docker are both unavailable in this environment."
            }
        }
        finally {
            Pop-Location
        }
    }
}
finally {
    Pop-Location
}
