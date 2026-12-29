"""Optional local HydroBASINS study catchment at Kaunia; do not publish the licensed cache."""
from pathlib import Path
from tempfile import TemporaryDirectory
from collections import defaultdict
import json,zipfile,shutil
from . import DATA
from .io import atomic,sha,now
SOURCE='https://data.hydrosheds.org/file/hydrobasins/standard/hybas_as_lev08_v1c.zip'
LICENSE='https://www.hydrosheds.org/products/hydrobasins'
LOCAL=DATA/'local'/'teesta_study.geojson'
def extract(source_zip=None,accept=False):
 if not accept:raise ValueError('Review and accept source terms first')
 import shapefile,requests
 from shapely.geometry import shape,Point,mapping
 from shapely import union_all
 from .acquire import SITES
 _,_,lat,lon=next(x for x in SITES if x[0]=='teesta')
 with TemporaryDirectory() as dd:
  d=Path(dd)
  if source_zip is None:
   p=d/'source.zip';n=0
   with requests.get(SOURCE,stream=True,timeout=(15,70)) as response:
    response.raise_for_status()
    with p.open('wb') as f:
     for q in response.iter_content(1048576):
      n+=len(q)
      if n>100_000_000:raise ValueError('source size')
      f.write(q)
  else:p=Path(source_zip)
  if p.stat().st_size>100_000_000:raise ValueError('source size')
  digest=sha(p.read_bytes())
  with zipfile.ZipFile(p) as a:
   for ext in ('.shp','.shx','.dbf'):
    names=[x for x in a.infolist() if x.filename.endswith('hybas_as_lev08_v1c'+ext)]
    if len(names)!=1 or names[0].file_size>200_000_000:raise ValueError('source archive')
    with a.open(names[0]) as src,(d/('basin'+ext)).open('wb') as dest:shutil.copyfileobj(src,dest)
  with shapefile.Reader(str(d/'basin')) as reader:
   rec={};idx={};reverse=defaultdict(list)
   for i,r in enumerate(reader.iterRecords()):
    a=r.as_dict();id=int(a['HYBAS_ID']);rec[id]=a;idx[id]=i
    if int(a['ENDO'])!=2:reverse[int(a['NEXT_DOWN'])].append(id)
   found=[int(a.record.as_dict()['HYBAS_ID']) for a in reader.iterShapeRecords(bbox=(lon,lat,lon,lat)) if shape(a.shape.__geo_interface__).covers(Point(lon,lat))]
   if len(found)!=1:raise ValueError('station subbasin not uniquely identified')
   outlet=found[0];ids=set();stack=[outlet]
   while stack:
    k=stack.pop()
    if k not in ids:ids.add(k);stack.extend(reverse[k])
   g=union_all([shape(reader.shape(idx[i]).__geo_interface__) for i in ids]);a=rec[outlet];area=sum(rec[i]['SUB_AREA'] for i in ids)
   if g.is_empty or not g.is_valid or not 1000<=a['UP_AREA']<=20000 or abs(area-a['UP_AREA'])>max(10,.005*a['UP_AREA']):raise ValueError('upstream union inconsistent')
   data={'type':'Feature','geometry':mapping(g),'properties':{'id':'teesta','name':'Kaunia upstream study catchment','anchor':'Kaunia, approximate published station coordinate','hydrobasins_id':outlet,'up_area_km2':a['UP_AREA'],'upstream_subbasins':len(ids),'source':SOURCE,'source_sha256':digest,'license':LICENSE,'retrieved_utc':now(),'attribution':'HydroSHEDS v1 / HydroBASINS v1c © WWF; Lehner & Grill (2013); licensed local study use only. No WWF warranty. Not exact gauge catchment.'}}
   atomic(LOCAL,json.dumps(data,separators=(',',':')).encode());return data
def private_geometry():
 import os
 from shapely.geometry import shape
 if os.environ.get('GLO_PRIVATE_BASINS')!='1' or not LOCAL.exists():return None
 a=json.loads(LOCAL.read_text())
 if a['properties']['source']!=SOURCE:raise ValueError('local source provenance')
 return a['properties'],shape(a['geometry'])
