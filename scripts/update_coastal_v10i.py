"""Refresh model forecast and rebuild Google Earth layers only after validated acquisition."""
from pathlib import Path
import sys,json
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from live_engine.coastal_v10i import providers as p
from build_coastal_v10i_kmz import build
if __name__=='__main__':
    try:
        o=p.refresh_wave();build();print('Validated hourly forecast:',o['valid_through'])
    except Exception as exc:
        print('Refresh failed; last authorized snapshot retained:',exc,file=sys.stderr);raise
