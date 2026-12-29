import sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from live_engine.eqsat_v10e import DATA,ROOT,catalog as c,queue,kml
d=c.local()
if d is None:raise SystemExit('No validated catalogue')
q=queue.build(d);p=DATA/'latest/event_archive.json';old=json.loads(p.read_text()) if p.exists() else None
c.write(DATA/'latest/processing_queue.json',q);c.write(p,queue.event_archive(d,q,old))
out=ROOT/'google_earth/eqsat_v10e';out.mkdir(parents=True,exist_ok=True)
(out/'satellite_footprints.kml').write_bytes(kml.footprints(d));(out/'selected_events.kml').write_bytes(kml.events(d));(out/'satellite_metadata_network.kml').write_bytes(kml.network())
f=DATA/'latest/licsar_frames.json'
if f.exists():(out/'licsar_frame_footprints.kml').write_bytes(kml.frame_footprints(json.loads(f.read_text())))
print(len(q['rows']),'candidate metadata jobs; no image processing')
