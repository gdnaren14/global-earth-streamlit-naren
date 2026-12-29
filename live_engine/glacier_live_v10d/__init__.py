"""Himalayan basin water-resource monitoring; research, not operational flood warnings."""
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
DATA=ROOT/'data/glacier_live_v10d'
ARCH=DATA/'archive'
LATEST=DATA/'latest'
GE=ROOT/'google_earth/glacier_live_v10d'
