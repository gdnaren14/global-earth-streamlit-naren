"""No third-party dependencies. Geometry is spherical-track sampling, not an official landfall prediction."""
from dataclasses import dataclass, asdict
from datetime import datetime, timezone, timedelta
from collections import defaultdict
import csv, io, math, json
from functools import cached_property

UTC = timezone.utc
R = 6371.0088
MAX_ROWS = 250000

def lon180(x):
    return (x + 180) % 360 - 180

def time_utc(s):
    t = datetime.fromisoformat(s.strip().replace("Z", "+00:00"))
    return t.replace(tzinfo=UTC) if t.tzinfo is None else t.astimezone(UTC)

def optional(s):
    try:
        v = float(s)
        return v if math.isfinite(v) and v >= 0 else None
    except (ValueError, TypeError):
        return None

@dataclass(frozen=True)
class Fix:
    sid: str
    name: str
    basin: str
    time: datetime
    lat: float
    lon: float
    wind_kt: float | None = None
    pressure_hpa: float | None = None
    kind: str = "observed"
    source: str = ""
    issue: datetime | None = None
    track_type: str = ""
    uncertainty_km: float | None = None

def parse_tracks(text, mode="ibtracs"):
    """IBTrACS v4 CSV or a documented normalized CSV. Reject invalid points; retain source/issue."""
    if mode not in ("ibtracs", "normalized"):
        raise ValueError("Unknown CSV format")
    r = csv.DictReader(io.StringIO(text.lstrip("\ufeff")))
    required = {"SID","ISO_TIME","LAT","LON"} if mode == "ibtracs" else {"sid","time_utc","lat","lon","kind","source"}
    if not required.issubset(r.fieldnames or []):
        raise ValueError("Missing CSV columns: " + ", ".join(sorted(required-set(r.fieldnames or []))))
    groups = defaultdict(list)
    rejected = 0
    for i, row in enumerate(r):
        if i >= MAX_ROWS: raise ValueError("Too many rows; select a smaller archive")
        try:
            if mode == "ibtracs":
                # Units row and spur tracks are deliberately excluded.
                if not (row.get("ISO_TIME") or "").strip(): continue
                track = (row.get("TRACK_TYPE") or "").strip().lower()
                if "spur" in track: continue
                f = Fix(row["SID"].strip(), row.get("NAME","").strip(), row.get("BASIN","").strip(),
                    time_utc(row["ISO_TIME"]), float(row["LAT"]), lon180(float(row["LON"])),
                    optional(row.get("WMO_WIND")), optional(row.get("WMO_PRES")),
                    "observed", "NOAA IBTrACS WMO " + (row.get("WMO_AGENCY") or "").strip(), None, track)
            else:
                kind = row["kind"].strip().lower()
                issue = time_utc(row["issue_utc"]) if row.get("issue_utc","").strip() else None
                if kind not in ("observed","forecast","synthetic") or (kind == "forecast" and issue is None):
                    raise ValueError("Invalid kind or missing forecast issue")
                f = Fix(row["sid"].strip(), row.get("name","").strip(), row.get("basin","").strip(),
                    time_utc(row["time_utc"]), float(row["lat"]), lon180(float(row["lon"])),
                    optional(row.get("wind_kt")), optional(row.get("pressure_hpa")), kind, row["source"].strip(),
                    issue, "", optional(row.get("uncertainty_km")))
                if kind == "forecast" and f.time < issue: raise ValueError("Forecast valid before issue")
            original_lon = float(row["LON"] if mode=="ibtracs" else row["lon"])
            if not f.sid or not f.source.strip() or not math.isfinite(f.lat) or not -90 <= f.lat <= 90 or not math.isfinite(original_lon) or not -180 <= original_lon <= 360:
                raise ValueError("Invalid location")
            groups[(f.sid,f.kind,f.issue)].append(f)
        except (ValueError, TypeError, KeyError, AttributeError, OverflowError):
            rejected += 1
    tracks = {}
    for k, fixes in groups.items():
        by_time = defaultdict(list)
        for f in fixes: by_time[f.time].append(f)
        clean = []
        for t, rows in sorted(by_time.items()):
            # Conflicting duplicate fixes are dropped rather than arbitrarily selected.
            if len(set(rows)) == 1: clean.append(rows[0])
            else: rejected += len(rows)
        if clean: tracks[k] = clean
    return tracks, rejected

def _vector(lat,lon):
    p,l=map(math.radians,(lat,lon))
    return math.cos(p)*math.cos(l),math.cos(p)*math.sin(l),math.sin(p)

def _angle(a,b):
    return math.acos(max(-1.,min(1.,sum(x*y for x,y in zip(a,b)))))

def distance(a,b):
    return R*_angle(_vector(a.lat,a.lon),_vector(b.lat,b.lon))

def interpolate(a,b,t):
    va,vb=_vector(a.lat,a.lon),_vector(b.lat,b.lon)
    d=_angle(va,vb)
    if d < 1e-10: return a.lat,a.lon
    if math.pi-d < 1e-8: raise ValueError("Ambiguous antipodal segment")
    v=[(math.sin((1-t)*d)*x+math.sin(t*d)*y)/math.sin(d) for x,y in zip(va,vb)]
    return math.degrees(math.atan2(v[2],math.hypot(v[0],v[1]))),lon180(math.degrees(math.atan2(v[1],v[0])))

