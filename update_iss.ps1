# Run from extracted Google Earth updater folder. Never automatically resume a paused provider.
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
py -m live_engine.satellite_live_cli refresh --group stations
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
py -m live_engine.satellite_live_cli export --group stations --id 25544 --minutes 100 --out google_earth/iss.kmz
exit $LASTEXITCODE
