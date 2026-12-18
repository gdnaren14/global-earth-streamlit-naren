$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")
$python = "python"
if (Test-Path ".\.venv\Scripts\python.exe") { $python = ".\.venv\Scripts\python.exe" }
& $python -m live_engine.timeline_cli --root data/timeline/latest_forecast fetch-noaa-latest --leads 0,6,12,18,24
if ($LASTEXITCODE -ne 0) { Write-Error "No complete forecast cycle; previous archive index retained."; exit 1 }
& $python -m live_engine.timeline_cli --root data/timeline/latest_forecast validate
if ($LASTEXITCODE -ne 0) { exit 1 }
& $python -m live_engine.timeline_cli --root data/timeline/latest_forecast export --layer wind --output google_earth/timeline_live
exit $LASTEXITCODE
