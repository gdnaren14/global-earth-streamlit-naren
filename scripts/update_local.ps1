$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")
python -m live_engine.update_scheduler fetch-noaa
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
python -m live_engine.update_scheduler events
if ($LASTEXITCODE -ne 0) { Write-Warning "One or more event feeds failed; previous local cache retained." }
python -m live_engine.update_scheduler export
exit $LASTEXITCODE
