"""Validated, bounded public APIs; separate last-good model products and metadata."""
from datetime import datetime,timezone,timedelta
import hashlib,json,os,tempfile
import numpy as np
import pandas as pd
import requests
from . import ARCH,LATEST
POINTS=[('Nepal Himalaya sample',27.57,86.73),('Uttarakhand sample',29.96,79.03),('Upper Ganga region sample',30.14,78.60),('Eastern Himalaya foreland sample',26.78,95.66)]
BBOX='86.90,27.875,86.965,27.925'
def now():return datetime.now(timezone.utc)
def digest(payload):return hashlib.sha256(json.dumps(payload,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()
def assemble(kind,raw,source,params,retrieved=None):
 if kind=='river':
  if not isinstance(raw,list) or len(raw)!=len(POINTS):raise ValueError('Expected four GloFAS grids')
  for d,(_,lat,lon) in zip(raw,POINTS):
   validate_daily(d,{'river_discharge':'m³/s'})
   q=d['daily']['river_discharge']
   if any(x is not None and x<0 for x in q) or abs(d['latitude']-lat)>.5 or abs(d['longitude']-lon)>.5:raise ValueError('Invalid river grid')
 elif kind in ('weather','summer'):
  validate_daily(raw,{'temperature_2m_mean':'°C','precipitation_sum':'mm','snowfall_sum':'cm'})
  if any(x is not None and x<0 for x in raw['daily']['precipitation_sum']):raise ValueError('Negative precipitation')
 elif kind=='optical_catalogue':
  if not isinstance(raw.get('features'),list):raise ValueError('Malformed catalogue')
 elif kind=='sar_catalogue':
  if not isinstance(raw.get('value'),list):raise ValueError('Malformed catalogue')
 else:raise ValueError('Unknown product')
 body={'kind':kind,'retrieved_utc':retrieved or now().isoformat(),'source':source,'parameters':params,'payload':raw}
 return {'record':body,'sha256':digest(body)}

def validate_daily(d,wanted):
 if d.get('utc_offset_seconds')!=0 or not np.isfinite(float(d['latitude'])) or not np.isfinite(float(d['longitude'])):raise ValueError('GMT grid required')
 day=d['daily'];date=pd.to_datetime(day['time'],format='%Y-%m-%d',errors='raise')
 if not 1<=len(date)<=400 or not date.is_monotonic_increasing or date.duplicated().any():raise ValueError('Bad dates')
 if len(date)>1 and not np.all(np.diff(date.values).astype('timedelta64[D]')==np.timedelta64(1,'D')):raise ValueError('Non-daily dates')
 for k,u in wanted.items():
  if d['daily_units'].get(k)!=u or len(day[k])!=len(date):raise ValueError('Wrong units/length')
  if any(x is not None and (not isinstance(x,(int,float)) or not np.isfinite(x)) for x in day[k]):raise ValueError('Invalid values')

def read(kind,prefer_latest=True):
 paths=[LATEST/(kind+'.json'),ARCH/(kind+'.json')] if prefer_latest else [ARCH/(kind+'.json')]
 for p in paths:
  if not p.exists():continue
  try:
   d=json.loads(p.read_text())
   if d['record']['kind']!=kind or digest(d['record'])!=d['sha256']:raise ValueError('Bad digest')
   return d['record'],('latest' if p.parent==LATEST else 'archive')
  except (ValueError,KeyError,TypeError,OSError):continue
 raise FileNotFoundError('No validated '+kind+' data')

def atomic(path,data):
 path.parent.mkdir(parents=True,exist_ok=True)
 with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:
  tmp=f.name;f.write(json.dumps(data,indent=2,allow_nan=False).encode())
 try:os.replace(tmp,path)
 finally:
  if os.path.exists(tmp):os.unlink(tmp)
def requests_spec():
 end=now();start=(end-timedelta(days=30)).strftime('%Y-%m-%dT%H:%M:%SZ')
 return {
 'river':('https://flood-api.open-meteo.com/v1/flood',{'latitude':','.join(str(p[1]) for p in POINTS),'longitude':','.join(str(p[2]) for p in POINTS),'daily':'river_discharge','past_days':14,'forecast_days':7,'timezone':'GMT'}),
 'weather':('https://api.open-meteo.com/v1/forecast',{'latitude':27.898,'longitude':86.926,'daily':'temperature_2m_mean,precipitation_sum,snowfall_sum','hourly':'snow_depth','past_days':7,'forecast_days':7,'timezone':'GMT'}),
 'optical_catalogue':('https://earth-search.aws.element84.com/v1/search',{'collections':'sentinel-2-l2a','bbox':BBOX,'datetime':start+'/'+end.strftime('%Y-%m-%dT%H:%M:%SZ'),'limit':12}),
 'sar_catalogue':('https://catalogue.dataspace.copernicus.eu/odata/v1/Products',{'$filter':f"Collection/Name eq 'SENTINEL-1' and contains(Name,'GRDH') and ContentDate/Start ge {start} and OData.CSC.Intersects(area=geography'SRID=4326;POLYGON((86.90 27.875,86.965 27.875,86.965 27.925,86.90 27.925,86.90 27.875))')",'$top':12,'$orderby':'ContentDate/Start desc'})}
def fetch(url,params):
 with requests.get(url,params=params,timeout=(15,45),stream=True) as r:
  r.raise_for_status();buf=bytearray()
  for c in r.iter_content(65536):
   buf.extend(c)
   if len(buf)>8_000_000:raise ValueError('Provider body too large')
 return json.loads(buf)
def refresh():
 spec=requests_spec();status={}
 from concurrent.futures import ThreadPoolExecutor
 def one(item):
  k,(url,params)=item
  try:
   raw=fetch(url,params);record=assemble(k,raw,url,params);atomic(LATEST/(k+'.json'),record);return k,{'status':'fetched','retrieved_utc':record['record']['retrieved_utc']}
  except (requests.RequestException,ValueError,KeyError,TypeError,OSError) as e:
   try:r,location=read(k);return k,{'status':'retained '+location,'retrieved_utc':r['retrieved_utc'],'error':type(e).__name__}
   except FileNotFoundError:return k,{'status':'unavailable','error':type(e).__name__}
 with ThreadPoolExecutor(max_workers=4) as ex:status=dict(ex.map(one,spec.items()))
 o={'checked_utc':now().isoformat(),'products':status,'definition':'Model time series and satellite catalogue metadata only; fixed imagery not updated.'};atomic(LATEST/'refresh_status.json',o);return o

def daily(d):
 return pd.DataFrame(d['daily']).assign(time=lambda x:pd.to_datetime(x.time,utc=True)).set_index('time')

def catalogue_rows():
 out=[]
 for kind in ('optical_catalogue','sar_catalogue'):
  try:r,loc=read(kind)
  except FileNotFoundError:continue
  if kind=='optical_catalogue':
   for f in r['payload']['features']:
    p=f.get('properties',{});out.append({'sensor':'Sentinel-2','id':f['id'],'date':p.get('datetime'),'cloud_pct':p.get('eo:cloud_cover'),'geometry':f.get('geometry'),'retrieved':r['retrieved_utc']})
  else:
   for f in r['payload']['value']:
    if 'GRDH' not in f.get('Name',''):continue
    out.append({'sensor':'Sentinel-1 GRD','id':f['Name'],'date':f.get('ContentDate',{}).get('Start'),'cloud_pct':None,'geometry':f.get('GeoFootprint'),'retrieved':r['retrieved_utc']})
 return out
