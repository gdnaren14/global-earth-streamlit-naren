#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
python -m live_engine.update_scheduler fetch-noaa
python -m live_engine.update_scheduler events || echo "Optional event feeds incomplete" >&2
python -m live_engine.update_scheduler export
