"""Bounded data acquisition, validation, and scientific summaries."""
from pathlib import Path
from datetime import date, datetime, timezone, timedelta
from urllib.parse import urlencode, quote
from urllib.request import Request, urlopen
import io, json, math
import numpy as np
import pandas as pd
from PIL import Image
from shapely.geometry import shape, Point
from shapely import make_valid
from shapely.ops import unary_union
from live_engine.coastal_v10a import providers, coastline

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data/coastal_v10b"
WMS = "https://gibs.earthdata.nasa.gov/wms/epsg4326/best/wms.cgi"
SST = "https://upwell.pfeg.noaa.gov/erddap/griddap/ncdcOisst21Agg_LonPM180.csv?"
LAYERS = {"rain": "IMERG_Precipitation_Rate", "flood": "VIIRS_Combined_Flood_3-Day", "sst": "GHRSST_L4_MUR25_Sea_Surface_Temperature"}
REGIONS = {"India & northern Indian Ocean": (65, 5, 100, 30), "Karnataka coast": (73, 11, 79, 16),
           "Global": (-180, -80, 180, 80), "Bay of Bengal": (78, 5, 100, 26),
           "Arabian Sea": (48, 5, 78, 26), "Atlantic": (-100, 0, 5, 50),
           "Western Pacific": (110, -10, 170, 45)}
def download(url, limit=16_000_000):
    with urlopen(Request(url, headers={"User-Agent":"GlobalEarthDigitalTwin COASTAL-V1.0B research"}), timeout=35) as r:
        b = r.read(limit+1)
    if len(b)>limit: raise ValueError("Response exceeds configured size")
    return b
def bbox(v):
    a,b,c,d=map(float,v)
    if not (-180<=a<c<=180 and -90<=b<d<=90): raise ValueError("Invalid non-wrapping WGS84 bounds")
    return a,b,c,d
def wms(kind,day,extent):
    if kind not in LAYERS: raise ValueError("Unknown NASA layer")
    day=date.fromisoformat(str(day))
    if day>datetime.now(timezone.utc).date(): raise ValueError("Future imagery date")
    e=bbox(extent)
    url=WMS+"?"+urlencode(dict(SERVICE="WMS",VERSION="1.1.1",REQUEST="GetMap",
      LAYERS=LAYERS[kind],STYLES="",SRS="EPSG:4326",BBOX=",".join(map(str,e)),
      WIDTH=700,HEIGHT=500,FORMAT="image/png",TIME=str(day),TRANSPARENT="TRUE"))
    b=download(url,5_000_000)
    with Image.open(io.BytesIO(b)) as im:
        if im.format!="PNG" or im.size!=(700,500): raise ValueError("Unexpected WMS image")
        im.verify()
    return b,url
def numeric_csv(raw, value, units_row=False):
    if len(raw)>20_000_000: raise ValueError("File too large")
    df=pd.read_csv(io.BytesIO(raw),skiprows=[1] if units_row else None)
    return validate_grid(df, value)
def validate_grid(df,value):
    df=df.rename(columns={"latitude":"lat","longitude":"lon","z":"elevation_m"})
    if not {"lat","lon",value}<=set(df): raise ValueError(f"Required columns: lat, lon, {value}")
    if len(df)>100_000: raise ValueError("Limit: 100,000 cells")
    df=df[["lat","lon",value]].apply(pd.to_numeric,errors="raise").copy()
    if len(df)==0 or not np.isfinite(df[["lat","lon"]]).all().all(): raise ValueError("No valid locations")
    if not df.lat.between(-90,90).all() or not df.lon.between(-180,180).all(): raise ValueError("Coordinates outside WGS84")
    if df.duplicated(["lat","lon"]).any(): raise ValueError("Duplicate cells")
    if np.isinf(df[value]).any(): raise ValueError("Infinite values")
    if not df[value].notna().any(): raise ValueError("No available numerical values")
    return df
def get_sst(day):
    day=date.fromisoformat(str(day))
    if day>datetime.now(timezone.utc).date()-timedelta(days=30): raise ValueError("Choose an archive date at least 30 days old")
    expr=f"sst[({day}T12:00:00Z)][(0.0)][(-89.875):8:(89.875)][(-179.875):8:(179.875)]"
    url=SST+quote(expr,safe="")
    return numeric_csv(download(url), "sst", True),url
