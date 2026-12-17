# Copies the updated files into your backend folder.
# Run from the backend folder (the one containing manage.py):
#   powershell -ExecutionPolicy Bypass -File Security-Update\Apply-Update.ps1
$ErrorActionPreference = "Stop"
$dest = (Get-Location).Path
if (-not (Test-Path (Join-Path $dest "manage.py"))) { throw "Run this from the backend folder (manage.py not found in $dest)." }
Copy-Item -Path (Join-Path $PSScriptRoot "files\*") -Destination $dest -Recurse -Force
Write-Host "Update applied to $dest" -ForegroundColor Green
Get-ChildItem -Path (Join-Path $PSScriptRoot "files") -Recurse -File | ForEach-Object { "  " + $_.FullName.Substring((Join-Path $PSScriptRoot "files").Length + 1) }
