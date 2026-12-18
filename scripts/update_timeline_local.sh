#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
python -m live_engine.timeline_cli --root data/timeline/latest_forecast fetch-noaa-latest --leads 0,6,12,18,24
python -m live_engine.timeline_cli --root data/timeline/latest_forecast validate
python -m live_engine.timeline_cli --root data/timeline/latest_forecast export --layer wind --output google_earth/timeline_live
