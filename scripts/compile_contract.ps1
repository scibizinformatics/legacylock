# Compiles contracts\DeadMansSwitch.cash into contracts\artifacts\DeadMansSwitch.json
# Needs Node.js (https://nodejs.org, LTS) and internet access for `npm install`.
# Run from the backend folder:
#   powershell -ExecutionPolicy Bypass -File scripts\compile_contract.ps1
$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")

if (-not (Get-Command node -ErrorAction SilentlyContinue)) { throw "Node.js is not installed. Install the LTS version from https://nodejs.org and reopen PowerShell." }
New-Item -ItemType Directory -Force contracts\artifacts | Out-Null

if (-not (Test-Path sidecar\node_modules)) {
    Push-Location sidecar
    npm install
    if ($LASTEXITCODE -ne 0) { Pop-Location; throw "npm install failed" }
    Pop-Location
}

Push-Location sidecar
npx cashc ..\contracts\DeadMansSwitch.cash --output ..\contracts\artifacts\DeadMansSwitch.json
$code = $LASTEXITCODE
Pop-Location
if ($code -ne 0) { throw "cashc failed (exit $code). Send the error text above to Claude." }
Write-Host "OK: artifact written to contracts\artifacts\DeadMansSwitch.json"
