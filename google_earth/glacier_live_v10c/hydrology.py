"""Educational water balance and abstract scenario tools; no flood warning or inundation model."""
import numpy as np
import pandas as pd
from io import BytesIO
def positive(v,name,allowzero=False):
 if not np.isfinite(v) or v<0 or (not allowzero and v==0):raise ValueError(f'{name} must be finite and '+('nonnegative' if allowzero else 'positive'))
 return float(v)

def stage_csv(data):
 if len(data)>2_000_000:raise ValueError('CSV exceeds 2 MB')
 d=pd.read_csv(BytesIO(data))
 required=['date','level_m','datum','source']
 if not set(required)<=set(d):raise ValueError('Required columns: '+', '.join(required))
 if not 2<=len(d)<=10000:raise ValueError('2–10000 observations required')
 d=d[required].copy();d['date']=pd.to_datetime(d.date,utc=True,errors='raise');d['level_m']=pd.to_numeric(d.level_m,errors='raise')
 if d.date.isna().any() or not np.isfinite(d.level_m).all() or d.date.duplicated().any() or d.datum.isna().any() or d.source.isna().any():raise ValueError('Invalid dates, levels, source or datum')
 if d.datum.astype(str).str.strip().nunique()!=1 or d.datum.astype(str).str.strip().eq('').any() or d.source.astype(str).str.strip().eq('').any():raise ValueError('Use one explicit vertical datum and named sources')
 d=d.sort_values('date');d['change_from_first_m']=d.level_m-d.level_m.iloc[0];return d

def volume_bracket(area_m2,shallow,deep):
 """Assumed mean depths, not bathymetry or an empirical Imja estimate."""
 a=positive(area_m2,'Area');lo=positive(shallow,'Lower mean depth');hi=positive(deep,'Upper mean depth')
 if lo>hi:raise ValueError('Depth bounds reversed')
 return a*lo,a*hi

def abstract_hydrograph(volume_m3,duration_h,rise_fraction=.35,n=241):
 """Unlocated triangular discharge pulse with exactly mass-conserving integration."""
 v=positive(volume_m3,'Assumed released volume');t=positive(duration_h,'Assumed duration')*3600
 if not .05<=rise_fraction<=.95 or not 3<=n<=10001:raise ValueError('Invalid shape')
 peak=2*v/t;tp=t*rise_fraction
 times=np.unique(np.r_[np.linspace(0,t,n),tp]);rates=peak*np.minimum(times/tp,(t-times)/(t-tp));rates[[0,-1]]=0
 return pd.DataFrame({'hours':times/3600,'scenario_discharge_m3_s':rates})

def snowmelt(temp_c,precip_mm,initial_swe_mm,ddf,snow_area_km2,coefficient=.65,threshold=0):
 """Daily degree-day bucket, all precipitation below threshold stored as SWE.
 Above-threshold precipitation plus melt routed by a fixed runoff coefficient; no routing.
 Input precip is total water-equivalent, never snowfall depth; volume accounting explicit.
 """
 t=np.asarray(temp_c,float);p=np.asarray(precip_mm,float)
 if t.ndim!=1 or p.shape!=t.shape or not len(t) or len(t)>10000 or not np.isfinite(t).all() or not np.isfinite(p).all() or np.any(p<0):raise ValueError('Aligned finite daily input and nonnegative precipitation required')
 swe=positive(initial_swe_mm,'Initial SWE',True);ddf=positive(ddf,'DDF',True);area=positive(snow_area_km2,'Illustrative area')
 if not 0<=coefficient<=1 or not np.isfinite(threshold):raise ValueError('Invalid coefficient/threshold')
 rows=[]
 for i,(temp,pr) in enumerate(zip(t,p)):
  prev=swe;snow=pr if temp<=threshold else 0.;rain=pr-snow;melt=min(prev+snow,ddf*max(temp-threshold,0.));swe=prev+snow-melt
  liquid=rain+melt;runoff=liquid*coefficient;retained=liquid-runoff
  rows.append((temp,pr,snow,rain,melt,swe,runoff,runoff*1000*area,retained,prev+pr-swe-runoff-retained))
 return pd.DataFrame(rows,columns=['temp_c','precip_mm','snow_input_swe_mm','rain_mm','melt_mm','swe_end_mm','runoff_mm','runoff_m3_day','unrouted_retained_mm','balance_error_mm'])

def scenarios(temp,precip,initial,ddf,area,coeff):
 rows=[]
 for warming in (0,1,2,3):
  for factor in (.75,1,1.25):
   d=snowmelt(np.asarray(temp)+warming,np.asarray(precip)*factor,initial,ddf,area,coeff)
   rows.append({'temperature_offset_c':warming,'precipitation_factor':factor,'melt_mm':float(d.melt_mm.sum()),'runoff_m3':float(d.runoff_m3_day.sum()),'end_swe_mm':float(d.swe_end_mm.iloc[-1])})
 return pd.DataFrame(rows)
