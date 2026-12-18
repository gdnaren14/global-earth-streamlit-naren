import numpy as np
from ._core.grid import Snapshot,aligned_wind,direction_from
def merge_components(u,v,field):
    if field=="wind":return aligned_wind(u,v)
    if field!="ocean_speed" or (u.field,v.field)!=("ocean_u","ocean_v"):raise ValueError("Unknown vector pair")
    u.validate();v.validate()
    if not np.array_equal(u.lon,v.lon) or not np.array_equal(u.lat,v.lat):raise ValueError("Grid mismatch")
    for k in ("kind","source","product","run_time","valid_time","actual_depth_m","marine_batch_id"):
        if u.meta.get(k)!=v.meta.get(k):raise ValueError("Mixed vector provenance")
    return Snapshot(field,u.lon,u.lat,np.hypot(u.values,v.values),{**u.meta,"derived":"hypot(ocean_u,ocean_v)","component_sha256":[u.meta["raw_sha256"],v.meta["raw_sha256"]]}).validate()
def direction_toward(u,v):
    return np.where(np.hypot(u,v)>0,np.degrees(np.arctan2(u,v))%360,np.nan)