class Ring:
    def __init__(self, points):
        if len(points)<4: raise ValueError("Invalid polygon ring")
        self.p=[(float(x[0]),float(x[1])) for x in points]
        if any(not (math.isfinite(x) and math.isfinite(y) and -180<=x<=180 and -90<=y<=90) for x,y in self.p):
            raise ValueError("GeoJSON must use longitude/latitude degrees")
        if self.p[0]!=self.p[-1]: raise ValueError("Unclosed polygon ring")
        # RFC 7946 geometries crossing the antimeridian should be split before use.
        if any(abs(b[0]-a[0]) > 180.00001 and not (a[1]==b[1] and abs(a[1])==90) for a,b in zip(self.p,self.p[1:])):
            raise ValueError("Polygon must be split at antimeridian")
        xs,ys=zip(*self.p); self.box=min(xs),min(ys),max(xs),max(ys)
        self.edges=list(zip(self.p,self.p[1:]))
    def inside(self,x,y):
        xmin,ymin,xmax,ymax=self.box
        if not (xmin<=x<=xmax and ymin<=y<=ymax): return False
        flag=False
        for (x1,y1),(x2,y2) in self.edges:
            if (y1>y)!=(y2>y) and x < (x2-x1)*(y-y1)/(y2-y1)+x1: flag=not flag
        return flag

class Land:
    def __init__(self, obj):
        self.polygons=[]
        def add(g, label=""):
            typ=g.get("type")
            if typ=="FeatureCollection":
                for f in g.get("features",[]): add(f)
            elif typ=="Feature":
                p=g.get("properties") or {}
                label=str(p.get("name") or p.get("NAME_1") or p.get("NAME") or p.get("admin") or "")
                if g.get("geometry"): add(g["geometry"],label)
            elif typ in ("Polygon","MultiPolygon"):
                polys=[g["coordinates"]] if typ=="Polygon" else g["coordinates"]
                for polygon in polys:
                    if not polygon: raise ValueError("Empty polygon")
                    self.polygons.append(([Ring(r) for r in polygon],label))
            else: raise ValueError("Only polygon GeoJSON is supported")
        add(obj)
        if not self.polygons: raise ValueError("Empty land mask")
    def contains(self,lat,lon):
        return any(r[0].inside(lon,lat) and not any(h.inside(lon,lat) for h in r[1:]) for r,_ in self.polygons)
    def names(self,lat,lon):
        return sorted({n for r,n in self.polygons if n and r[0].inside(lon,lat) and not any(h.inside(lon,lat) for h in r[1:])})

@dataclass(frozen=True)
class Crossing:
    time: datetime
    lat: float
    lon: float
    start_utc: datetime
    end_utc: datetime
    kind: str
    distance_km: float
    wind_kt: float | None
    pressure_hpa: float | None
    uncertainty_km: float | None
    region: str
    def record(self):
        d=asdict(self)
        for k in ("time","start_utc","end_utc"): d[k]=d[k].isoformat()
        return d

def _blend(a,b,t):
    return a+(b-a)*t if a is not None and b is not None else None

def crossings(fixes,land,step_km=10.,max_gap_hours=12.,regions=None):
    """Find sampled sea→land transitions along great-circle interpolation.
    Bracket and refine each detected transition, do not bridge long reporting gaps.
    Narrow land features between samples can be missed; crossing timestamps are estimates.
    """
    if not 1<=step_km<=50 or not 1<=max_gap_hours<=48: raise ValueError("Invalid sample step or gap")
    results=[]; skipped=0
    for a,b in zip(fixes,fixes[1:]):
        if (a.sid,a.kind,a.issue)!=(b.sid,b.kind,b.issue): raise ValueError("Mixed tracks")
        duration=b.time-a.time
        if not timedelta(0)<duration<=timedelta(hours=max_gap_hours):
            skipped+=1; continue
        dist=distance(a,b)
        if dist>=math.pi*R-0.1: skipped+=1; continue
        n=max(1,math.ceil(dist/step_km))
        prev=land.contains(a.lat,a.lon)
        for j in range(1,n+1):
            right=j/n
            lat,lon=interpolate(a,b,right)
            now=land.contains(lat,lon)
            if now and not prev:
                lo=(j-1)/n; hi=right
                for _ in range(22):
                    mid=(lo+hi)/2
                    if land.contains(*interpolate(a,b,mid)): hi=mid
                    else: lo=mid
                lat,lon=interpolate(a,b,hi)
                # classify just inside land; regions are optional uploaded polygons
                rlat,rlon=interpolate(a,b,right)
                region="; ".join(regions.names(rlat,rlon)) if regions else ""
                results.append(Crossing(a.time+duration*hi,lat,lon,a.time,b.time,a.kind,dist,
                    _blend(a.wind_kt,b.wind_kt,hi),_blend(a.pressure_hpa,b.pressure_hpa,hi),
                    max(a.uncertainty_km,b.uncertainty_km) if a.uncertainty_km is not None and b.uncertainty_km is not None else None,region))
            prev=now
    return results,skipped

def split_track(fixes):
    """Split at antimeridian for viewers; avoid connecting across whole world."""
    segments=[]
    current=[]
    for f in fixes:
        if current and abs(f.lon-current[-1].lon)>180:
            segments.append(current); current=[]
        current.append(f)
    if current: segments.append(current)
    return segments

def records_csv(rows):
    if not rows: return ""
    out=io.StringIO()
    w=csv.DictWriter(out,fieldnames=list(rows[0])); w.writeheader();w.writerows(rows)
    return out.getvalue()
