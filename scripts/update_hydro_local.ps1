$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")
$python = "python"
if (Test-Path ".\.venv\Scripts\python.exe") { $python = ".\.venv\Scripts\python.exe" }
# Conservative 7-day candidate lag, not a guarantee of provider availability.
$day = [DateTime]::UtcNow.AddDays(-7).ToString("yyyy-MM-dd")
& $python -m live_engine.hydro_cli --root data/hydro/latest_model fetch-era5 --day $day --output data/raw/hydro/era5_latest.nc
if ($LASTEXITCODE -ne 0) { Write-Error "Hydrology fetch failed; previous archive manifest retained."; exit 1 }
& $python -m live_engine.hydro_cli --root data/hydro/latest_model validate
if ($LASTEXITCODE -ne 0) { exit 1 }
& $python -m live_engine.hydro_cli --root data/hydro/latest_model export --output google_earth/hydro_live
exit $LASTEXITCODE
