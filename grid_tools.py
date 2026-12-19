"""Regular lat/lon grid contract; longitudes [-180,180), latitudes ascending."""
import json
import math
import numpy as np

def make_demo():
    lon = np.arange(-180, 180, 5.0)
    lat = np.arange(-90, 91, 5.0)
    x, y = np.meshgrid(np.radians(lon), np.radians(lat))
    u = 8*np.cos(2*y) + 2*np.sin(x)*np.cos(y)
    v = 2*np.sin(2*x)*np.cos(y)
    return {"schema": 1, "kind": "synthetic", "units": "m/s",
            "lon": lon.tolist(), "lat": lat.tolist(),
            "u": u.tolist(), "v": v.tolist(),
            "valid_time": None,
            "source": "Educational deterministic wind fixture"}

def validate(g):
    if g.get("schema") != 1 or g.get("units") != "m/s":
        raise ValueError("Unknown schema or units")
    if g.get("kind") not in ("synthetic", "model"):
        raise ValueError("Unknown grid kind")
    if g["kind"] == "model" and not g.get("valid_time"):
        raise ValueError("Model grid requires valid_time")
    if not g.get("source"):
        raise ValueError("Missing provenance")
    x, y = np.asarray(g["lon"], float), np.asarray(g["lat"], float)
    if x.ndim != 1 or y.ndim != 1 or len(x)<2 or len(y)<2:
        raise ValueError("Bad axes")
    if len(x)*len(y)>260000:
        raise ValueError("Browser demo grid too large")
    dx, dy = np.diff(x), np.diff(y)
    if not (np.all(np.isfinite(x)) and np.all(np.isfinite(y))
            and np.all(dx>0) and np.all(dy>0)
            and np.allclose(dx, dx[0]) and np.allclose(dy, dy[0])
            and x[0]>=-180 and x[-1]<180 and y[0]>=-90 and y[-1]<=90
            and np.isclose(dx[0]*len(x),360)):
        raise ValueError("Expected regular periodic longitude grid")
    for key in ("u", "v"):
        a = np.asarray(g[key], dtype=float)
        if a.shape != (len(y),len(x)) or np.isinf(a).any():
            raise ValueError("Bad field shape or infinity")
    return g

def point_samples(g, step=3):
    validate(g)
    a, b = np.asarray(g["u"], float), np.asarray(g["v"], float)
    out=[]
    for j in range(0,len(g["lat"]),step):
        for i in range(0,len(g["lon"]),step):
            u,v = a[j,i],b[j,i]
            if math.isfinite(u) and math.isfinite(v):
                out.append({"lat":g["lat"][j],"lon":g["lon"][i],
                            "u":float(u),"v":float(v),
                            "speed":math.hypot(u,v)})
    return out

def load_grid(data):
    if len(data)>20_000_000:
        raise ValueError("Grid JSON exceeds demo budget")
    def reject_constant(value):
        raise ValueError("Nonstandard JSON constant: "+value)
    return validate(json.loads(data, parse_constant=reject_constant))
