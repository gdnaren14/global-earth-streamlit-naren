"""GLO-LIVE-V1.0G: research hydrology, not public emergency forecasting."""
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
DATA=ROOT/'data/glo_live_v10g'
ARCH=DATA/'archive'
LATEST=DATA/'latest'
LOCAL=DATA/'local'
GE=ROOT/'google_earth/glo_live_v10g'
