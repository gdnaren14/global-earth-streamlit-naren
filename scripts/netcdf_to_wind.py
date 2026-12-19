"""Convert an already acquired, regular global east/north wind NetCDF slice.
Optional dependency: xarray + suitable NetCDF engine.
Select one time and level BEFORE use; validate original metadata.
"""
import argparse,json
from pathlib import Path
import numpy as np
import xarray as xr
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from grid_tools import validate
p=argparse.ArgumentParser()
p.add_argument("input",type=Path)
p.add_argument("output",type=Path)
p.add_argument("--u",default="u")
p.add_argument("--v",default="v")
p.add_argument("--source",required=True)
p.add_argument("--valid-time",required=True)
a=p.parse_args()
with xr.open_dataset(a.input) as ds:
    u,v=xr.align(ds[a.u],ds[a.v],join="exact")
    if set(u.dims)!={"latitude","longitude"} or set(v.dims)!=set(u.dims):
        raise ValueError("Expected preselected 2D latitude/longitude slice")
    for arr in (u,v):
        if arr.attrs.get("units") not in ("m/s","m s-1","m s**-1"):
            raise ValueError("Verify wind units before conversion")
    def norm(arr):
        arr=arr.assign_coords(longitude=(arr.longitude+180)%360-180)
        return arr.sortby("longitude").sortby("latitude").transpose(
            "latitude","longitude")
    u,v=norm(u),norm(v)
    def nullable(arr):
        return [[float(x) if np.isfinite(x) else None for x in row]
                for row in arr.values]
    g={"schema":1,"kind":"model","source":a.source,"units":"m/s",
       "valid_time":a.valid_time,"lat":u.latitude.values.tolist(),
       "lon":u.longitude.values.tolist(),"u":nullable(u),"v":nullable(v)}
    validate(g)
    tmp=a.output.with_suffix(".tmp")
    tmp.write_text(json.dumps(g,allow_nan=False),encoding="utf-8")
    tmp.replace(a.output)
