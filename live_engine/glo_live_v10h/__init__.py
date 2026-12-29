"""Himalayan basin hydrology research, not emergency forecasts."""
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
DATA=ROOT/'data/glo_live_v10h'
ARCH=DATA/'archive'
LATEST=DATA/'latest'
GE=ROOT/'google_earth/glo_live_v10h'
