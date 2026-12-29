"""Polar monitoring analysis. Preserve masks, separate spatial and time-series measures."""
import calendar,math
import numpy as np
import pandas as pd
from . import providers as p
def extent_frame(o,hemisphere):
    d=pd.DataFrame(o['rows'][hemisphere],columns=['date','extent_million_km2','missing_million_km2'])
    d['date']=pd.to_datetime(d.date);return d.set_index('date')
def recent_compare(o,hemisphere,days=365,year=None):
    d=extent_frame(o,hemisphere)
    if year is not None:return d[d.index.year==int(year)]
    return d.loc[d.index.max()-pd.Timedelta(days=int(days)-1):]
def monthly_means(o,hemisphere,month):
    d=extent_frame(o,hemisphere);d=d[d.index.month==int(month)]
    out=[]
    for y,t in d.groupby(d.index.year):
        count=len(t);days=calendar.monthrange(int(y),month)[1]
        # Historical alternate-day sensor sampling until July 1987.
        threshold=.45 if (y<1987 or (y==1987 and month<=7)) else .8
        if count/days>=threshold and (t.index.max().day>=days-2):
            out.append({'year':int(y),'mean_extent_million_km2':t.extent_million_km2.mean(),'observations':count,'coverage':count/days})
    return pd.DataFrame(out,columns=['year','mean_extent_million_km2','observations','coverage'])
def fit_trend(d):
    if len(d)<3:raise ValueError('At least three valid years required')
    x=np.array(d.year,float);y=np.array(d.mean_extent_million_km2,float)
    if not np.isfinite(x+y).all() or np.unique(x).size<3:raise ValueError('Invalid trend series')
    slope,intercept=np.polyfit(x,y,1);return dict(slope_per_decade=float(slope*10),fitted=slope*x+intercept,years=x.astype(int))
def grid(o,hemisphere,key):
    y=np.array(o['lat'],float);x=np.array(o['lon'],float);v=np.array(o['fields'][key],float)
    if v.shape!=(len(y),len(x)):raise ValueError('Invalid grid shape')
    take=y>=50 if hemisphere=='Arctic' else y<=-50
    return y[take],x,v[take]
def points(o,hemisphere,key):
    y,x,v=grid(o,hemisphere,key);xx,yy=np.meshgrid(x,y);mask=np.isfinite(v)
    values=v[mask]*(100 if key=='ice_fraction' else 1)
    return pd.DataFrame({'latitude':yy[mask],'longitude':xx[mask],key:values})
def sampled_mean(o,hemisphere,key):
    y,x,v=grid(o,hemisphere,key);w=np.broadcast_to(np.cos(np.deg2rad(y))[:,None],v.shape);m=np.isfinite(v)
    return float(np.average(v[m],weights=w[m]))*(100 if key=='ice_fraction' else 1) if m.any() else math.nan
def piomas_frame(o,key):
    d=pd.DataFrame(o['series'][key],columns=['date',key]);d.date=pd.to_datetime(d.date);return d.set_index('date')
def age_frame(o,percentage=False):
    d=pd.DataFrame(o['rows'],columns=['year',*o['classes']]).set_index('year')
    if percentage:return d.div(d.sum(axis=1),axis=0)*100
    return d*2.589988110336/1e6 # mi² -> million km²
def glacier_frame(o,region='World'):
    return pd.DataFrame(o['global_series'] if region=='World' else o['regions'][region]).set_index('year')
def glacier_points(o):return pd.DataFrame(o['grid'],columns=o['grid_columns'])
def sheet_frame(o,region):
    d=pd.DataFrame(o['rows'],columns=['decimal_year','Greenland','Greenland_uncertainty','Antarctica','Antarctica_uncertainty']).set_index('decimal_year')
    return d[[region,region+'_uncertainty']].rename(columns={region:'mass_change_gt',region+'_uncertainty':'uncertainty_gt'})