def geometries(raw):
    if len(raw)>30_000_000: raise ValueError("GeoJSON too large")
    o=json.loads(raw)
    if o.get("type")!="FeatureCollection" or not 1<=len(o.get("features",[]))<=10000: raise ValueError("Expected 1–10,000 GeoJSON polygon features")
    out=[]
    for f in o["features"]:
        if not f.get("geometry") or f["geometry"].get("type") not in ("Polygon","MultiPolygon"): raise ValueError("Only Polygon/MultiPolygon supported")
        g=make_valid(shape(f["geometry"]))
        if g.is_empty or g.geom_type not in ("Polygon","MultiPolygon"): raise ValueError("Invalid polygon")
        bbox(g.bounds)
        out.append((f.get("properties") or {},g))
    return out
def basin_mean(df,value,geom):
    """Cos(latitude) weighting on regular lon/lat equal-angle cell samples.
    Uses cell centers, not fractional intersections. Denominator is supplied centers."""
    df=validate_grid(df,value)
    for col in ("lat","lon"):
        axis=np.sort(df[col].unique())
        if len(axis)<2 or not np.allclose(np.diff(axis),np.diff(axis)[0],rtol=1e-5,atol=1e-7):
            raise ValueError("Requires regular equal-angle cell centers on both axes")
    if len(df)!=df.lat.nunique()*df.lon.nunique(): raise ValueError("Incomplete grid; explicit NaNs required for unavailable cells")
    mask=np.array([geom.covers(Point(x,y)) for y,x in zip(df.lat,df.lon)])
    d=df.loc[mask]
    if d.empty: raise ValueError("No supplied cell centers within polygon")
    w=np.cos(np.radians(d.lat)); good=d[value].notna(); total=float(w.sum())
    coverage=float(w[good].sum()/total) if total else 0.
    return {"center_count":len(d),"valid_count":int(good.sum()),"weighted_availability":coverage,
            "mean":float(np.average(d.loc[good,value],weights=w[good])) if coverage>0 else None}
def weather_grid(extent, variable, historical=None):
    e=bbox(extent); x=np.linspace(e[0]+(e[2]-e[0])/10,e[2]-(e[2]-e[0])/10,5)
    y=np.linspace(e[1]+(e[3]-e[1])/8,e[3]-(e[3]-e[1])/8,4)
    points=[(round(float(a),4),round(float(b),4)) for a in y for b in x]
    if historical:
        start,end=historical
        if (date.fromisoformat(str(end))-date.fromisoformat(str(start))).days>30: raise ValueError("Max 31 days")
        series=providers.get_series("archive",points,["precipitation_sum"],start=start,end=end)
        variable="precipitation_sum"
    else: series=providers.get_series("weather",points,[variable],days=2)
    rows=[]
    for s in series:
        for t,v in zip(s["times"],s["series"][variable]):
            rows.append((t,*s["requested"],*s["grid"],v))
    return pd.DataFrame(rows,columns=["time","requested_lat","requested_lon","lat","lon","value"]),series[0]["units"][variable],series[0]["source"],series[0]["retrieved"]
def water_level(lat,lon):
    lat,lon=coastline.coords(lat,lon)
    p=dict(latitude=lat,longitude=lon,hourly="sea_level_height_msl",forecast_days=3,timezone="GMT",cell_selection="sea")
    url=providers.ENDPOINT["marine"]+"?"+urlencode(p)
    raw=json.loads(download(url,2_000_000))
    return providers.parse_series(raw,"marine","hourly",["sea_level_height_msl"],(lat,lon))
