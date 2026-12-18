$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")
$python = "python"
if (Test-Path ".\.venv\Scripts\python.exe") { $python = ".\.venv\Scripts\python.exe" }
& $python -m live_engine.update_scheduler fetch-cams-latest data/raw/cams/latest.grib
if ($LASTEXITCODE -ne 0) { Write-Error "CAMS refresh failed. Previous validated manifest retained."; exit 1 }
& $python -m live_engine.update_scheduler validate
if ($LASTEXITCODE -ne 0) { exit 1 }
& $python -m live_engine.update_scheduler export
exit $LASTEXITCODE
