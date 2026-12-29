"""Bounded public metadata discovery. No radar phase processing or earthquake prediction."""
from datetime import datetime,timedelta,timezone
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlsplit
import hashlib,json,math
import requests
from . import ground as g

ROOT=g.ROOT
DATA=ROOT/'data/eqsat_v10a'
ARCH=DATA/'archive'/'catalogue.json'
LATEST=DATA/'latest'/'catalogue.json'
REPO_URL='https://raw.githubusercontent.com/gdnaren14/global-earth-streamlit-naren/main/data/eqsat_v10a/latest/catalogue.json'
ASF='https://api.daac.asf.alaska.edu/services/search/param'
STAC='https://stac.dataspace.copernicus.eu/v1/search'
LIMIT=16
SOURCES={
 'sentinel1_slc':{'title':'Sentinel-1 SLC','family':'SAR','endpoint':ASF,'params':{'platform':'Sentinel-1','processingLevel':'SLC'},'expected':'SLC','role':'Complex radar acquisitions for candidate pair selection'},
 'nisar_gslc':{'title':'NISAR L2 GSLC','family':'SAR','endpoint':ASF,'params':{'shortName':'NISAR_L2_GSLC_V1'},'expected':'GSLC','role':'Geocoded complex radar acquisitions'},
 'nisar_gunw':{'title':'NISAR validated L2 GUNW','family':'InSAR','endpoint':ASF,'params':{'shortName':'NISAR_L2_GUNW_V1'},'expected':'GUNW','role':'Catalogue of validated interferogram products; not decoded displacement'},
 'aria_gunw':{'title':'ARIA Sentinel-1 GUNW','family':'InSAR','endpoint':ASF,'params':{'shortName':'ARIA_S1_GUNW'},'expected':'GUNW','role':'Standard interferogram products; coverage is not global'},
 'sentinel2':{'title':'Sentinel-2 Level-2A','family':'Optical','endpoint':STAC,'params':{'collections':'sentinel-2-l2a'},'expected':'sentinel-2-l2a','role':'Optical scene candidates; not damage classification'},
}
def timestamp(x):
 return g.parse_time(x)
def clean_time(x):
 return g.iso(timestamp(x))
def finite(x,lo,hi):
 if isinstance(x,bool):raise ValueError('Boolean number')
 return g.numeric(x,lo,hi)
def text(x,maxlen=300):
 return '' if x is None else str(x)[:maxlen]
def get_json(url,params=None,max_bytes=8_000_000):
 with requests.get(url,params=params,timeout=(10,45),stream=True,headers={'Accept':'application/json','User-Agent':'GlobalEarthDigitalTwin/eqsat-v10a research metadata dashboard'}) as r:
  r.raise_for_status()
  chunks=[];n=0
  for chunk in r.iter_content(65536):
   n+=len(chunk)
   if n>max_bytes:raise ValueError('Response exceeds bound')
   chunks.append(chunk)
  raw=b''.join(chunks)
  return json.loads(raw),hashlib.sha256(raw).hexdigest()
def box(lon,lat,span=1.4):
 # Search boxes are not shaking footprints or exact distance circles. Split at dateline.
 x0=lon-span;x1=lon+span;y0=max(-90,lat-span);y1=min(90,lat+span)
 if x0< -180:return [[x0+360,y0,180,y1],[-180,y0,x1,y1]]
 if x1>180:return [[x0,y0,180,y1],[-180,y0,x1-360,y1]]
 return [[x0,y0,x1,y1]]
def area(key,label,lon,lat,ev=None,span=1.4):
 return {'id':key,'label':label,'center':[lon,lat],'boxes':box(lon,lat,span),'event':ev}
def build_areas(ground_packets,at):
 global_events=g.filter_events(ground_packets.get('global'),'Global',168,at=at)
 local=[]
 for key in ('local_usgs','ncs'):
  local.extend(g.filter_events(ground_packets.get(key),'Chikkamagaluru',720,radius=200,at=at))
 local.sort(key=lambda x:x['time_utc'],reverse=True)
 peru=g.filter_events(ground_packets.get('global'),'Peru',168,at=at)
 p=peru[0] if peru else None
 areas=[area('karnataka','Chikkamagaluru / Western Ghats',75.77,13.32,local[0] if local else None,1.8),
        area('peru','Peru / nearby seismicity',p['lon'] if p else -75.5,p['lat'] if p else -10.0,p)]
 # Two additional high-magnitude USGS events, newest first, regardless of country.
 # Exclude the Peru anchor duplicate (other agencies not reconciled).
 significant=[r for r in global_events if r['mag']>=5.5 and (not p or r['id']!=p['id'])]
 for ev in significant[:2]:
  areas.append(area('event-'+ev['id'],ev['place'],ev['lon'],ev['lat'],ev))
 return areas
