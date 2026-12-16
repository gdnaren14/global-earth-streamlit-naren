#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
python -m live_engine.geophys_cli refresh --layer earthquakes kp wind mag aurora
python -m live_engine.geophys_cli export
