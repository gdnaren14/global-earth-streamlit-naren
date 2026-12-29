"""Regional slicing, spatial summaries, masked advection and track extraction."""
import numpy as np,pandas as pd, math
from . import providers as p
def slice_grid(o,fields,region):
    w,e,s,n=p.REGIONS[region];y=np.asarray(o['lat'],float);x=np.asarray(o['lon'],float)
    iy=np.flatnonzero((y>=s)&(y<=n));ix=np.flatnonzero((x>=w)&(x<=e))
    if len(iy)<2 or len(ix)<2:raise ValueError('Insufficient regional grid')
    vals={k:np.asarray(v,float)[np.ix_(iy,ix)] for k,v in fields.items()}
    return y[iy],x[ix],vals
def field(o,lead,region,key):
    return slice_grid(o,{key:o['frames'][str(lead)]['fields'][key]},region)
def vector(o,frame,region,level='10'):
    if o['dataset']=='atmos':
        f=o['frames'][str(frame)]['fields'];u,v=f['u'+level],f['v'+level]
    else:
        f=o['frames'][str(frame)];u,v=f['u'],f['v']
    return slice_grid(o,{'u':u,'v':v},region)
def magnitude(u,v):return np.hypot(u,v)
def weighted(y,v):
    w=np.broadcast_to(np.cos(np.deg2rad(y))[:,None],v.shape);mask=np.isfinite(v)
    return float(np.average(v[mask],weights=w[mask])) if mask.any() else math.nan
def stats(y,v):
    valid=v[np.isfinite(v)]
    return dict(n=len(valid),mean=weighted(y,v),max=float(valid.max()) if len(valid) else math.nan)
def frame_csv(y,x,fields):
    xx,yy=np.meshgrid(x,y);d=pd.DataFrame({'latitude':yy.ravel(),'longitude':xx.ravel(),**{k:np.asarray(v).ravel() for k,v in fields.items()}})
    return d.dropna(subset=list(fields),how='all')
def rain(o,interval,region):
    f24=np.asarray(o['frames']['24']['fields']['rain'],float);f48=np.asarray(o['frames']['48']['fields']['rain'],float)
    if interval=='0–24h':v=f24
    elif interval=='0–48h':v=f48
    elif interval=='24–48h':
        v=f48-f24
        # Inconsistent accumulations not silently converted to rainfall.
        v=np.where(v<-.12,np.nan,np.maximum(v,0))
    else:raise ValueError('Unknown interval')
    return slice_grid(o,{'rain':v},region)
def bilinear(y,x,u,v,lat,lon):
    """Four finite surrounding neighbors required; no extrapolation."""
    if not (y[0]<=lat<y[-1] and x[0]<=lon<x[-1]):return None
    i=int(np.searchsorted(y,lat,side='right')-1);j=int(np.searchsorted(x,lon,side='right')-1)
    ty=(lat-y[i])/(y[i+1]-y[i]);tx=(lon-x[j])/(x[j+1]-x[j]);w=np.array([(1-ty)*(1-tx),(1-ty)*tx,ty*(1-tx),ty*tx])
    a=u[i:i+2,j:j+2].ravel();b=v[i:i+2,j:j+2].ravel()
    if not np.isfinite(a).all() or not np.isfinite(b).all():return None
    return float(a@w),float(b@w)
def advect(y,x,u,v,lat,lon,dt):
    uv=bilinear(y,x,u,v,lat,lon)
    if uv is None:return None
    uu,vv=uv;new=(lat+vv*dt/111195.,lon+uu*dt/(111195.*max(.25,math.cos(math.radians(lat)))))
    return new if bilinear(y,x,u,v,*new) is not None else None
def tracks(o,region,first=1980,last=2100):
    w,e,s,n=p.REGIONS[region];d=pd.DataFrame(o['rows'],columns=o['columns']);d=d[d.season.between(first,last)&d.longitude.between(w,e)&d.latitude.between(s,n)]
    return d.sort_values(['sid','utc']).reset_index(drop=True)
def seasonal(o,season):
    months={'Southwest (JJAS)':[5,6,7,8],'Northeast (OND)':[9,10,11]}
    if season not in months:raise ValueError('Unknown season')
    take=months[season];u=np.asarray(o['fields']['uwnd'],float)[take];v=np.asarray(o['fields']['vwnd'],float)[take]
    return np.asarray(o['lat']),np.asarray(o['lon']),{'u':np.mean(u,axis=0),'v':np.mean(v,axis=0)}
def toward_to_uv(speed,deg):
    if not (math.isfinite(speed) and 0<=speed and 0<=deg<=360):raise ValueError('Invalid current direction')
    return speed*math.sin(math.radians(deg)),speed*math.cos(math.radians(deg))
