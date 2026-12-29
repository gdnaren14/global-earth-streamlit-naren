from pathlib import Path
import sys,argparse
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from live_engine.glacier_live_v10b.publication import publish
p=argparse.ArgumentParser();p.add_argument('--export',action='store_true');a=p.parse_args()
s=publish();print('Publication:',s['published_utc'])
if a.export:
 from live_engine.glacier_live_v10b.export import export_all
 print(export_all())
