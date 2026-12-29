"""Provenance status and dated, deterministic research products."""
import json,os,tempfile
from datetime import datetime,timezone
from . import ARCH,LATEST,GE
from . import optical,lakes
def status():
 from live_engine.glacier_live_v10a import catalog
 now=datetime.now(timezone.utc).isoformat()
 rows={}
 for n in ('sentinel_pair','landsat_pair','dem_metadata','rgi62_subset_metadata','himag_metadata'):
  p=ARCH/(n+'.json')
  rows[n]={'status':'bundled_dated_archive','metadata':json.loads(p.read_text())} if p.exists() else {'status':'unavailable'}
 c=catalog.load()
 rows['satellite_catalogues']={'status':'metadata_only','checked':c.get('checked'),'packets':[{k:p.get(k) for k in ('source','region','status','retrieved','checked')} for p in c.get('packets',[])]} if c else {'status':'unavailable'}
 rows['ATL06']={'status':'local_upload_required','reason':'Authenticated HDF5 not retrieved; public OpenAltimetry request application error'}
 return {'published_utc':now,'products':rows,'definition':'Status timestamp is not an acquisition timestamp; only catalogue metadata is refreshed automatically.'}
def atomic(path,data):
 path.parent.mkdir(parents=True,exist_ok=True)
 with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:
  t=f.name;f.write(data)
 try:os.replace(t,path)
 finally:
  if os.path.exists(t):os.unlink(t)
def publish():
 from live_engine.glacier_live_v10a import catalog,kml
 s=status();atomic(LATEST/'status.json',json.dumps(s,indent=2).encode())
 d=catalog.load()
 if d:atomic(GE/'live_catalogue.kml',kml.catalogue(d))
 return s
