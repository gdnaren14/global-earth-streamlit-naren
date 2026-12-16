$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")
python -m live_engine.geophys_cli refresh --layer earthquakes kp wind mag aurora
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
python -m live_engine.geophys_cli export
exit $LASTEXITCODE
