"""Spatial subset, area-weighted sampled summary, and explicitly conditional scenarios."""
import math
import numpy as np
import pandas as pd
from . import providers as p
FIELDS={'sst':('Sea surface temperature (°C)','turbo',-3,35),'anomaly':('SST anomaly (°C)','RdBu_r',-4,4),'category':('Daily CRW thermal anomaly category','viridis',0,5),'duration':('Ongoing CRW event duration (days)','magma',0,60),'uncertainty':('CRW uncertainty period (days)','cividis',0,6),'swe':('Snow water equivalent (mm)','Blues',0,300),'depth':('Snow depth (m)','Blues',0,2),'presence':('SWE threshold exceeded (0/1)','Blues',0,1),'permafrost':('Estimated permafrost fraction','viridis',0,1),'difference':('Estimated fractional change','RdBu_r',-1,1),'decline':('Positive SWE decline (mm)','YlOrRd',0,50),'mwe':('Annual mass change (m w.e.)','RdBu',-3,3),'area_km2':('Lake area (km²)','viridis',0,1),'expansion_km2_y':('Lake expansion rate (km²/year)','RdBu_r',-.1,.1)}
def points(grid,field):
    y=np.asarray(grid['lat'],float);x=np.asarray(grid['lon'],float);v=np.asarray(grid['fields'][field],float)
    if v.shape!=(len(y),len(x)):raise ValueError('Grid shape mismatch')
    X,Y=np.meshgrid(x,y);m=np.isfinite(v)
    return pd.DataFrame({'latitude':Y[m],'longitude':X[m],field:v[m]})
def subset(d,window):
    w,e,s,n=window
    return d[d.longitude.between(w,e)&d.latitude.between(s,n)].copy()
def weighted(d,key):
    if d.empty:return math.nan
    w=np.cos(np.deg2rad(d.latitude.to_numpy(float)))
    v=d[key].to_numpy(float);m=np.isfinite(v)&(w>0)
    return float(np.average(v[m],weights=w[m])) if m.any() else math.nan
def ocean_frame(o,region,field):
    return points(o['regions'][region],field)
def ocean_trend(region,field):
    rows=[]
    for day in p.ocean_dates():
        o,_=p.load(p.daykey(day));d=ocean_frame(o,region,field)
        if field=='category':value=100*weighted(d.assign(mhw_related=(d[field]>=1).astype(float)),'mhw_related')
        else:value=weighted(d,field)
        rows.append([day,value,len(d)])
    return pd.DataFrame(rows,columns=['date','value','valid_samples']).set_index('date')
def gfs_grid(o,field,threshold=1.):
    if field=='presence':
        v=np.asarray(o['fields']['swe'],float)
        return dict(lat=o['lat'],lon=o['lon'],fields={'presence':np.where(np.isfinite(v),(v>=threshold).astype(float),np.nan)})
    return o
def old_snow_grid(o,idx,field,threshold=1.):
    v=np.array(o['swe'][idx],float)
    if field=='presence':v=np.where(np.isfinite(v),(v>=threshold).astype(float),np.nan)
    return dict(lat=o['lat'],lon=o['lon'],fields={field:v})
def snow_decline(earlier,later):
    if earlier['lat']!=later['lat'] or earlier['lon']!=later['lon'] or earlier['valid_through']>=later['valid_through']:raise ValueError('Mismatch in SWE dates or grids')
    a=np.asarray(earlier['fields']['swe'],float);b=np.asarray(later['fields']['swe'],float)
    return dict(lat=later['lat'],lon=later['lon'],fields={'decline':np.maximum(a-b,0)})
def runoff_scenario(decline_mm,area_km2,conversion,days):
    if not np.isfinite([decline_mm,area_km2,conversion,days]).all() or decline_mm<0 or area_km2<=0 or not 0<=conversion<=1 or days<=0:raise ValueError('Invalid scenario inputs')
    volume=decline_mm*area_km2*1000*conversion
    return volume,volume/(days*86400)
def glacier_points(o,year,region):
    return subset(pd.DataFrame(o['rows'][str(year)],columns=o['columns']),p.MOUNTAINS[region])
def glacier_trend(o,region):
    out=[]
    for y in o['years']:
        d=glacier_points(o,y,region)
        if len(d):out.append([y,d['gt'].sum(),np.average(d.mwe,weights=d.area_km2),d.area_km2.sum(),len(d)])
    return pd.DataFrame(out,columns=['year','mass_change_gt','area_weighted_mwe','area_km2','valid_cells']).set_index('year')
def lake_frame(o):return pd.DataFrame(o['rows'],columns=o['columns'])
def lake_filter(o,region,area,elev):
    d=subset(lake_frame(o),p.MOUNTAINS[region])
    return d[(d.area_km2>=area)&(d.elevation_m>=elev)].copy()
def glo_frame(o,region):
    return subset(lake_frame(o),p.MOUNTAINS[region])
def glo_series(o,id,keep_outliers=False):
    d=pd.DataFrame(o['series'],columns=o['series_columns']);d=d[d.lake_id==id].copy()
    if not keep_outliers:d=d[~d.outlier.astype(str).str.upper().eq('TRUE')]
    return d.sort_values('year')
