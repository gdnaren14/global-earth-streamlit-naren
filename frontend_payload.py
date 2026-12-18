"""Browser-safe gridded payload from validated snapshots."""
import json
import numpy as np
from ._core.render import SCALES,coastline
from ._core.grid import FIELDS
from ._core.store import atomic_bytes
from .cams_catalog import COMPOSITION_FIELDS,description
from .marine_catalog import OCEAN_FIELDS,interpretation as ocean_interpretation
from .hydro_catalog import FIELDS as HYDRO_FIELDS
def build(fields):
    out={}
    for k,s in fields.items():
        step=max(1,round(2/s.meta["grid_resolution_deg"]))
        while len(s.lon)%step:step-=1
        a=s.values[::step,::step]
        out[k]={"lon":s.lon[::step].tolist(),"lat":s.lat[::step].tolist(),
                "values":[[round(float(v),6 if k in COMPOSITION_FIELDS else 3) if np.isfinite(v) else None for v in row] for row in a],
                "label":FIELDS[k][1],"units":FIELDS[k][0],"scale":SCALES.get(k),
                "valid":s.meta.get("valid_time"),"source":s.meta["source"],"kind":s.meta["kind"],
                "run":s.meta.get("run_time"),"retrieved":s.meta["retrieved_at"],
                "interpretation":description(k) if k in COMPOSITION_FIELDS else ocean_interpretation(k) if k in OCEAN_FIELDS else HYDRO_FIELDS[k].note if k in HYDRO_FIELDS else "",
                "actual_depth_m":s.meta.get("actual_depth_m"),"time_semantics":s.meta.get("time_semantics"),
                "period_start":s.meta.get("period_start"),"period_end":s.meta.get("period_end"),"provenance_note":s.meta.get("provenance_note"),
                "attribution":s.meta.get("attribution","")}
    return {"schema":1,"fields":out,"coastlines":coastline(),"note":"Frozen model fields; particles illustrate direction, not forecast trajectories."}
def write(fields,path):
    return atomic_bytes(path,json.dumps(build(fields),allow_nan=False,separators=(",",":")).encode())
