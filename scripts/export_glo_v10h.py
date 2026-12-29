from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from live_engine.glo_live_v10h.export import write,kmz
from live_engine.glo_live_v10h import DATA
if __name__=='__main__':
 if '--private-teesta' in sys.argv:
  p=DATA/'local'/'private_teesta.kmz';p.write_bytes(kmz(True));print(p)
 else:print(write())
