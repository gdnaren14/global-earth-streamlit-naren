import sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from live_engine.eqsat_v10e import DATA,catalog as c,frames
d=c.local()
if d is None:raise SystemExit('No validated catalogue')
p=DATA/'latest/licsar_frames.json';prev=json.loads(p.read_text()) if p.exists() else None
try:q=frames.fetch(d['regions'])
except Exception as e:
    q=dict(prev or {'rows':[],'retrieved_utc':None,'source_url':frames.URL},status='retained' if prev and prev.get('retrieved_utc') else 'unavailable',error=type(e).__name__,checked_utc=c.iso(c.now()))
c.write(p,q);print(q['status'],len(q['rows']),'regional frame matches')
