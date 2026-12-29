"""Bounded public catalogue retrieval. No authentication or raw image downloading."""
from datetime import datetime,timezone,timedelta
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlsplit
import hashlib,json,os,tempfile
import requests
from . import ARCH,LATEST
REGIONS={
 'Alaska':(-151,59,-146,62),
 'Greenland periphery':(-49,66,-44,69),
 'European Alps':(6,44.5,13,48),
 'Southern Andes':(-75,-51,-71,-46),
 'New Zealand':(168,-45,172,-42),
 'Karakoram / Western HMA':(74,34,79,37),
 'Western Himalaya':(76,30,80,33.5),
 'Central Himalaya':(82,27,88,31),
 'Eastern Himalaya':(88,27,97,31),
 'Tibet interior':(85,31,92,35),
}
HMA_WINDOWS=tuple(list(REGIONS)[5:])
SOURCES={
 'Sentinel-2 L2A':('CDSE',30,'SENTINEL-2','MSIL2A'),
 'Sentinel-1 GRD':('CDSE',30,'SENTINEL-1','GRD'),
 'Landsat HLS L30':('CMR',45,'HLSL30','2.0'),
 'ICESat-2 ATL06':('CMR',180,'ATL06',None),
 'MODIS snow MOD10A1':('CMR',30,'MOD10A1','61'),
 'ITS_LIVE velocity':('STAC',45,'itslive-granules',None),
}
ENDPOINTS={'CDSE':'https://catalogue.dataspace.copernicus.eu/odata/v1/Products','CMR':'https://cmr.earthdata.nasa.gov/search/granules.json','STAC':'https://stac.itslive.cloud/search'}
def canonical(d):return json.dumps(d,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()
def digest(d):return hashlib.sha256(canonical(d)).hexdigest()
def write(path,d):
 path.parent.mkdir(parents=True,exist_ok=True)
 with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:
  f.write(canonical(d));p=f.name
 os.replace(p,path)
def now():return datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
def validate_geo(g):
 if not isinstance(g,dict) or g.get('type') not in ('Polygon','MultiPolygon','Point','LineString','MultiLineString'):return None
 from shapely.geometry import shape
 try:
  geom=shape(g)
  if geom.is_empty or not geom.is_valid or not all(map(lambda x:abs(x)<=180,geom.bounds[::2])) or not all(map(lambda x:abs(x)<=90,geom.bounds[1::2])):return None
  return g
 except Exception:return None
def safe_url(v):
 if isinstance(v,str):
  u=urlsplit(v)
  if u.scheme=='https' and u.netloc and not u.username and not u.password and not u.query and not u.fragment:return v
 return None
def cmr_geo(item):
 # CMR polygon/line coordinate strings are latitude longitude.
 polys=[]
 for group in item.get('polygons',[]):
  try:
   xy=[]
   for ring in group:
    vals=list(map(float,ring.split())); assert len(vals)>=6 and len(vals)%2==0
    r=[[b,a] for a,b in zip(vals[::2],vals[1::2])]
    if r[-1]!=r[0]:r.append(r[0])
    xy.append(r)
   if xy:polys.append(xy)
  except (ValueError,AssertionError,TypeError):continue
 if polys:
  g=validate_geo({'type':'MultiPolygon','coordinates':polys})
  if g:return g
 for group in item.get('lines',[]):
  try:
   seq=group if isinstance(group,list) else [group]
   for x in seq:
    v=list(map(float,x.split()));g=validate_geo({'type':'LineString','coordinates':[[b,a] for a,b in zip(v[::2],v[1::2])]})
    if g:return g
  except Exception:pass
 return None
def query(source,region,start,end,limit=8):
 mode,_,name,ver=SOURCES[source];w,s,e,n=REGIONS[region];b=','.join(map(str,(w,s,e,n)))
 if mode=='CDSE':
  filt=f"Collection/Name eq '{name}' and contains(Name,'{ver}') and ContentDate/Start ge {start} and ContentDate/Start le {end} and OData.CSC.Intersects(area=geography'SRID=4326;POLYGON(({w} {s},{e} {s},{e} {n},{w} {n},{w} {s}))')"
  return ENDPOINTS[mode],{'$filter':filt,'$top':limit,'$orderby':'ContentDate/Start desc'}
 if mode=='CMR':
  p={'short_name':name,'bounding_box':b,'temporal':start+','+end,'page_size':limit,'sort_key':'-start_date'}
  if ver:p['version']=ver
  return ENDPOINTS[mode],p
 return ENDPOINTS[mode],{'collections':name,'bbox':b,'datetime':start+'/'+end,'limit':limit}
def normalize(source,body):
 mode=SOURCES[source][0];rows=[]
 items=body['value'] if mode=='CDSE' else body['feed']['entry'] if mode=='CMR' else body['features']
 if not isinstance(items,list):raise ValueError('Invalid catalogue response')
 for o in items:
  if mode=='CDSE':
   row={'id':o['Id'],'name':o['Name'],'start':o['ContentDate']['Start'],'end':o['ContentDate']['End'],'publication':o.get('PublicationDate'),'geometry':validate_geo(o.get('GeoFootprint')),'link':f"https://browser.dataspace.copernicus.eu/",'size_bytes':o.get('ContentLength'),'online':o.get('Online')}
  elif mode=='CMR':
   row={'id':o['id'],'name':o.get('producer_granule_id',o['id']),'start':o['time_start'],'end':o.get('time_end'),'publication':o.get('updated'),'geometry':cmr_geo(o),'link':next((safe_url(l.get('href')) for l in o.get('links',[]) if not l.get('inherited') and str(l.get('rel')).endswith('/data#') and safe_url(l.get('href'))),None),'collection':o.get('dataset_id')}
  else:
   p=o['properties'];row={'id':o['id'],'name':o['id'],'start':p.get('start_datetime',p.get('datetime')),'end':p.get('end_datetime',p.get('datetime')),'publication':p.get('created'),'geometry':validate_geo(o.get('geometry')),'link':safe_url(o.get('assets',{}).get('data',{}).get('href')),'valid_pct':p.get('percent_valid_pixels'),'pair_days':p.get('date_dt'),'mid_datetime':p.get('datetime')}
  if not row['id'] or not row['start']:raise ValueError('Missing identity or acquisition timestamp')
  rows.append(row)
 return rows
def load():
 for path in (LATEST/'catalogue.json',ARCH/'catalogue.json'):
  if not path.exists():continue
  try:
   p=json.loads(path.read_text())
   if p['sha256']==digest(p['payload']):return p['payload']
  except (ValueError,KeyError,OSError):continue
 return None
def refresh(previous=None,limit=8):
 if not 1<=limit<=16:raise ValueError('Limit 1..16')
 end=now(); t=datetime.fromisoformat(end.replace('Z','+00:00'))
 old={(x['region'],x['source']):x for x in (previous or {}).get('packets',[])}
 def one(pair):
  region,source=pair;start=(t-timedelta(days=SOURCES[source][1])).strftime('%Y-%m-%dT%H:%M:%SZ')
  url,p=query(source,region,start,end,limit)
  base={'region':region,'source':source,'endpoint':url,'requested_start':start,'requested_end':end,'limit':limit,'checked':end}
  try:
   with requests.get(url,params=p,timeout=(12,35),stream=True) as r:
    r.raise_for_status();buf=bytearray()
    for chunk in r.iter_content(65536):
     buf.extend(chunk)
     if len(buf)>12_000_000:raise ValueError('Response size cap')
   body=json.loads(buf);rows=normalize(source,body)
   if len(rows)>limit:raise ValueError('Provider exceeded configured cap')
   return dict(base,status='fetched',retrieved=now(),query_start=start,query_end=end,rows=rows,at_limit=len(rows)==limit,raw_sha256=hashlib.sha256(buf).hexdigest())
  except (requests.RequestException,ValueError,KeyError,TypeError,OSError) as e:
   prev=old.get(pair)
   if prev and prev.get('retrieved'):
    return dict(prev,**{k:v for k,v in base.items() if k not in ('limit',)},status='retained',error=type(e).__name__)
   return dict(base,status='unavailable',error=type(e).__name__,rows=[],at_limit=False)
 pairs=[(r,s) for r in REGIONS for s in SOURCES]
 with ThreadPoolExecutor(max_workers=4) as ex:packets=list(ex.map(one,pairs))
 return {'checked':end,'packets':packets,'definition':'Bounded regional catalogue search; records are acquisition metadata, not glacier changes.'}
def save(payload,path):write(path,{'payload':payload,'sha256':digest(payload)})
