"""Illustrative frozen-field Euler step, not trajectory forecasting."""
import numpy as np
from .grid_interpolator import sample
from .vector_field import merge_components
R=6371000
def advance(u,v,lon,lat,dt_seconds):
    if not np.isfinite(dt_seconds) or not 0<=dt_seconds<=3600:raise ValueError("Step must be 0–3600 seconds")
    merge_components(u,v,"wind" if u.field=="u10" else "ocean_speed")
    lon,lat=np.broadcast_arrays(np.asarray(lon,float),np.asarray(lat,float))
    a=sample(u,lon,lat);b=sample(v,lon,lat)
    c=np.cos(np.deg2rad(lat));valid=(np.abs(lat)<85)&np.isfinite(a)&np.isfinite(b)
    x=(lon+np.rad2deg(a*dt_seconds/(R*np.maximum(c,.087)))+180)%360-180
    y=lat+np.rad2deg(b*dt_seconds/R)
    valid&=np.abs(y)<85
    return np.where(valid,x,np.nan),np.where(valid,y,np.nan)
