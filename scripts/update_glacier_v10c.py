from pathlib import Path
import sys,argparse
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from live_engine.glacier_live_v10c import providers,export
p=argparse.ArgumentParser();p.add_argument('--refresh',action='store_true');p.add_argument('--export',action='store_true');a=p.parse_args()
if a.refresh:print(providers.refresh())
if a.export:print(export.fixed())
else:export.dynamic()
