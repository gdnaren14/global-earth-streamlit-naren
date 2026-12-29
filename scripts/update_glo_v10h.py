from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from live_engine.glo_live_v10h.acquire import refresh,initial_baselines
if __name__=='__main__':
 if '--reference' in sys.argv:initial_baselines()
 else:print(refresh())