def surge_import(raw):
    if len(raw)>5_000_000: raise ValueError("File too large")
    d=pd.read_csv(io.BytesIO(raw))
    req={"time_utc","lat","lon","surge_m","source","vertical_reference"}
    if not req<=set(d) or d.empty or len(d)>30000: raise ValueError("Required columns: "+", ".join(sorted(req)))
    for col in ("source","vertical_reference"):
        if d[col].isna().any() or d[col].astype(str).str.strip().eq("").any(): raise ValueError("Source and reference required")
    if not d.time_utc.astype(str).str.contains(r"(?:Z|[+]00:00)$",regex=True).all(): raise ValueError("UTC timestamps must end in Z or +00:00")
    d["time_utc"]=pd.to_datetime(d.time_utc,utc=True,errors="raise")
    for col in ("lat","lon","surge_m"):d[col]=pd.to_numeric(d[col],errors="raise")
    if not np.isfinite(d[["lat","lon","surge_m"]]).all().all() or not d.lat.between(-90,90).all() or not d.lon.between(-180,180).all(): raise ValueError("Invalid locations or surge")
    if d.duplicated(["time_utc","lat","lon","source"]).any(): raise ValueError("Duplicate model record")
    return d

BASIN_REGIONS = {"Africa":"af","Arctic":"ar","Asia":"as","Australasia":"au","Europe":"eu","Greenland":"gr","North America":"na","South America":"sa","Siberia":"si"}
def basin_zip(raw):
    """Parse provider ZIP in memory; no extraction paths accepted."""
    import zipfile, shapefile
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        pick=lambda ext: next(i for i in z.infolist() if i.filename.endswith(ext))
        parts={}
        for ext in (".shp",".shx",".dbf"):
            info=pick(ext)
            if info.file_size>60_000_000: raise ValueError("Oversized shapefile component")
            parts[ext[1:]]=io.BytesIO(z.read(info))
        r=shapefile.Reader(**parts)
        if len(r)>10000: raise ValueError("Too many basins")
        out=[]
        for sr in r.iterShapeRecords():
            g=make_valid(shape(sr.shape.__geo_interface__))
            if g.geom_type not in ("Polygon","MultiPolygon") or g.is_empty: continue
            out.append((sr.record.as_dict(),g))
    if not out: raise ValueError("No valid basins")
    return out
def fetch_basins(region):
    code=BASIN_REGIONS[region]
    url=f"https://data.hydrosheds.org/file/hydrobasins/standard/hybas_{code}_lev03_v1c.zip"
    return basin_zip(download(url,12_000_000)),url
def near_coast_districts(features,tolerance=.10):
    """Screen geometry within angular tolerance of generalized coast; not official classification."""
    from shapely.geometry import LineString
    from shapely.strtree import STRtree
    from live_engine.coastal_v10a.kml import split
    # Spatial index avoids buffering the entire world shoreline.
    tree=STRtree([LineString(part) for line in coastline.lines(50) for part in split(line)])
    return [(p,g) for p,g in features if len(tree.query(g,predicate="dwithin",distance=tolerance))]
def track_data(raw):
    import csv
    from live_engine.landfall_v19a.engine import parse_tracks
    if len(raw)>30_000_000: raise ValueError("Archive too large")
    return parse_tracks(raw.decode("utf-8-sig"),"ibtracs")
def crossing_history(tracks,years,extent,land_path=None):
    """Extract sampled sea→land transitions; not official landfall records."""
    from live_engine.landfall_v19a.engine import crossings
    from shapely.prepared import prep
    if land_path is None: land_path=coastline.LAND_DATA
    geometry=unary_union([make_valid(shape(f["geometry"])) for f in json.loads(land_path.read_text())["features"]])
    l=prep(geometry)
    class Mask:
        def contains(self,lat,lon):return l.contains(Point(lon,lat))
    result=[]; skipped=0; selected=0
    west,south,east,north=bbox(extent)
    for fixes in tracks.values():
        if not fixes or not years[0]<=fixes[0].time.year<=years[1]:continue
        if not any(west<=f.lon<=east and south<=f.lat<=north for f in fixes):continue
        selected+=1
        rows,n=crossings(fixes,Mask(),step_km=10,max_gap_hours=12);skipped+=n
        for c in rows:
            if west<=c.lon<=east and south<=c.lat<=north:
                result.append(dict(sid=fixes[0].sid,name=fixes[0].name,year=c.time.year,**c.record()))
    return result,selected,skipped
