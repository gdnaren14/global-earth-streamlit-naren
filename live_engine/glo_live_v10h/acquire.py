"""Bounded provider retrieval with provenance; no synthetic replacement of observations."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timezone,timedelta,date
from pathlib import Path
import math,io,json
import pandas as pd
from PIL import Image
from . import ARCH,LATEST
from .io import req,raw,save,get,now,sha,atomic,save_reference
FLOOD='https://flood-api.open-meteo.com/v1/flood'
ERA='https://archive-api.open-meteo.com/v1/archive'
GIBS='https://gibs.earthdata.nasa.gov/wms/epsg4326/best/wms.cgi'
GDACS='https://www.gdacs.org/gdacsapi/api/events/geteventlist/SEARCH'
# Fixed prior exploratory grid requests; Teesta is unverified vicinity, not gauged flow.
SITES=[('indus','Indus — Kotri vicinity',25.46,68.27),('ganga','Ganga — Farakka vicinity',24.9,87.88),('brahmaputra','Brahmaputra — Dhubri vicinity',25.92,89.93),('yarlung','Upper Yarlung Tsangpo — Nuxia vicinity',29.46,94.67),('teesta','Teesta — Kaunia vicinity',25.788111,89.437680),('koshi','Koshi — Chatara vicinity',26.87,87.12),('gandaki','Gandaki — Devghat vicinity',27.72,84.38),('karnali','Karnali — Chisapani vicinity',28.64,81.23)]
WEATHER=[('karnali_hma','Upper Karnali mountain vicinity',30.03,81.78),('gandaki_hma','Upper Gandaki mountain vicinity',28.72,83.88),('koshi_hma','Upper Koshi mountain vicinity',27.90,86.92),('teesta_hma','Upper Teesta mountain vicinity',27.90,88.25)]
BBOX=(66,23,98,36)
def today():return datetime.now(timezone.utc).date()
def coords(sites):return {'latitude':','.join(str(s[2]) for s in sites),'longitude':','.join(str(s[3]) for s in sites),'timezone':'GMT'}
def canonical_days(start,end):return [(start+timedelta(days=i)).isoformat() for i in range((end-start).days+1)]
def grid_rows(a,sites,fields,expected=None):
 if not isinstance(a,list) or len(a)!=len(sites):raise ValueError('site response count')
 rows=[]
 for s,p in zip(sites,a):
  x,y=float(p['longitude']),float(p['latitude'])
  if not math.isfinite(x+y) or abs(y-s[2])>.26 or abs(x-s[3])>.26:raise ValueError('unexpected returned grid')
  if p.get('utc_offset_seconds')!=0:raise ValueError('not UTC')
  t=p['daily']['time'];d=[date.fromisoformat(k) for k in t]
  if not 1<=len(t)<=12000 or len(t)!=len(set(t)) or any((v-u).days!=1 for u,v in zip(d,d[1:])) or expected is not None and t!=expected:raise ValueError('time grid')
  values={}
  for k,(unit,lo,hi) in fields.items():
   v=p['daily'][k]
   if p['daily_units'].get(k)!=unit or len(v)!=len(t) or not any(z is not None for z in v) or any(z is not None and (not isinstance(z,(int,float)) or not math.isfinite(z) or not lo<=z<=hi) for z in v):raise ValueError('field schema '+k)
   values[k]=v
  rows.append({'id':s[0],'label':s[1],'requested_lat':s[2],'requested_lon':s[3],'grid_lat':y,'grid_lon':x,'dates':t,'values':values,'units':{k:v[0] for k,v in fields.items()}})
 return rows
Q={'river_discharge':('m³/s',0,1e7)}
W={'temperature_2m_mean':('°C',-90,65),'precipitation_sum':('mm',0,1500),'snowfall_sum':('cm',0,500)}
def discharge(historical=False):
 p=dict(coords(SITES),daily='river_discharge')
 if historical:
  start,end=date(2001,1,1),date(2020,12,31);p.update(start_date=str(start),end_date=str(end))
 else:p.update(past_days=30,forecast_days=7);start=end=None
 a,h=req(FLOOD,p,limit=15_000_000)
 rows=grid_rows(a,SITES,Q,canonical_days(start,end) if historical else None)
 return {'source':FLOOD,'parameters':p,'retrieved_utc':now(),'retrieval_date':str(today()),'raw_sha256':h,'rows':rows,'kind':'GloFAS model grid; default v4 seamless; not gauge observations or official warnings','historical':historical}
def weather(historical=False):
 start,end=(date(2001,1,1),date(2020,12,31)) if historical else (today()-timedelta(days=37),today()-timedelta(days=7))
 p=dict(coords(WEATHER),start_date=str(start),end_date=str(end),daily=','.join(W),models='era5')
 a,h=req(ERA,p,limit=15_000_000)
 rows=grid_rows(a,WEATHER,W,canonical_days(start,end))
 return {'source':ERA,'parameters':p,'retrieved_utc':now(),'raw_sha256':h,'rows':rows,'kind':'ERA5 grid reanalysis, point samples; not basin spatial averages or field observations','historical':historical}
def flood_image(day):
 if date.fromisoformat(day)>today():raise ValueError('future date')
 p=dict(SERVICE='WMS',VERSION='1.1.1',REQUEST='GetMap',LAYERS='VIIRS_Combined_Flood_3-Day',STYLES='',SRS='EPSG:4326',BBOX=','.join(map(str,BBOX)),WIDTH=960,HEIGHT=390,FORMAT='image/png',TIME=day,TRANSPARENT='TRUE')
 b=raw(GIBS,p,limit=5_000_000)
 with Image.open(io.BytesIO(b)) as im:
  if im.format!='PNG' or im.size!=(960,390):raise ValueError('image format')
  rgb=im.convert('RGBA');colors=rgb.getcolors(maxcolors=1_000_000);opaque=sum(n for n,c in colors if c[3]>0)
 f='viirs_'+day+'_'+sha(b)[:12]+'.png';atomic(LATEST/f,b)
 return {'file':f,'sha256':sha(b),'requested_date':day,'retrieved_utc':now(),'bbox':list(BBOX),'width':960,'height':390,'nontransparent_pixels':opaque,'source':GIBS,'parameters':p,'definition':'Rendered VIIRS 3-day flood layer. Requested date is not independent confirmation of acquisition/coverage; transparent pixels unknown, not dry; no flood area calculated.'}
def imagery():
 day=today()-timedelta(days=2)
 data=flood_image(str(day))
 # Retain blank layer as explicitly unconfirmed, never substitute historical image under current date.
 return {'source':GIBS,'retrieved_utc':now(),'rows':[data]}
def history():
 # Official API reports: historical archival searches, not a complete event inventory.
 p={'eventlist':'FL','fromdate':'2022-01-01','todate':'2025-12-31','alertlevel':'red;orange;green'}
 a,h=req(GDACS,p,limit=20_000_000)
 if a.get('type')!='FeatureCollection':raise ValueError('invalid GDACS response')
 out=[];seen=set()
 for f in a.get('features',[]):
  g=f.get('geometry') or {};v=f.get('properties') or {}
  if g.get('type')!='Point' or v.get('eventtype')!='FL':continue
  x,y=map(float,g['coordinates'][:2])
  if not (66<=x<=98 and 23<=y<=36):continue
  id=str(v.get('eventid',''));t=str(v.get('fromdate',''))[:10]
  if not id or id in seen:continue
  try:date.fromisoformat(t)
  except ValueError:continue
  seen.add(id);out.append({'source':'GDACS','event_id':id,'name':str(v.get('name') or v.get('eventname') or 'Reported flood'),'start_date':t,'end_date':str(v.get('todate',''))[:10],'country':str(v.get('country','')),'longitude':x,'latitude':y,'source_url':'https://www.gdacs.org/report.aspx?eventtype=FL&eventid='+id})
 return {'source':GDACS,'parameters':p,'raw_sha256':h,'retrieved_utc':now(),'rows':out,'definition':'GDACS flood event centre points within geographic rectangle. No completeness guarantee or observed flood polygons.'}
def initial_baselines():
 for k,fn in [('discharge_reference',lambda:discharge(True)),('weather_reference',lambda:weather(True))]:
  try:
   p=fn();save_reference(k,p);print(k,len(p['rows']),flush=True)
  except Exception as e:print(k,type(e).__name__,str(e)[:250],flush=True)
def refresh():
 from .official import fetch
 jobs={'discharge':discharge,'weather':weather,'viirs':imagery,'official':fetch}
 def one(k):
  try:
   p=jobs[k]();save(LATEST/(k+'.json'),p);return {'provider':k,'status':'retrieved','count':len(p['rows']),'checked_utc':now()}
  except Exception as e:return {'provider':k,'status':'last valid cache retained' if get(k) else 'unavailable','reason':str(e)[:160],'checked_utc':now()}
 with ThreadPoolExecutor(max_workers=4) as pool:out=list(pool.map(one,jobs))
 save(LATEST/'status.json',{'checked_utc':now(),'providers':out});return out
