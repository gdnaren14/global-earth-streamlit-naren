"""Independent provider ingestion, serialization, validation and last-good fallback."""
from datetime import date,datetime,timedelta,timezone
from pathlib import Path
from urllib.request import Request,urlopen
from io import BytesIO
import os,tempfile,hashlib,json,re
import numpy as np
import pandas as pd
import requests
from shapely import contains_xy
from . import ARCH,LATEST
from .basins import SPECS,references
FLOOD='https://flood-api.open-meteo.com/v1/flood'
CHIRPS='https://data.chc.ucsb.edu/products/CHIRPS/v3.0/daily/final/sat/'
SELECTION=json.loads((ARCH/'river_grid_selection.json').read_text())
POINTS=[(p[0],p[1],p[2],*SELECTION['selected'][p[0]]['selected_request'],p[5]) for p in SPECS if p[0]!='namco']
BBOX=(55,15,105,40)
def now():return datetime.now(timezone.utc)
def canonical(d):return json.dumps(d,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def sha(raw):return hashlib.sha256(raw).hexdigest()
def atomic(path,raw):
 path.parent.mkdir(parents=True,exist_ok=True)
 with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:
  tmp=f.name;f.write(raw)
 try:os.replace(tmp,path)
 finally:
  if os.path.exists(tmp):os.unlink(tmp)
def pack(d):return canonical(dict(record=d,sha256=sha(canonical(d))))
def unpack(path):
 d=json.loads(path.read_bytes());r=d['record']
 if sha(canonical(r))!=d['sha256']:raise ValueError('Invalid digest')
 return r
def fetch(url,params=None,limit=120_000_000):
 with requests.get(url,params=params,timeout=(15,80),stream=True,headers={'User-Agent':'GlobalEarthDigitalTwin-Glacier-v10d'}) as r:
  r.raise_for_status();b=bytearray()
  for c in r.iter_content(65536):
   b.extend(c)
   if len(b)>limit:raise ValueError('Response exceeds byte budget')
 return bytes(b)
def flood_params(historical=False):
 p=dict(latitude=','.join(str(x[3]) for x in POINTS),longitude=','.join(str(x[4]) for x in POINTS),daily='river_discharge',timezone='GMT')
 return p|({'start_date':'2025-07-14','end_date':'2025-07-16'} if historical else {'past_days':14,'forecast_days':7})
def validate_river(r):
 if r['kind']!='river' or r['source']!=FLOOD:raise ValueError('Wrong river product')
 datetime.fromisoformat(r['retrieved_utc'])
 payload=r['grids']
 if len(payload)!=len(POINTS):raise ValueError('Missing model grids')
 dates=None
 for p,d in zip(POINTS,payload):
  if d['id']!=p[0] or abs(float(d['lat'])-SELECTION['selected'][p[0]]['returned_grid'][0])>1e-4 or abs(float(d['lon'])-SELECTION['selected'][p[0]]['returned_grid'][1])>1e-4:raise ValueError('Grid does not match request')
  if not np.isfinite([d['lat'],d['lon']]).all():raise ValueError('Bad position')
  t=[date.fromisoformat(x) for x in d['dates']]
  if not 1<=len(t)<=100 or len(t)!=len(d['discharge_m3s']) or any((b-a).days!=1 for a,b in zip(t,t[1:])):raise ValueError('Invalid daily series')
  if dates is not None and t!=dates:raise ValueError('Mismatching dates')
  dates=t
  if any(x is not None and (not isinstance(x,(int,float)) or not np.isfinite(x) or x<0) for x in d['discharge_m3s']):raise ValueError('Bad discharge')
  if not any(x is not None for x in d['discharge_m3s']):raise ValueError('All values missing')
 return r
def river_record(raw,historical=False):
 if not isinstance(raw,list) or len(raw)!=len(POINTS):raise ValueError('Expected list of 13 models')
 grids=[]
 for p,d in zip(POINTS,raw):
  if d['daily_units']['river_discharge']!='m³/s' or d['utc_offset_seconds']!=0:raise ValueError('Invalid unit/timezone')
  grids.append(dict(id=p[0],lat=d['latitude'],lon=d['longitude'],dates=d['daily']['time'],discharge_m3s=d['daily']['river_discharge']))
 r=dict(kind='river',source=FLOOD,retrieved_utc=now().isoformat(),parameters=flood_params(historical),grids=grids,
 note='GloFAS modeled grid discharge via Open-Meteo; exploratory grid selected by highest historical mean discharge among nearby returned cells inside reference watershed; see river_grid_selection.json. Not calibrated to a gauge or confirmed river channel; selection biases high flow. Zero can mean an off-channel grid.')
 return validate_river(r)
def river_history(ids,record):
 rows=[]
 for d in record['grids']:
  if d['id'] in ids:
   rows.extend(dict(basin_id=d['id'],date=t,river_discharge_m3s=q,grid_lat=d['lat'],grid_lon=d['lon']) for t,q in zip(d['dates'],d['discharge_m3s']))
 return pd.DataFrame(rows,columns=['basin_id','date','river_discharge_m3s','grid_lat','grid_lon'])
def load_river(historical=False):
 for p in ([ARCH/'river_historical.json'] if historical else [LATEST/'river.json',ARCH/'river.json']):
  try:return validate_river(unpack(p)),p.parent.name
  except (OSError,ValueError,KeyError,TypeError):continue
 raise FileNotFoundError('No valid model river record')
def gfs_url(day):return f'https://noaa-gfs-bdp-pds.s3.amazonaws.com/gfs.{day.replace("-","")}/00/atmos/gfs.t00z.pgrb2.0p25.f000'
def download_gfs(day):
 from rasterio.io import MemoryFile
 u=gfs_url(day);lines=fetch(u+'.idx',limit=1_000_000).decode().splitlines();fields={};src={}
 for i,line in enumerate(lines[:-1]):
  parts=line.split(':')
  if len(parts)<6 or parts[3] not in ('WEASD','SNOD') or parts[4]!='surface' or parts[5]!='anl':continue
  start=int(parts[1]);end=int(lines[i+1].split(':')[1])-1
  if not 0<end-start<5_000_000:raise ValueError('Invalid GRIB range')
  with urlopen(Request(u,headers={'Range':f'bytes={start}-{end}','User-Agent':'GlobalEarthDigitalTwin-Glacier-v10d'}),timeout=60) as h:
   if h.status!=206 or not h.headers.get('Content-Range','').startswith(f'bytes {start}-{end}/'):raise ValueError('Range not honored')
   raw=h.read(end-start+2)
  if len(raw)!=end-start+1 or not raw.startswith(b'GRIB') or not raw.endswith(b'7777'):raise ValueError('Invalid GRIB')
  code=parts[3];expected='[kg/(m^2)]' if code=='WEASD' else '[m]'
  with MemoryFile(raw) as m, m.open() as d:
   tag=d.tags(1)
   if d.shape!=(721,1440) or tag['GRIB_ELEMENT']!=code or tag['GRIB_UNIT']!=expected or int(tag['GRIB_VALID_TIME'].split()[0])!=int(datetime.fromisoformat(day).replace(tzinfo=timezone.utc).timestamp()) or int(tag['GRIB_FORECAST_SECONDS'].split()[0])!=0:raise ValueError('Wrong GFS message')
   y=np.array([d.xy(i,0)[1] for i in range(d.height)]);x=np.array([d.xy(0,i)[0] for i in range(d.width)])
   if not np.allclose(x,np.arange(-180,180,.25)) or not np.allclose(y,np.arange(90,-90.25,-.25)):raise ValueError('Unexpected GFS grid')
   maskx=(x>=55)&(x<=105);masky=(y>=15)&(y<=40)
   sub=d.read(1,masked=True)[np.ix_(masky,maskx)].astype(float).filled(np.nan)
   fields['swe' if code=='WEASD' else 'depth']=sub
   src[code]={'url':u,'sha256':sha(raw),'message':code}
 if set(fields)!={'swe','depth'}:raise ValueError('Incomplete GFS')
 return gfs_record(day,x[maskx],y[masky],fields,src)
def clean(a):
 a=np.asarray(a,dtype=float);return [[None if not np.isfinite(v) else float(v) for v in row] for row in a]
def gfs_record(day,x,y,fields,src):
 r=dict(kind='snow',valid_date=day,retrieved_utc=now().isoformat(),source='NOAA GFS 00 UTC f000 operational analysis; model, not station data',sources=src,lon=list(map(float,x)),lat=list(map(float,y)),fields={k:clean(v) for k,v in fields.items()},units={'swe':'mm water equivalent (= kg/m²)','depth':'m'},resolution_deg=round(float(x[1]-x[0]),5))
 return validate_snow(r)
def validate_snow(r):
 date.fromisoformat(r['valid_date']);datetime.fromisoformat(r['retrieved_utc'])
 if r['kind']!='snow' or set(r['fields'])!={'swe','depth'}:raise ValueError('Wrong snow data')
 x=np.asarray(r['lon']);y=np.asarray(r['lat']);step=r['resolution_deg']
 if step not in (.25,1.) or len(x)!=round(50/step)+1 or len(y)!=round(25/step)+1 or not np.allclose(x,np.arange(55,105+step/2,step)) or not np.allclose(y,np.arange(40,15-step/2,-step)):raise ValueError('Bad grid')
 for k,limit in [('swe',100000),('depth',1000)]:
  a=np.asarray(r['fields'][k],float);valid=a[np.isfinite(a)]
  if a.shape!=(len(y),len(x)) or not len(valid) or np.any(valid<0) or np.any(valid>limit):raise ValueError('Bad snow values')
 return r
def load_snow():
 for p in [LATEST/'snow.json',ARCH/'snow.json']:
  try:return validate_snow(unpack(p)),p.parent.name
  except (OSError,ValueError,KeyError,TypeError):continue
 raise FileNotFoundError('No valid SWE data')
def chirps_url(day):
 date.fromisoformat(day);return f'{CHIRPS}{day[:4]}/chirps-v3.0.sat.{day.replace("-",".")}.tif'
def precip_packet(raw,day):
 from rasterio.io import MemoryFile
 from rasterio.windows import from_bounds
 with MemoryFile(raw) as m,m.open() as d:
  if d.crs.to_epsg()!=4326 or d.shape!=(2400,7200) or not np.allclose(d.res,(.05,.05)) or day.replace('-','.') not in d.tags().get('TIFFTAG_DOCUMENTNAME',''):raise ValueError('Unexpected CHIRPS raster')
  win=from_bounds(*BBOX,transform=d.transform).round_offsets().round_lengths()
  a=d.read(1,window=win).astype('float32')
  a[(a<0)|(~np.isfinite(a))]=np.nan
  tr=d.window_transform(win)
  x=tr.c+(np.arange(a.shape[1])+.5)*tr.a;y=tr.f+(np.arange(a.shape[0])+.5)*tr.e
 meta=dict(kind='precip',date=day,source=chirps_url(day),raw_sha256=sha(raw),retrieved_utc=now().isoformat(),
            product='CHIRPS v3.0 final daily SAT; station-blended rainfall, daily partitioning using IMERG Late v07; mm/day',
            units='mm/day',array_sha256=sha(a.tobytes()))
 b=BytesIO();np.savez_compressed(b,grid=a,lon=x,lat=y,metadata=np.array(canonical(meta).decode()))
 return b.getvalue()
def load_precip_file(p):
 with np.load(p,allow_pickle=False) as z:
  a=z['grid'];x=z['lon'];y=z['lat'];m=json.loads(str(z['metadata'].item()))
 if m['kind']!='precip' or m['source']!=chirps_url(m['date']) or sha(a.tobytes())!=m['array_sha256'] or a.shape!=(500,1000) or not np.allclose(x,np.arange(55.025,105,.05),atol=1e-5) or not np.allclose(y,np.arange(39.975,15,-.05),atol=1e-5):raise ValueError('Invalid rainfall grid')
 if not np.isfinite(a).any() or np.any(a[np.isfinite(a)]<0):raise ValueError('Invalid rainfall values')
 return m,x,y,a
def available_precip():
 result={}
 for folder in (ARCH,LATEST):
  for p in sorted(folder.glob('precip_????????.npz')):
   try:m,*_=load_precip_file(p);result[m['date']]=p
   except (OSError,ValueError,KeyError,TypeError):continue
 return result
def rain_stats(ids,dates=None):
 refs=references();files=available_precip();rows=[]
 for day in sorted(dates or files):
  m,x,y,a=load_precip_file(files[day]);xx,yy=np.meshgrid(x,y);w=np.cos(np.radians(yy))
  for k in ids:
   g=refs[k][1];inside=contains_xy(g,xx,yy);valid=inside&np.isfinite(a);tot=w[inside].sum()
   rows.append(dict(basin_id=k,date=day,precip_mm_day=float(np.average(a[valid],weights=w[valid])) if valid.any() else None,valid_cells=int(valid.sum()),inside_cells=int(inside.sum()),valid_area_fraction=float(w[valid].sum()/tot) if tot else None))
 return pd.DataFrame(rows)
def snow_stats(ids,r):
 refs=references();xx,yy=np.meshgrid(r['lon'],r['lat']);a=np.asarray(r['fields']['swe'],float);rows=[]
 for k in ids:
  inside=contains_xy(refs[k][1],xx,yy);valid=inside&np.isfinite(a);w=np.cos(np.radians(yy[valid]))
  rows.append(dict(basin_id=k,date=r['valid_date'],sampled_grid_centres=int(inside.sum()),valid_centres=int(valid.sum()),swe_mm=float(np.average(a[valid],weights=w)) if valid.any() else None))
 return pd.DataFrame(rows)
def refresh():
 status={}
 for k in ('river','snow','rainfall'):
  try:
   if k=='river':
    r=river_record(json.loads(fetch(FLOOD,flood_params(),limit=1_000_000)));atomic(LATEST/'river.json',pack(r));status[k]=dict(status='fetched and validated',retrieved_utc=r['retrieved_utc'],series_start=r['grids'][0]['dates'][0],series_end_including_forecast=r['grids'][0]['dates'][-1]);continue
   elif k=='snow':
    try:old,_=load_snow();old=old['valid_date']
    except FileNotFoundError:old=''
    day=now().date().isoformat()
    if day<=old:status[k]=dict(status='current cache retained',valid_date=old);continue
    r=download_gfs(day);atomic(LATEST/'snow.json',pack(r));detail=day
   else:
    yr=now().year;html=fetch(CHIRPS+str(yr)+'/',limit=500_000).decode()
    dates=sorted(set(x.replace('.','-') for x in re.findall(r'chirps-v3\.0\.sat\.(\d{4}\.\d{2}\.\d{2})\.tif',html) if x.replace('.','-')<=now().date().isoformat()))
    if not dates:raise ValueError('No final daily precipitation dates')
    day=dates[-1]
    if day in available_precip():status[k]=dict(status='published cache retained',valid_date=day);continue
    packet=precip_packet(fetch(chirps_url(day)),day);target=LATEST/('precip_'+day.replace('-','')+'.npz')
    load_precip_file(BytesIO(packet));atomic(target,packet)
    # Bound dynamically retained files to three provider days; fixed archive untouched.
    for p in sorted(LATEST.glob('precip_????????.npz'))[:-3]:p.unlink()
    detail=day
   status[k]=dict(status='fetched and validated',valid_date=detail)
  except Exception as e:status[k]=dict(status='refresh failed; last-good files retained if available',error=f'{type(e).__name__}: {str(e)[:180]}')
 atomic(LATEST/'status.json',canonical(dict(checked_utc=now().isoformat(),providers=status)))
 return status
