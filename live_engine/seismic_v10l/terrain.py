"""NOAA ETOPO subset parsing and visualization (not a fault or hazard map)."""
import csv,io,json,hashlib,math
from pathlib import Path
import numpy as np

ROOT=Path(__file__).resolve().parents[2]
FIXTURES=ROOT/"data/seismic_v10l/fixtures"
TERRAIN=FIXTURES/"etopo_2022_region.csv"
MANIFEST=FIXTURES/"terrain_provenance.json"
URL="https://oceanwatch.pifsc.noaa.gov/erddap/griddap/ETOPO_2022_v1_60s.csv?z[(11.5):3:(15.5)][(73.5):3:(78.5)]"
MAX_BYTES=2_000_000
STEP=.05
def sha(raw):return hashlib.sha256(raw).hexdigest()

def parse_terrain(raw):
    if not isinstance(raw,bytes) or not 1<=len(raw)<=MAX_BYTES:raise ValueError("Terrain file size invalid")
    try:
        r=csv.reader(io.StringIO(raw.decode("utf-8-sig")),strict=True)
        if next(r)!=["latitude","longitude","z"] or next(r)!=["degrees_north","degrees_east","meters"]:
            raise ValueError("Invalid ERDDAP header or coordinate units")
        coords={}
        for i,row in enumerate(r):
            if i>=9000 or len(row)!=3:raise ValueError("Terrain shape or row cap exceeded")
            lat,lon,z=map(float,row)
            if not all(map(math.isfinite,(lat,lon,z))) or not 11.4<=lat<=15.6 or not 73.4<=lon<=78.6 or not -11000<=z<=9000:
                raise ValueError("Invalid elevation or coordinates")
            key=(round(lat,8),round(lon,8))
            if key in coords:raise ValueError("Duplicate grid cell")
            coords[key]=z
        lat=np.array(sorted({p[0] for p in coords}));lon=np.array(sorted({p[1] for p in coords}))
        if len(lat)!=81 or len(lon)!=101 or len(coords)!=len(lat)*len(lon):
            raise ValueError("Expected complete 81 x 101 grid")
        if not np.allclose(np.diff(lat),STEP,atol=1e-7) or not np.allclose(np.diff(lon),STEP,atol=1e-7):
            raise ValueError("Invalid grid spacing")
        if not np.isclose(lat[0],11.50833333,atol=1e-7,rtol=0) or not np.isclose(lon[0],73.50833333,atol=1e-7,rtol=0):
            raise ValueError("Unexpected grid alignment")
        z=np.array([[coords[(y,x)] for x in lon] for y in lat])
        return lat,lon,z
    except (csv.Error,UnicodeError,StopIteration,KeyError,TypeError,OverflowError) as e:raise ValueError("Invalid terrain CSV") from e

def load_terrain():
    raw=TERRAIN.read_bytes();meta=json.loads(MANIFEST.read_text())
    if meta["sha256"]!=sha(raw) or meta["source_url"]!=URL:raise ValueError("Terrain provenance mismatch")
    return (*parse_terrain(raw),meta)

def edges(lat,lon):
    # coordinates are cell centres; extend by half sampled grid spacing
    return float(lon[0]-STEP/2),float(lon[-1]+STEP/2),float(lat[0]-STEP/2),float(lat[-1]+STEP/2)
def transect(lat,lon,z,requested):
    if not math.isfinite(requested) or not lat[0]<=requested<=lat[-1]:raise ValueError("Latitude outside sampled grid")
    i=int(np.argmin(abs(lat-requested)))
    x=(lon-lon[0])*111.195*math.cos(math.radians(lat[i]))
    return float(lat[i]),x,z[i].copy()

def norm_for(z):
    from matplotlib.colors import TwoSlopeNorm
    return TwoSlopeNorm(vmin=min(-1.,float(z.min())),vcenter=0.,vmax=max(1.,float(z.max())))
