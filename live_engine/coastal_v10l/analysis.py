"""Research diagnostics. No calibrated fish-stock forecasts or fishing-ground advisories."""
import math
import numpy as np
import pandas as pd
def stats(o,year):
    rows=[dict(**r,**o['countries'][r['code']]) for r in o['rows'] if r['year']==year]
    return pd.DataFrame(rows,columns=['code','year','value','country','lat','lon'])
def trend(o,code):
    return pd.DataFrame([r for r in o['rows'] if r['code']==code],columns=['code','year','value']).sort_values('year')
def productivity(chl,rate,depth,light):
    """Uniform-layer illustrative carbon fixation scenario, mg C/m²/day."""
    v=np.asarray(chl,float)
    if not np.all(np.isfinite(v)) or np.any(v<0) or not 0<=rate<=100 or not 0<=depth<=200 or not 0<=light<=1:raise ValueError('Invalid productivity inputs')
    return v*rate*depth*light
def upwelling(rows):
    """Latitude-band offshore minus eastward sea-temperature contrast; fixed windows, not coastline-relative."""
    d=pd.DataFrame(rows);out=[]
    for y in range(12,16):
        q=d[(d.lat>=y)&(d.lat<y+1)]
        near=q[(q.lon>=73.5)&(q.lon<75.0)];off=q[(q.lon>=70.5)&(q.lon<72.0)]
        out.append(dict(lat_band=f'{y}–{y+1}°N',near_cells=len(near),offshore_cells=len(off),eastward_C=near.value.mean(),offshore_C=off.value.mean(),contrast_C=off.value.mean()-near.value.mean()))
    return pd.DataFrame(out)
def foodweb(days,initial,growth,grazing,predation,recycle):
    """Four-box closed illustrative carbon system (nutrient-equivalent, producer, grazer, fish)."""
    x=np.asarray(initial,dtype=float)
    if x.shape!=(4,) or not np.all(np.isfinite(x)) or np.any(x<0) or not 1<=days<=365 or not all(0<=r<=1 for r in (growth,grazing,predation,recycle)):raise ValueError('Invalid food web parameter')
    out=[x.copy()]
    for i in range(days):
        n,p,z,f=x
        a=n*growth*p/(1+p);b=p*grazing*z/(1+z);c=z*predation*f/(1+f);d=f*recycle
        x=np.array([n-a+.25*b+.3*c+d,p+a-b,z+.75*b-c,f+.7*c-d])
        out.append(x.copy())
    return pd.DataFrame(out,columns=['Nutrient equivalent','Producer','Grazer','Fish compartment']).rename_axis('Day')
def thermal_filter(rows,lo,hi):
    if not -3<=lo<=hi<=45:raise ValueError('Invalid temperature band')
    d=pd.DataFrame(rows);d['in_band']=(d.value>=lo)&(d.value<=hi);return d
def oxygen_mass(v,density=1025):
    """Approximate concentration in mg/L; constant user-specified seawater density kg/m³."""
    v=np.asarray(v,float)
    if not np.all(np.isfinite(v)) or np.any(v<0) or not 1000<=density<=1040:raise ValueError('Invalid oxygen conversion')
    return v*31.998*density/1_000_000
def import_aqua(raw):
    if len(raw)>2_000_000:raise ValueError('CSV too large')
    d=pd.read_csv(__import__('io').BytesIO(raw))
    if not {'site','lat','lon','date','production_t'}.issubset(d.columns) or len(d)>20000:raise ValueError('Expected site,lat,lon,date,production_t; max 20,000 rows')
    d=d[['site','lat','lon','date','production_t']].copy()
    for k in ['lat','lon','production_t']:d[k]=pd.to_numeric(d[k],errors='raise')
    if d.empty or d.isna().any().any() or not np.isfinite(d[['lat','lon','production_t']]).all().all() or not d.lat.between(-90,90).all() or not d.lon.between(-180,180).all() or (d.production_t<0).any():raise ValueError('Missing/invalid coordinates or production')
    d['date']=pd.to_datetime(d.date,format='%Y-%m-%d',errors='raise')
    if d.duplicated(['site','date']).any():raise ValueError('Duplicate site/date')
    return d
