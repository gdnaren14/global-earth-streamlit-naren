#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
python -m live_engine.update_scheduler fetch-marine-latest data/raw/marine
python -m live_engine.update_scheduler validate
python -m live_engine.update_scheduler export
