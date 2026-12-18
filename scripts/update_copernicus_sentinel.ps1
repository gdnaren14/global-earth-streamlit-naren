# Set CDSE_CLIENT_ID and CDSE_CLIENT_SECRET securely before running.
param([Parameter(Mandatory=$true)][double[]]$Bbox)
$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")
$python = "python"
if (Test-Path ".\.venv\Scripts\python.exe") { $python = ".\.venv\Scripts\python.exe" }
& $python -m live_engine.copernicus_sentinel refresh --bbox $Bbox --days 7 --size 512
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
& $python -m live_engine.copernicus_sentinel export
exit $LASTEXITCODE
