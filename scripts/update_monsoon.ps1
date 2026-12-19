$ErrorActionPreference = "Stop"
Set-Location (Split-Path $PSScriptRoot -Parent)
python -m live_engine.update_scheduler fetch-noaa
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
python -m live_engine.monsoon_monitor export --region global --out google_earth/monsoon/global_monsoon.kmz
exit $LASTEXITCODE
