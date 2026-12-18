#!/usr/bin/env bash
set -u
cd "$(dirname "$0")/.."
status=0
python -m live_engine.satellite_cli refresh --layer all --workers 2 || status=$?
python -m live_engine.satellite_cli export || exit $?
exit "$status"
