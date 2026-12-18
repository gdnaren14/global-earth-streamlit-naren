$ErrorActionPreference = "Stop"
Set-Location (Split-Path $PSScriptRoot -Parent)
python -m live_engine.satellite_cli refresh --layer all --workers 2
$refreshStatus = $LASTEXITCODE
python -m live_engine.satellite_cli export
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
exit $refreshStatus
