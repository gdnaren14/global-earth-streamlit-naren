"""Official HydroRIVERS acquisition; local private cache only, no bundled raw data."""
from pathlib import Path
import gzip,json,tempfile,zipfile,math
from . import LOCAL
from .io import atomic,now,sha,raw
SOURCE='https://data.hydrosheds.org/file/HydroRIVERS/HydroRIVERS_v10_as_shp.zip'
TERMS='https://www.hydrosheds.org/products/hydrorivers'
LICENSE='https://data.hydrosheds.org/file/technical-documentation/HydroSHEDS_TechDoc_v1_4.pdf'
BBOX=(67,25,105,40)
FOCUS=(84,26,88.5,29.5)
ATTR='HydroRIVERS v1.0 / HydroSHEDS v1, © World Wildlife Fund, Inc.; Lehner & Grill (2013). See source license. No WWF warranty.'
def prepare(zip_path=None,accept=False):
 if not accept:raise ValueError('Accept the HydroSHEDS source terms before downloading.')
 import shapefile
 from shapely.geometry import shape,mapping,box
 with tempfile.TemporaryDirectory() as td:
  p=Path(td)
  if zip_path is None:
   import requests
   z=p/'source.zip'
   with requests.get(SOURCE,timeout=(15,120),stream=True) as r:
    r.raise_for_status()
    n=0
    with z.open('wb') as out:
     for chunk in r.iter_content(1048576):
      n+=len(chunk)
      if n>150_000_000:raise ValueError('archive cap')
      out.write(chunk)
  else:z=Path(zip_path)
  if z.stat().st_size>150_000_000:raise ValueError('archive cap')
  digest=sha(z.read_bytes())
  with zipfile.ZipFile(z) as ar:
   for ext in ('.shp','.shx','.dbf'):
    names=[i for i in ar.infolist() if i.filename.endswith('HydroRIVERS_v10_as'+ext)]
    if len(names)!=1 or names[0].file_size>300_000_000:raise ValueError('unexpected archive')
    import shutil
    with ar.open(names[0]) as a,(p/('rivers'+ext)).open('wb') as b:shutil.copyfileobj(a,b)
  fs=[];focus=box(*FOCUS);domain=box(*BBOX)
  with shapefile.Reader(str(p/'rivers')) as reader:
   for item in reader.iterShapeRecords(bbox=BBOX):
    a=item.record.as_dict();g=shape(item.shape.__geo_interface__)
    if not g.intersects(domain) or (a['ORD_STRA']<4 and not g.intersects(focus)):continue
    # preserve full reach for downstream topology; simplify display only
    props={k:a[k] for k in ('HYRIV_ID','NEXT_DOWN','LENGTH_KM','ORD_STRA','HYBAS_L12','UPLAND_SKM')}
    fs.append({'type':'Feature','properties':props,'geometry':mapping(g.simplify(.0008,preserve_topology=True))})
  d={'type':'FeatureCollection','features':fs,'source':SOURCE,'source_sha256':digest,'retrieved_utc':now(),'selection':'order >=4 in 67–105E, 25–40N; all available HydroRIVERS reaches intersecting 84–88.5E, 26–29.5N; full reach geometries simplified for display','attribution':ATTR,'terms':LICENSE}
  if not fs:raise ValueError('no reaches')
  LOCAL.mkdir(exist_ok=True,parents=True);atomic(LOCAL/'rivers.geojson.gz',gzip.compress(json.dumps(d,separators=(',',':'),allow_nan=False).encode()))
  return d
def network():
 p=LOCAL/'rivers.geojson.gz'
 if not p.exists():return None
 d=json.loads(gzip.decompress(p.read_bytes()))
 if d.get('source')!=SOURCE or len(d.get('features',[]))>500000:raise ValueError('invalid local source')
 return d
def graph(features):
 d={}
 for f in features:
  a=f['properties'];k=int(a['HYRIV_ID']);n=int(a['NEXT_DOWN']);l=float(a['LENGTH_KM'])
  if k<=0 or n<0 or k in d or not math.isfinite(l) or l<0:raise ValueError('invalid/duplicate reach')
  d[k]=f
 return d
def trace(d,start):
 x=int(start);seen=set();items=[]
 if x not in d:raise ValueError('unknown reach')
 while x in d:
  if x in seen:return items,'cycle detected'
  seen.add(x);f=d[x];items.append(f);x=int(f['properties']['NEXT_DOWN'])
 return items,'recorded terminal' if x==0 else 'downstream outside subset / unavailable'
def counts(d):
 return {'reaches':len(d),'connected_links':sum(int(f['properties']['NEXT_DOWN']) in d for f in d.values()),'terminal':sum(int(f['properties']['NEXT_DOWN'])==0 for f in d.values()),'missing_downstream':sum(int(f['properties']['NEXT_DOWN'])!=0 and int(f['properties']['NEXT_DOWN']) not in d for f in d.values())}
