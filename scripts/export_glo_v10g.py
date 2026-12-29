from pathlib import Path
import sys,argparse
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from live_engine.glo_live_v10g.export import write,kmz
from live_engine.glo_live_v10g import LOCAL
p=argparse.ArgumentParser();p.add_argument('--private-rivers',action='store_true');args=p.parse_args()
if args.private_rivers:
 f=LOCAL/'private_rivers.kmz';f.write_bytes(kmz(True));print(f)
else:print(write())
