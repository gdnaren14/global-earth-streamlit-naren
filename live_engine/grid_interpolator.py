"""Periodic bilinear point sampling; no interpolation across masked cells."""
import numpy as np
from ._core.grid import resample,target_axes
def sample(s,lon,lat,method="bilinear"):
    x,y=np.broadcast_arrays(np.asarray(lon,float),np.asarray(lat,float))
    if not np.isfinite(x).all() or not np.isfinite(y).all():raise ValueError("Nonfinite coordinate")
    d=float(s.meta["grid_resolution_deg"])
    a=((x-s.lon[0])%360)/d;b=np.clip((y-s.lat[0])/d,0,len(s.lat)-1)
    if method=="nearest":
        z=s.values[np.rint(b).astype(int),np.floor(a+.5).astype(int)%len(s.lon)]
    elif method=="bilinear":
        i=np.floor(a).astype(int);j=np.floor(b).astype(int);t=a-i;q=b-j
        i%=len(s.lon);i2=(i+1)%len(s.lon);j2=np.minimum(j+1,len(s.lat)-1)
        vals=np.stack([s.values[j,i],s.values[j,i2],s.values[j2,i],s.values[j2,i2]])
        w=np.stack([(1-t)*(1-q),t*(1-q),(1-t)*q,t*q])
        z=np.sum(np.where(w==0,0,vals*w),axis=0)
    else:raise ValueError("Unknown interpolation method")
    return np.where(np.abs(y)<=90,z,np.nan)
