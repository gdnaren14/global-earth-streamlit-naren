"""Deterministic synthetic fixtures, never presented as provider outputs."""
import numpy as np
from .grid import target_axes,Snapshot,FIELDS,utc_now,aligned_wind
def demo(resolution=2.0):
    x,y=target_axes(resolution);X,Y=np.meshgrid(np.radians(x),np.radians(y))
    vals={"u10":8*np.cos(2*Y)+3*np.sin(X),"v10":3*np.sin(2*X)*np.cos(Y),
          "temperature":30*np.cos(Y)-27*np.sin(Y)**2+4*np.sin(X),
          "wave":np.where((np.sin(X*2)+np.cos(Y*3))>0,1+5*np.cos(Y)**2,np.nan),
          "pm25":8+65*(np.sin(X*3)**2)*np.cos(Y)**4,
          "pm10":15+110*(np.sin(X*3)**2)*np.cos(Y)**4}
    out={}
    for k,a in vals.items():
        meta={"kind":"synthetic","source":"Deterministic mathematical fixture; no observations",
              "product":"LIVE-V1.0B demo","units":FIELDS[k][0],"native_units":FIELDS[k][0],"raw_sha256":"synthetic",
              "retrieved_at":utc_now(),"run_time":None,"valid_time":None,"grid_resolution_deg":resolution,
              "resampling":"none; analytic fixture"}
        out[k]=Snapshot(k,x,y,a.astype(np.float32),meta).validate()
    out["wind"]=aligned_wind(out["u10"],out["v10"])
    return out
