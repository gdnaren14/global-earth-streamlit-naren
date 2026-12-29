"""Comparisons of comparable grids only; scenarios are not calibrated flood forecasts."""
from functools import lru_cache
from datetime import datetime,timezone
from pathlib import Path
import math,json,io
import numpy as np,pandas as pd
from shapely.geometry import shape,Point
from . import ARCH,LATEST
from .io import verified,load,get,sha
from .acquire import SITES,WEATHER
GROUPS={'indus':['indus'],'ganga':['ganga'],'brahmaputra':['brahmaputra','yarlung'],'teesta':['teesta'],'koshi':['koshi'],'gandaki':['gandaki'],'karnali':['karnali']}
@lru_cache(maxsize=1)
def basins():
 d=json.loads(verified(ARCH/'basins.geojson').read_text())
 a={}
 for f in d['features']:
  g=shape(f['geometry']);p=f['properties']
  if g.is_empty or not g.is_valid or p['id'] in a:raise ValueError('study catchment geometry')
  a[p['id']]=(p,g)
 return a
@lru_cache(maxsize=1)
def glaciers():
 return pd.read_csv(verified(ARCH/'basin_glaciers.csv.gz'),low_memory=False)
def basin_inventory(ids):
 d=glaciers();rows=[]
 for id in ids:
  if id not in basins():rows.append({'basin_id':id,'boundary_available':False,'study_area_km2':None,'glacier_count':None,'reference_glacier_area_km2':None});continue
  p,g=basins()[id];a=d[d.basin_id.eq(id)].drop_duplicates('rgi_id')
  rows.append({'basin_id':id,'boundary_available':True,'study_area_km2':p['up_area_km2'],'glacier_count':len(a),'reference_glacier_area_km2':float(a.area_km2.sum())})
 return pd.DataFrame(rows)
def reference(k):
 try:return load(verified(ARCH/(k+'.json')))
 except (OSError,ValueError,KeyError,TypeError):return None
def series(packet,id,field):
 if not packet:return None,None
 r=next((r for r in packet['rows'] if r['id']==id),None)
 if r is None:return None,None
 t=pd.to_datetime(r['dates']);v=pd.to_numeric(pd.Series(r['values'][field]),errors='coerce')
 return pd.DataFrame({'date':t,'value':v}),r
def point_table():
 a=get('discharge');rows=[]
 for r in (a or {}).get('rows',[]):
  id=r['id'];x,y=r['grid_lon'],r['grid_lat'];row={'basin_id':id,'label':r['label'],'requested_lat':r['requested_lat'],'requested_lon':r['requested_lon'],'grid_lat':y,'grid_lon':x,'within_reference':basins()[id][1].covers(Point(x,y)) if id in basins() else None,'reference_available':id in basins()}
  rows.append(row)
 return pd.DataFrame(rows)
def season_percentile(current,historical,id,field,window=15,min_years=15,wet_only=False):
 """Reference same-grid seasonal empirical percentile; no recurrence or warning implication."""
 if not 0<=window<=45 or not 1<=min_years<=20:raise ValueError('reference settings')
 d,r=series(current,id,field);ref,q=series(historical,id,field)
 if d is None:return pd.DataFrame()
 out=d.rename(columns={'value':field}).copy()
 for k in ('reference_median','reference_p95','percentile','reference_n','reference_years','above_reference_p95'):out[k]=np.nan
 out['comparison_status']='reference missing or mismatched'
 if ref is None or abs(r['grid_lat']-q['grid_lat'])>1e-6 or abs(r['grid_lon']-q['grid_lon'])>1e-6 or r['units'].get(field)!=q['units'].get(field):return out
 # Leap day maps to February 28; use a 365-day circular calendar.
 def day(t):return pd.Timestamp(2001,t.month,min(t.day,28) if t.month==2 else t.day).day_of_year
 rd=ref.date.map(day).to_numpy();rv=ref.value.to_numpy();years=ref.date.dt.year.to_numpy()
 for i,row in out.iterrows():
  a=day(row.date);delta=np.abs(rd-a);mask=(np.minimum(delta,365-delta)<=window)&np.isfinite(rv)
  if wet_only:mask &= rv>=1.0
  v=rv[mask];yr=len(set(years[mask]));x=row[field]
  out.loc[i,['reference_n','reference_years']]=[len(v),yr]
  if len(v)<100 or yr<min_years or not np.isfinite(x):out.loc[i,'comparison_status']='insufficient reference or sample';continue
  p95=np.quantile(v,.95);p=(np.count_nonzero(v<x)+.5*np.count_nonzero(v==x))/len(v)*100
  out.loc[i,['reference_median','reference_p95','percentile','above_reference_p95']]=[np.median(v),p95,p,float(x>p95)]
  out.loc[i,'comparison_status']='research comparison (wet-day reference)' if wet_only else 'research comparison'
 return out
