"""Explicit scientific units, and separated observations, climatology and scenarios."""
import math
import numpy as np
import pandas as pd
from . import providers as p
NAMES={'ph':'Ocean pH (standardized)','alkalinity':'Total alkalinity','dic':'Dissolved inorganic carbon','nitrate':'Nitrate','phosphate':'Phosphate','silicate':'Silicate','oxygen':'Dissolved oxygen'}
SCALES={'ph':(7.6,8.4,'viridis'),'alkalinity':(1800,2600,'viridis'),'dic':(1700,2400,'plasma'),'nitrate':(0,40,'viridis'),'phosphate':(0,3,'viridis'),'silicate':(0,150,'viridis'),'oxygen':(0,350,'cividis')}
def matrix(o,depth=0,region='Global'):
    g=o['global_grid'] if region=='Global' else o['arabian_grid']
    if depth not in g['depths']:raise ValueError('Unsupported depth')
    a=np.asarray(g['values'][str(depth)],dtype=float)
    return np.asarray(g['lat']),np.asarray(g['lon']),a
def points(o,depth=0,region='Global'):
    y,x,a=matrix(o,depth,region);xx,yy=np.meshgrid(x,y);valid=np.isfinite(a)
    return pd.DataFrame({'lat':yy[valid],'lon':xx[valid],'value':a[valid]})
def stats(o,depth=0,region='Global'):
    a=points(o,depth,region)
    if a.empty:return {'cells':0,'min':None,'max':None,'median':None}
    return dict(cells=len(a),min=float(a.value.min()),max=float(a.value.max()),median=float(a.value.median()))
def nearest_profile(o,lat,lon):
    g=o['arabian_grid'];p.xy(lat,lon)
    if not min(g['lat'])<=lat<=max(g['lat']) or not min(g['lon'])<=lon<=max(g['lon']):raise ValueError('Outside native Arabian Sea window')
    i=int(np.argmin(np.abs(np.asarray(g['lat'])-lat)));j=int(np.argmin(np.abs(np.asarray(g['lon'])-lon)))
    return g['lat'][i],g['lon'][j],pd.DataFrame({'depth_m':g['depths'],'value':[g['values'][str(z)][i][j] for z in g['depths']]})
def transect(o,lon):
    g=o['arabian_grid'];x=np.asarray(g['lon'])
    if not x.min()<=lon<=x.max():raise ValueError('Outside longitude')
    j=np.argmin(np.abs(x-lon))
    z=np.asarray(g['depths']);y=np.asarray(g['lat'])
    a=np.asarray([np.asarray(g['values'][str(d)],dtype=float)[:,j] for d in z])
    return float(x[j]),z,y,a
def hydrogen_ratio(start,end):
    if not all(math.isfinite(x) and 0<=x<=14 for x in (start,end)):raise ValueError('pH outside [0,14]')
    return 10**(start-end)
def moor_df(o):
    d=pd.DataFrame(o['rows'],columns=o['columns']);d['time']=pd.to_datetime(d['time'],utc=True)
    for k in ['SST','SSS','pCO2_sw','pCO2_air','pH_sw']:d[k]=pd.to_numeric(d[k],errors='coerce')
    return d.sort_values('time')
def daily_series(d,field):
    if field not in ('pH_sw','pCO2_sw','pCO2_air','delta_uatm','flux'):raise ValueError('Unsupported daily series')
    s=d.dropna(subset=[field])
    daily=s.groupby(s.time.dt.floor('D'))[field].agg(['mean','count'])
    if daily.empty:return daily.reset_index()
    daily=daily.reindex(pd.date_range(daily.index.min(),daily.index.max(),freq='D',name='time'))
    daily['count']=daily['count'].fillna(0).astype(int)
    return daily.reset_index()
def last_stations(d,field):
    return d.dropna(subset=[field]).sort_values('time').groupby('station_id',as_index=False).tail(1).sort_values('station_id')
def exchange(d,k,k0):
    """Upward positive. k m/day, K0 mol/(m³ atm), delta µatm, output mmol/(m² day)."""
    if not math.isfinite(k) or not 0<=k<=100 or not math.isfinite(k0) or not 0<k0<=100:raise ValueError('Invalid transfer parameters')
    d=d.dropna(subset=['pCO2_sw','pCO2_air']).copy()
    d['delta_uatm']=d.pCO2_sw-d.pCO2_air
    d['flux']=k*k0*d.delta_uatm*1e-3
    return d
def carbon_cycle(initial,days,air_to_surface,surface_to_air,export,return_rate,burial):
    """Four boxes with transfers of arbitrary carbon units per time step; conservative."""
    init=np.asarray(initial,dtype=float)
    rates=np.asarray([air_to_surface,surface_to_air,export,return_rate,burial],dtype=float)
    if init.shape!=(4,) or not np.all(np.isfinite(init)) or np.any(init<0):raise ValueError('Initial stocks')
    if not isinstance(days,int) or not 1<=days<=10000:raise ValueError('Time steps')
    if not np.all(np.isfinite(rates)) or np.any(rates<0) or np.any(rates>1) or surface_to_air+export>1 or return_rate+burial>1:raise ValueError('Outgoing fractions exceed stock')
    s=init.copy();rows=[s.copy()]
    for _ in range(days):
        a,b,c,d=s
        ab=a*air_to_surface;ba=b*surface_to_air;bc=b*export;cb=c*return_rate;cd=c*burial
        s=np.array([a-ab+ba,b-ba-bc+ab+cb,c-cb-cd+bc,d+cd])
        rows.append(s.copy())
    return pd.DataFrame(rows,columns=['Atmosphere','Surface ocean','Deep ocean','Sediment']).rename_axis('Step')