def geom_polygons(geometry):
 if not isinstance(geometry,dict):raise ValueError('Missing footprint')
 typ=geometry.get('type');c=geometry.get('coordinates')
 polys=[c] if typ=='Polygon' else c if typ=='MultiPolygon' else None
 if not isinstance(polys,list) or not polys:raise ValueError('Unsupported footprint geometry')
 out=[];count=0
 for poly in polys:
  if not isinstance(poly,list) or not poly:raise ValueError('Empty polygon')
  rings=[]
  for ring in poly:
   if not isinstance(ring,list) or len(ring)<4:raise ValueError('Invalid ring')
   coords=[]
   for vertex in ring:
    if not isinstance(vertex,(list,tuple)) or len(vertex)<2:raise ValueError('Invalid point')
    coords.append([finite(vertex[0],-180,180),finite(vertex[1],-90,90)])
   count+=len(coords)
   if count>10000 or coords[0]!=coords[-1]:raise ValueError('Footprint too complex or open ring')
   rings.append(coords)
  out.append(rings)
 return out
def https_public(u):
 # No signed URLs or credentials serialized. Never fetch URLs from returned records.
 if not isinstance(u,str):return ''
 a=urlsplit(u)
 if a.scheme!='https' or a.username or a.password or a.query or a.fragment:return ''
 if a.hostname not in ('datapool.asf.alaska.edu','nisar.asf.earthdatacloud.nasa.gov','aria.asf.alaska.edu','stac.dataspace.copernicus.eu','asf.alaska.edu','search.asf.alaska.edu','products.asf.alaska.edu','asf.earthdatacloud.nasa.gov'):return ''
 return u
def normalize(source,f):
 p=f['properties'];spec=SOURCES[source];polys=geom_polygons(f['geometry'])
 if source=='sentinel2':
  if f.get('collection')!=spec['expected']:raise ValueError('Unexpected STAC collection')
  eid=text(f['id'],500);start=clean_time(p.get('start_datetime') or p['datetime']);stop=clean_time(p.get('end_datetime') or p['datetime'])
  cloud=p.get('eo:cloud_cover')
  cloud=finite(cloud,0,100) if cloud is not None else None
  url='https://stac.dataspace.copernicus.eu/v1/collections/sentinel-2-l2a/items/'+eid
  platform=text(p.get('platform'));orbit=text(p.get('sat:relative_orbit'));direction=text(p.get('sat:orbit_state')).upper();beam='';pol='';frame='';maturity='L2A';processing='L2A'
 else:
  if p.get('processingLevel')!=spec['expected']:raise ValueError('Unexpected ASF processing level')
  if source.startswith('nisar_') and p.get('collectionName')!=spec['params']['shortName']:raise ValueError('Unexpected NISAR collection')
  eid=text(p['fileID'],500);start=clean_time(p['startTime']);stop=clean_time(p['stopTime']);cloud=None
  url=https_public(p.get('url'));platform=text(p.get('platform'));orbit=text(p.get('pathNumber'));direction=text(p.get('flightDirection')).upper();beam=text(p.get('beamModeType'));pol=text(p.get('polarization') or p.get('mainBandPolarization'));frame=text(p.get('frameNumber'));maturity=text(p.get('productionConfiguration'));processing=text(p.get('processingLevel'))
 if not eid or timestamp(stop)<timestamp(start):raise ValueError('Invalid item identity or interval')
 return {'id':eid,'source':source,'platform':platform,'start_utc':start,'end_utc':stop,'product':processing,'path':orbit,'frame':frame,'direction':direction,'beam':beam,'polarization':pol,'maturity':maturity,'cloud_percent':cloud,'url':url,'polygons':polys}
def bbox_wkt(b):
 x,y,X,Y=b
 return f'POLYGON(({x} {y},{X} {y},{X} {Y},{x} {Y},{x} {y}))'
def query(source,a,at,getter=get_json):
 spec=SOURCES[source];start=(timestamp(a['event']['time_utc'])-timedelta(days=30)) if a['event'] else at-timedelta(days=30)
 rows={};limits=[];hashes=[]
 for b in a['boxes']:
  params=dict(spec['params'])
  if source=='sentinel2':params.update(bbox=','.join(map(str,b)),datetime=g.iso(start)+'/'+g.iso(at),limit=LIMIT,sortby='-properties.datetime')
  else:params.update(intersectsWith=bbox_wkt(b),start=g.iso(start),end=g.iso(at),maxResults=LIMIT,output='geojson')
  j,sha=getter(spec['endpoint'],params)
  if j.get('type')!='FeatureCollection' or not isinstance(j.get('features'),list) or len(j['features'])>LIMIT:raise ValueError('Invalid or oversized feature collection')
  hashes.append(sha)
  limits.append(len(j['features'])>=LIMIT or any(l.get('rel')=='next' for l in j.get('links',[])))
  for f in j['features']:
   r=normalize(source,f);rows[r['id']]=r
 return {'source':source,'region_id':a['id'],'checked_utc':g.iso(g.now()),'retrieved_utc':g.iso(g.now()),'status':'fetched','error':None,'query_start_utc':g.iso(start),'query_end_utc':g.iso(at),'limited':any(limits),'raw_sha256':hashes,'rows':sorted(rows.values(),key=lambda r:r['start_utc'],reverse=True)}
