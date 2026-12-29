"""Bounded provider polling with explicit status and last-valid cache preservation."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timezone,timedelta
import math
from . import ROOT,LATEST
from .io import req,save,get,load,now
FLOOD='https://flood-api.open-meteo.com/v1/flood'
CMR='https://cmr.earthdata.nasa.gov/search/granules.json'
USGS='https://earthquake.usgs.gov/fdsnws/event/1/query'
SITES=[('Dudh Koshi vicinity',27.57,86.73),('Bagmati vicinity',27.71,85.35),('Koshi vicinity',26.78,87.16),('Karnali vicinity',29.96,81.62)]
def flood():
 params={'latitude':','.join(str(s[1]) for s in SITES),'longitude':','.join(str(s[2]) for s in SITES),'daily':'river_discharge','past_days':14,'forecast_days':7}
 a,h=req(FLOOD,params)
 if not isinstance(a,list) or len(a)!=len(SITES):raise ValueError('model grid response')
 rows=[]
 for s,p in zip(SITES,a):
  if abs(p['latitude']-s[1])>.15 or abs(p['longitude']-s[2])>.15 or p['daily_units']['river_discharge']!='m³/s':raise ValueError('grid or units')
  t=p['daily']['time'];q=p['daily']['river_discharge']
  if not 1<=len(t)==len(q)<=32 or len(set(t))!=len(t):raise ValueError('time series')
  dt=[datetime.strptime(x,'%Y-%m-%d').date() for x in t]
  if any((y-x).days!=1 for x,y in zip(dt,dt[1:])) or not any(v is not None for v in q) or any(v is not None and (not isinstance(v,(int,float)) or not math.isfinite(v) or v<0) for v in q):raise ValueError('invalid discharge')
  for day,val in zip(t,q):
   rows.append({'site':s[0],'requested_latitude':s[1],'requested_longitude':s[2],'grid_latitude':p['latitude'],'grid_longitude':p['longitude'],'date':day,'discharge_m3_s':val,'kind':'model forecast date' if day>=datetime.now(timezone.utc).date().isoformat() else 'model past date'})
 return {'source':FLOOD,'retrieved_utc':now(),'raw_sha256':h,'rows':rows,'definition':'GloFAS modeled daily river discharge at returned grid; named vicinity not verified gauge or exact river reach.'}
def catalogue():
 end=datetime.now(timezone.utc);p={'short_name':'SWOT_L2_HR_RiverSP_D','bounding_box':'67,25,105,40','temporal':(end-timedelta(days=60)).isoformat()+','+end.isoformat(),'page_size':40,'sort_key':'-start_date'}
 a,h=req(CMR,p);rows=[]
 for x in a['feed']['entry']:
  id=x.get('producer_granule_id','')
  if 'RiverSP_Reach' not in id:continue
  rows.append({'granule_id':id,'concept_id':x.get('id'),'start_utc':x.get('time_start'),'end_utc':x.get('time_end')})
 return {'source':CMR,'raw_sha256':h,'retrieved_utc':now(),'rows':rows,'definition':'Catalogue footprint and metadata only; no discharge values downloaded.'}
def earthquakes():
 end=datetime.now(timezone.utc);start=end-timedelta(days=30)
 p={'format':'geojson','minlatitude':25,'maxlatitude':40,'minlongitude':67,'maxlongitude':105,'starttime':start.isoformat(),'endtime':end.isoformat(),'minmagnitude':3,'limit':1000,'orderby':'time'}
 a,h=req(USGS,p);rows=[]
 for f in a['features']:
  x,y,z=f['geometry']['coordinates'][:3];q=f['properties']
  if not 67<=x<=105 or not 25<=y<=40 or not math.isfinite(q['mag']):raise ValueError('event bounds')
  rows.append({'id':f['id'],'time':datetime.fromtimestamp(q['time']/1000,timezone.utc).isoformat(),'longitude':x,'latitude':y,'magnitude':q['mag'],'event_type':q['type'],'status':q['status'],'depth_km':z})
 if len({r['id'] for r in rows})!=len(rows) or len(rows)>1000:raise ValueError('event count')
 return {'source':USGS,'raw_sha256':h,'retrieved_utc':now(),'rows':rows,'definition':'Recent reported events; not predictions.'}
def swot():
 # Update pinned PLD segments without changing identity or substituting names.
 previous=get('swot')
 if not previous:raise ValueError('no initial PLD catalogue')
 url='https://ihp-wins.unesco.org/swot/v1'
 def work(p):
  try:
   q,h=req(url+'/lakes/'+p['id']+'/timeseries',{'calidad':'todas'})
   if str(q['id'])!=str(p['id']) or q['n']!=len(q['serie']) or q['n']>10000 or q['unidades'].get('wse')!='m' or q['unidades'].get('area_total')!='km2':raise ValueError('units or ID')
   if q['n']<len(p['rows']):raise ValueError('shortened time series; retain prior')
   return dict(p,rows=q['serie'],retrieved_utc=now(),status='updated',source_hashes=[h])
  except Exception as e:return dict(p,status='retained',error=type(e).__name__)
 with ThreadPoolExecutor(max_workers=4) as pool:packets=list(pool.map(work,previous['packets']))
 if not any(p['status']=='updated' for p in packets):raise ValueError('all PLD requests failed')
 return dict(previous,packets=packets,checked_utc=now(),source=url)
def refresh():
 jobs={'flood':flood,'riversp_catalogue':catalogue,'earthquakes':earthquakes,'swot':swot}
 def work(k):
  try:
   p=jobs[k]();save(LATEST/(k+'.json'),p)
   return {'provider':k,'checked_utc':now(),'status':'updated; individual PLD status retained' if k=='swot' else 'updated','rows':len(p.get('rows',p.get('packets',[])))}
  except Exception as e:return {'provider':k,'checked_utc':now(),'status':'last valid cache retained' if get(k) else 'unavailable','error':type(e).__name__+': '+str(e)[:140]}
 with ThreadPoolExecutor(max_workers=4) as pool:status=list(pool.map(work,jobs))
 try:
  p=load(ROOT/'data/glo_live_v10f/latest/coolr.json')
  if p.get('retrieved_utc','')>(get('coolr') or {}).get('retrieved_utc',''):save(LATEST/'coolr.json',p)
 except (ValueError,KeyError,OSError):pass
 status.append({'provider':'coolr','status':'prior GLO-F cached historical reports; refreshed by GLO-F workflow if installed','checked_utc':now()})
 save(LATEST/'status.json',{'checked_utc':now(),'providers':status});return status