def discharge_table(id):
 d=season_percentile(get('discharge'),reference('discharge_reference'),id,'river_discharge')
 if not d.empty:
  t=(get('discharge') or {}).get('retrieval_date')
  d['model_period']=np.where(d.date>=pd.Timestamp(t),'forecast-date grid value','past-date grid value')
  d.insert(0,'basin_id',id)
 return d
def rain_table(id):
 return season_percentile(get('weather'),reference('weather_reference'),id,'precipitation_sum',wet_only=True)
def runoff(id,initial_swe=100.,factor=3.,coefficient=.5,rain_snow_threshold=0.,snow_density=100.):
 """Illustrative daily SWE reservoir with snowfall depth converted by assumed density.
  Measured/reanalysis total precipitation is separated into assumed snowfall water and rain;
  no calibrated runoff, no glacier ice melt, no field forecast.
 """
 if not 0<=initial_swe<=3000 or not 0<=factor<=12 or not 0<=coefficient<=1 or not -5<=rain_snow_threshold<=5 or not 30<=snow_density<=300:raise ValueError('scenario parameters')
 a=get('weather')
 if not a:return pd.DataFrame()
 r=next((r for r in a['rows'] if r['id']==id),None)
 if not r:return pd.DataFrame()
 t=r['values']['temperature_2m_mean'];p=r['values']['precipitation_sum'];snow=r['values']['snowfall_sum'];s=initial_swe;out=[]
 for day,T,P,S in zip(r['dates'],t,p,snow):
  if T is None or P is None or S is None:
   out.append({'date':day,'status':'missing forcing; subsequent state unknown'});s=None;continue
  if s is None:out.append({'date':day,'status':'state unknown after forcing gap'});continue
  # Snowfall cm * density kg/m3 / 100 (mm water equiv); cap at total precip.
  solid=min(P,S*snow_density/100) if T<=rain_snow_threshold else 0.
  rain=P-solid;start=s;s+=solid;melt=min(s,max(T-rain_snow_threshold,0)*factor);s-=melt
  liquid=rain+melt;runoff=coefficient*liquid
  out.append({'date':day,'temperature_C':T,'total_precipitation_mm':P,'assumed_snow_input_mm_we':solid,'liquid_rain_mm':rain,'melt_mm_we':melt,'SWE_end_mm':s,'runoff_index_mm':runoff,'retained_liquid_mm':liquid-runoff,'mass_residual_mm':start+P-s-runoff-(liquid-runoff),'status':'hypothetical uncalibrated point scenario'})
 return pd.DataFrame(out)
def viirs():
 p=get('viirs')
 if not p:return None,None
 r=p['rows'][0];f=r['file']
 if Path(f).name!=f or not f.startswith('viirs_') or not f.endswith('.png'):raise ValueError('unexpected file')
 b=(LATEST/f).read_bytes()
 if sha(b)!=r['sha256']:raise ValueError('imagery digest')
 return b,r
