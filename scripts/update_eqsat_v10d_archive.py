"""Scheduled local index of reviewed publication inputs, not satellite image acquisition."""
import sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from live_engine.eqsat_v10d import DATA,ROOT
from live_engine.eqsat_v10d.archive import write_index
manifest=json.loads((DATA/'archive_manifest.json').read_text())
q=write_index(ROOT,manifest,DATA/'latest/archive_index.json')
print(len(q['files']),'local archive products indexed',q['indexed_utc'])