def select_packet(old,a,source):
 if not old:return None
 prev=next((x for x in old['areas'] if x['id']==a['id']),None)
 def identity(x):
  if x is None:return None
  e=x['event']
  return (x['id'],x['boxes'],tuple(e[k] for k in ('source','id','time_utc','lon','lat')) if e else None)
 if identity(prev)!=identity(a):return None
 return next((p for p in old['packets'] if p['region_id']==a['id'] and p['source']==source),None)
def refresh(areas,at,previous=None,queryer=query):
 def get(job):
  a,s=job
  try:return queryer(s,a,at)
  except Exception as e:
   old=select_packet(previous,a,s)
   msg=type(e).__name__+' — '+str(e)[:180]
   if old:return dict(old,status='retained',error=msg,checked_utc=g.iso(g.now()))
   return {'source':s,'region_id':a['id'],'checked_utc':g.iso(g.now()),'retrieved_utc':None,'status':'unavailable','error':msg,'query_start_utc':None,'query_end_utc':None,'limited':False,'raw_sha256':[],'rows':[]}
 with ThreadPoolExecutor(max_workers=5) as pool:
  packets=list(pool.map(get,[(a,s) for a in areas for s in SOURCES]))
 return validate({'schema':'eqsat-v1.0a','checked_utc':g.iso(g.now()),'areas':areas,'packets':packets})
def validate(d):
 if d.get('schema')!='eqsat-v1.0a':raise ValueError('Schema mismatch')
 timestamp(d['checked_utc'])
 areas=d['areas'];packets=d['packets']
 if not 1<=len(areas)<=4 or len(packets)!=len(areas)*len(SOURCES):raise ValueError('Unexpected region or packet count')
 akeys=set()
 for a in areas:
  if a['id'] in akeys:raise ValueError('Duplicate region')
  akeys.add(a['id']);finite(a['center'][0],-180,180);finite(a['center'][1],-90,90)
  if not 1<=len(a['boxes'])<=2:raise ValueError('Invalid search boxes')
  for x,y,X,Y in a['boxes']:
   if not -180<=x<X<=180 or not -90<=y<Y<=90:raise ValueError('Invalid search bounds')
  if a['event']:
   timestamp(a['event']['time_utc']);finite(a['event']['lon'],-180,180);finite(a['event']['lat'],-90,90)
 pairs=set()
 for p in packets:
  key=(p['region_id'],p['source']);assertable=p['region_id'] in akeys and p['source'] in SOURCES and key not in pairs
  if not assertable or p['status'] not in ('fetched','retained','unavailable'):raise ValueError('Invalid packet identity')
  pairs.add(key);timestamp(p['checked_utc'])
  if p['retrieved_utc']:timestamp(p['retrieved_utc'])
  if p['status']=='unavailable' and (p['rows'] or p['retrieved_utc']):raise ValueError('Unexpected unavailable rows')
  if len(p['rows'])>2*LIMIT:raise ValueError('Too many rows')
  ids=set()
  for r in p['rows']:
   if r['source']!=p['source'] or not r['id'] or r['id'] in ids or timestamp(r['end_utc'])<timestamp(r['start_utc']):raise ValueError('Invalid scene')
   ids.add(r['id']);geom_polygons({'type':'MultiPolygon','coordinates':r['polygons']})
 return d
def wrap(d):
 validate(d);return g.canonical({'payload':d,'sha256':g.checksum(g.canonical(d))})
def unwrap(q):
 d=q['payload']
 if q['sha256']!=g.checksum(g.canonical(d)):raise ValueError('Snapshot checksum mismatch')
 return validate(d)
def read(path):
 return unwrap(json.loads(path.read_bytes()))
def load_local():
 items=[]
 for path,label in ((LATEST,'scheduled local snapshot'),(ARCH,'bundled provider snapshot')):
  try:items.append((read(path),label))
  except (OSError,ValueError,TypeError,KeyError):pass
 return max(items,key=lambda x:timestamp(x[0]['checked_utc'])) if items else (None,'unavailable')
def save(d,path=LATEST):
 g.atomic(path,wrap(d))
def relation(r,event):
 if not event:return 'No earthquake anchor'
 t=timestamp(event['time_utc']);a=timestamp(r['start_utc']);b=timestamp(r['end_utc'])
 if b<t:return 'Before event'
 if a>t:return 'After event'
 return 'Catalogue interval overlaps event — review'
def pair_candidates(rows,event):
 if not event:return []
 # Same-track single-look complex metadata candidates only; no baseline/overlap/coherence validation.
 a=[r for r in rows if r['source']=='sentinel1_slc' and relation(r,event)=='Before event']
 b=[r for r in rows if r['source']=='sentinel1_slc' and relation(r,event)=='After event']
 out=[]
 for before in a:
  for after in b:
   keys=('path','direction','beam','polarization')
   if all(before[k] and before[k]==after[k] for k in keys):
    out.append({'before':before['id'],'after':after['id'],'path':before['path'],'direction':before['direction'],'days':round((timestamp(after['start_utc'])-timestamp(before['start_utc'])).total_seconds()/86400,2)})
 return sorted(out,key=lambda x:x['days'])
