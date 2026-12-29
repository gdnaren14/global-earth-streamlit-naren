"""Global cryosphere research tools; not a real-time hazard warning system."""
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / 'data/glacier_live_v10a'
ARCH = DATA / 'archive'
LATEST = DATA / 'latest'
GE = ROOT / 'google_earth/glacier_live_v10a'
