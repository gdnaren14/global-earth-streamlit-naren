"""Rebuild the derived reference from independently downloaded source archives."""
from pathlib import Path
import argparse,sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from live_engine.glacier_live_v10d.basins import build_reference
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--shp',type=Path,required=True);p.add_argument('--rgi',type=Path,required=True);p.add_argument('--source-zip',type=Path,required=True)
 a=p.parse_args();build_reference(a.shp,a.rgi,a.source_zip)
