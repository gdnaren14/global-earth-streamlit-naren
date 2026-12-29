"""Refresh review queue from the latest validated V1.0A catalogue and export KML."""
import sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from live_engine.eqsat_v10c import ROOT,DATA
from live_engine.eqsat_v10c.pipeline import queue_from_catalogue
from live_engine.eqsat_v10b.exports import doc,add,xml
q=queue_from_catalogue()
if q['checked_utc'] is None:raise SystemExit('No validated catalogue; preserve previous snapshot')
out=ROOT/'google_earth/eqsat_v10c';out.mkdir(parents=True,exist_ok=True);d=DATA/'latest';d.mkdir(parents=True,exist_ok=True)
(d/'processing_queue.json').write_text(json.dumps(q,indent=2))
r,root=doc('Earthquake satellite review queue',q['warning']+' | '+str(q['checked_utc']))
groups={}
for row in q['rows']:
    event=row['event'];key=(row['region_id'],event['id'])
    if key not in groups:groups[key]=(row,0)
    first,count=groups[key];groups[key]=(first,count+1)
for row,count in groups.values():
    e=row['event'];p=add(root,'Placemark');add(p,'name',row['region']+' — '+str(count)+' candidates');add(p,'description',json.dumps(e)+' | Metadata only, not deformation');add(add(p,'Point'),'coordinates',f"{e['lon']},{e['lat']},0")
(out/'review_queue.kml').write_bytes(xml(r))
r,root=doc('EQSAT review queue network link','Refreshes published metadata; not realtime warnings.')
l=add(root,'NetworkLink');add(l,'name','Satellite candidate pairs');link=add(l,'Link');add(link,'href','https://raw.githubusercontent.com/gdnaren14/global-earth-streamlit-naren/main/google_earth/eqsat_v10c/review_queue.kml');add(link,'refreshMode','onInterval');add(link,'refreshInterval','3600')
(out/'review_queue_network.kml').write_bytes(xml(r))
print(len(q['rows']),'review candidates from',q['checked_utc'])
