"""Strictly downhill D8 on a regular geographic grid; no depression conditioning."""
from dataclasses import dataclass
import numpy as np
import pandas as pd
import io
R=6371.0088
MAX=100_000
@dataclass
class Grid:
    lat: np.ndarray
    lon: np.ndarray
    z: np.ndarray
    area: np.ndarray
    bounds: tuple

def read_csv(raw,cols,max_rows=MAX,optional=()):
    if len(raw)>12_000_000:raise ValueError("CSV exceeds 12 MB")
    d=pd.read_csv(io.BytesIO(raw),nrows=max_rows+1,dtype={k:str for k in ('id','feature_id','granule_id')})
    if not set(cols)<=set(d.columns) or len(d)>max_rows or d.empty:
        raise ValueError("Expected nonempty CSV with columns: "+", ".join(cols)+f"; at most {max_rows} rows")
    return d[list(cols)+[k for k in optional if k in d]].copy()

def number(d,k,missing=False):
    a=pd.to_numeric(d[k],errors="raise").to_numpy(float)
    if np.isinf(a).any() or (not missing and np.isnan(a).any()):raise ValueError("Invalid "+k)
    return a

def grid(d,value,missing=True):
    y,x=number(d,"latitude"),number(d,"longitude")
    vals=number(d,value,missing)
    if np.any(abs(y)>=90) or np.any(abs(x)>180):raise ValueError("Coordinates outside supported nonpolar WGS84 region")
    lat,lon=np.unique(y),np.unique(x)
    if len(lat)<2 or len(lon)<2 or len(lat)*len(lon)>MAX:raise ValueError("Require 2x2 to 100,000 grid cells")
    dy,dx=np.diff(lat),np.diff(lon)
    if not np.allclose(dy,dy[0],rtol=1e-5,atol=1e-8) or not np.allclose(dx,dx[0],rtol=1e-5,atol=1e-8) or dx[0]>5 or dy[0]>5:
        raise ValueError("Require regular grid, spacing <=5 degrees; no dateline crossing")
    if len(d)!=len(lat)*len(lon) or d.duplicated(["latitude","longitude"]).any():raise ValueError("Supply every cell exactly once, blank value for unknown")
    yi,xi=np.searchsorted(lat,y),np.searchsorted(lon,x)
    if len(np.unique(yi*len(lon)+xi))!=len(d):raise ValueError("Duplicate coordinates")
    z=np.full((len(lat),len(lon)),np.nan);z[yi,xi]=vals
    edges=(lon[0]-dx[0]/2,lon[-1]+dx[0]/2,lat[0]-dy[0]/2,lat[-1]+dy[0]/2)
    if edges[0]<-180 or edges[1]>180 or edges[2]<-90 or edges[3]>90:raise ValueError("Grid cell edges cross dateline or pole")
    a=R**2*np.radians(dx[0])*(np.sin(np.radians(lat+dy[0]/2))-np.sin(np.radians(lat-dy[0]/2)))
    return Grid(lat,lon,z,np.repeat(a[:,None],len(lon),axis=1),edges)

def dem(raw,etopo=False):
    if etopo:
        d=pd.read_csv(io.BytesIO(raw),skiprows=[1]);d=d.rename(columns={"z":"elevation_m"})
    else:d=read_csv(raw,["latitude","longitude","elevation_m"])
    g=grid(d,"elevation_m")
    if not np.any(np.isfinite(g.z)&(g.z>0)):raise ValueError("No positive-elevation land in grid")
    return g

def drainage(g):
    """Each positive land cell flows to steepest strictly lower positive neighbor.
    Nonland/missing neighbors remain barriers. Edge and coastal exits are distinguished
    from unresolved interior depressions; not a hydrologically conditioned product."""
    z=g.z;ny,nx=z.shape;land=np.isfinite(z)&(z>0)
    to=np.full(z.shape,-2,dtype=int);slope=np.full(z.shape,np.nan)
    term=np.full(z.shape,"excluded",dtype="U16")
    dy=R*np.radians(g.lat[1]-g.lat[0])
    for i,j in zip(*np.where(land)):
        best=0.;dest=-1;coast=False
        for di,dj in ((-1,-1),(-1,0),(-1,1),(0,-1),(0,1),(1,-1),(1,0),(1,1)):
            a,b=i+di,j+dj
            if not (0<=a<ny and 0<=b<nx):continue
            if np.isfinite(z[a,b]) and z[a,b]<=0:coast=True
            if not land[a,b] or z[a,b]>=z[i,j]:continue
            dx=R*np.radians(g.lon[1]-g.lon[0])*np.cos(np.radians((g.lat[i]+g.lat[a])/2))
            s=(z[i,j]-z[a,b])/(1000*np.hypot(dy*di,dx*dj))
            if s>best:best=s;dest=a*nx+b
        to[i,j]=dest;slope[i,j]=best
        term[i,j]="drains" if dest>=0 else ("edge terminal" if i in (0,ny-1) or j in (0,nx-1) else "coastal terminal" if coast else "interior pit")
    valid=np.flatnonzero(land.ravel())
    order=valid[np.argsort(z.ravel()[valid],kind="stable")[::-1]]
    area=np.where(land,g.area,0.).ravel();count=land.astype(int).ravel()
    for q in order:
        t=to.flat[q]
        if t>=0:area[t]+=area[q];count[t]+=count[q]
    return to,area.reshape(z.shape),count.reshape(z.shape),term,slope,order

def watershed(g,result,i,j):
    to,_,_,_,_,order=result
    if not (0<=i<len(g.lat) and 0<=j<len(g.lon)) or to[i,j]==-2:raise ValueError("Select a positive land cell")
    mask=np.zeros(g.z.size,bool);mask[i*g.z.shape[1]+j]=True
    for q in order[::-1]:
        t=to.flat[q]
        if t>=0 and mask[t]:mask[q]=True
    return mask.reshape(g.z.shape)

def network(g,result,min_area):
    if not np.isfinite(min_area) or min_area<=0:raise ValueError("Positive area threshold required")
    to,area,*_=result;nx=len(g.lon)
    rows=[]
    for i,j in zip(*np.where((to>=0)&(area>=min_area))):
        a,b=divmod(to[i,j],nx)
        rows.append((g.lat[i],g.lon[j],g.lat[a],g.lon[b],area[i,j]))
    return pd.DataFrame(rows,columns=["latitude","longitude","to_latitude","to_longitude","upstream_km2"])

def cells(g,r):
    to,a,c,term,slope,_=r;y,x=np.meshgrid(g.lat,g.lon,indexing="ij")
    iy,ix=np.divmod(np.maximum(to,0),len(g.lon))
    return pd.DataFrame({"latitude":y.ravel(),"longitude":x.ravel(),"elevation_m":g.z.ravel(),"downstream_latitude":np.where(to>=0,g.lat[iy],np.nan).ravel(),"downstream_longitude":np.where(to>=0,g.lon[ix],np.nan).ravel(),"contributing_km2":np.where(to!=-2,a,np.nan).ravel(),"contributing_cells":c.ravel(),"terminal_type":term.ravel(),"downslope_m_per_m":slope.ravel()})