def historical_events():
 p=reference('gdacs_history');d=pd.DataFrame((p or {}).get('rows',[]))
 manual=pd.read_csv(verified(ARCH/'case_studies.csv'),dtype=str)
 return d,manual
def official_snapshot():
 p=get('official');return p or {'rows':[],'status':'not available'}
def warning_rows(p,at=None):
 """Do not label partial feeds all-clear. Reject expired/test/cancel/update ambiguity."""
 at=pd.Timestamp(at or datetime.now(timezone.utc))
 if at.tzinfo is None:raise ValueError('UTC required')
 d=pd.DataFrame(p.get('rows',[]))
 if d.empty:return pd.DataFrame(columns=['event','sent','expires','source_url','review_status'])
 d=d.copy();d['review_status']='unverified snapshot'
 for i,r in d.iterrows():
  a=pd.to_datetime(r.get('sent'),utc=True,errors='coerce');e=pd.to_datetime(r.get('expires'),utc=True,errors='coerce')
  status='candidate official bulletin; confirm at source' if r.get('status')=='Actual' and r.get('msg_type') in ('Alert','Update') and pd.notna(a) and pd.notna(e) and a<=at<e else 'expired, nonactual, incomplete, or cancellation'
  d.loc[i,'review_status']=status
 return d
def import_catalogue(buf):
 if len(buf)>5_000_000:raise ValueError('size')
 d=pd.read_csv(io.BytesIO(buf),dtype=str,keep_default_na=False)
 cols=['event_id','start_date','end_date','name','source_url','longitude','latitude','source']
 if list(d)!=cols or not 1<=len(d)<=10000 or (d=='').any().any() or d.event_id.duplicated().any():raise ValueError('schema')
 for k in ('start_date','end_date'):
  if not d[k].str.fullmatch(r'\d{4}-\d{2}-\d{2}').all() or pd.to_datetime(d[k],errors='coerce').isna().any():raise ValueError('date')
 if (d.end_date<d.start_date).any():raise ValueError('date order')
 for k,lo,hi in [('longitude',-180,180),('latitude',-90,90)]:
  d[k]=pd.to_numeric(d[k],errors='coerce')
  if not d[k].between(lo,hi).all():raise ValueError('coordinates')
 from urllib.parse import urlsplit
 if any(urlsplit(v).scheme!='https' or not urlsplit(v).hostname for v in d.source_url):raise ValueError('source URL')
 d['provenance_status']='user supplied; not independently verified';return d
def flood_mask(buf,source_id):
 """Import normalized classified raster only, not WMS colors; EPSG:6933 equal area, no reprojection.
 0 valid nonflood, 1 mapped flood, 2 permanent water, 255 unknown/nodata.
 """
 if not source_id.strip() or len(buf)>12_000_000:raise ValueError('source identity or size')
 import rasterio
 from rasterio.io import MemoryFile
 with MemoryFile(buf) as mem,mem.open() as r:
  if r.count!=1 or r.width*r.height>1_000_000 or r.crs is None or r.crs.to_epsg()!=6933 or r.nodata!=255 or r.dtypes[0]!='uint8':raise ValueError('normalized uint8 EPSG:6933 raster with nodata 255 required')
  a=r.read(1);p=abs(r.transform.a*r.transform.e-r.transform.b*r.transform.d)/1e6
  if not math.isfinite(p) or not 0<p<=100:raise ValueError('pixel area')
  if not np.isin(a,[0,1,2,255]).all():raise ValueError('unknown classification; do not infer classes from rendered image')
  counts={str(k):int(np.count_nonzero(a==k)) for k in (0,1,2,255)}
  return {'source_id':source_id,'mapped_flood_km2':counts['1']*p,'permanent_water_km2':counts['2']*p,'valid_coverage_km2':(counts['0']+counts['1']+counts['2'])*p,'unknown_km2':counts['255']*p,'pixel_area_km2':p,'pixel_counts':counts,'provenance_status':'user-provided normalized classes; source not independently verified'}
