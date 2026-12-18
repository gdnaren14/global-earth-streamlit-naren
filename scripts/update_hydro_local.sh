#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
DAY="$(python -c 'from datetime import datetime,timezone,timedelta;print((datetime.now(timezone.utc)-timedelta(days=7)).date())')"
python -m live_engine.hydro_cli --root data/hydro/latest_model fetch-era5 --day "$DAY" --output data/raw/hydro/era5_latest.nc
python -m live_engine.hydro_cli --root data/hydro/latest_model validate
python -m live_engine.hydro_cli --root data/hydro/latest_model export --output google_earth/hydro_live
