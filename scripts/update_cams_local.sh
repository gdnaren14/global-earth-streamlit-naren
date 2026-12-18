#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
python -m live_engine.update_scheduler fetch-cams-latest data/raw/cams/latest.grib
python -m live_engine.update_scheduler validate
python -m live_engine.update_scheduler export
