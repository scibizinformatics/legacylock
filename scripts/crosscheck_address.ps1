# Compares the Python redeem-script derivation with the official CashScript SDK.
# Run AFTER compile_contract.ps1, from the backend folder:
#   powershell -ExecutionPolicy Bypass -File scripts\crosscheck_address.ps1
$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")
$art = "contracts\artifacts\DeadMansSwitch.json"
if (-not (Test-Path $art)) { throw "Artifact not found. Run scripts\compile_contract.ps1 first." }
if (-not (Test-Path sidecar\node_modules)) { Push-Location sidecar; npm install; Pop-Location }

$py = (python scripts\derive_address.py --artifact $art `
    --owner-pkh 751e76e8199196d454941c45d1b3a323f1433bd6 `
    --beneficiary-pkh 0202020202020202020202020202020202020202 `
    --recovery-pkh 0303030303030303030303030303030303030303 `
    --period-seconds 600 --amount 100000 --miner-fee 1000) | Out-String
if ($LASTEXITCODE -ne 0) { throw "Python derivation failed" }

$tmp = Join-Path $env:TEMP "dms_derived.json"
[System.IO.File]::WriteAllText($tmp, $py)          # UTF-8 without BOM
$js = (node sidecar\derive_address.mjs $art $tmp) | Out-String
if ($LASTEXITCODE -ne 0) { throw "SDK derivation failed" }

$a = ($py | ConvertFrom-Json).redeem_script
$b = ($js | ConvertFrom-Json).redeem_script
if ($a -eq $b) { Write-Host "MATCH: redeem scripts are identical" -ForegroundColor Green }
else { Write-Host "MISMATCH" -ForegroundColor Red; Write-Host "python: $a"; Write-Host "sdk:    $b"; exit 1 }
