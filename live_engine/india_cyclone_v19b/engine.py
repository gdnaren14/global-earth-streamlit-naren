from collections import defaultdict, Counter
from dataclasses import dataclass, asdict, replace
from datetime import timedelta
import csv, io, math, re
from live_engine.landfall_v19a.engine import Fix, Land, distance, interpolate, crossings, time_utc, lon180, optional, records_csv

COAST_GROUPS={
    "Gujarat":"West coast","Maharashtra":"West coast","Goa":"West coast",
    "Karnataka":"West coast","Kerala":"West coast",
    "Dadra and Nagar Haveli and Daman and Diu":"West coast",
    "Daman and Diu":"West coast", "Tamil Nadu":"Southern / east coast",
    "Andhra Pradesh":"East coast","Odisha":"East coast","West Bengal":"East coast",
    "Puducherry":"East / west coastal enclaves","Lakshadweep":"Island territory",
    "Andaman and Nicobar Islands":"Island territory"}
def _key(s): return re.sub(r"[^a-z0-9]", "", s.lower().replace("&"," and "))
ALIASES={_key(n):n for n in COAST_GROUPS}
ALIASES.update({"orissa":"Odisha","pondicherry":"Puducherry","andamanandnicobar":"Andaman and Nicobar Islands",
                "andamannicobarislands":"Andaman and Nicobar Islands","dadraandnagarhavelianddamananddiu":"Dadra and Nagar Haveli and Daman and Diu",
                "tamilnadu":"Tamil Nadu"})
def coastal_name(s):
    return ALIASES.get(_key(s))

@dataclass(frozen=True)
class Point(Fix):
    subbasin: str = ""
    nature: str = ""
    agency: str = ""

def parse(text, mode="ibtracs"):
    """Keep all track fixes, including non-NI points, to avoid bridging basin exits."""
    if mode not in ("ibtracs","normalized"): raise ValueError("Unknown CSV format")
    reader=csv.DictReader(io.StringIO(text.lstrip("\ufeff")))
    required={"SID","ISO_TIME","LAT","LON","BASIN","SUBBASIN"} if mode=="ibtracs" else {"sid","time_utc","lat","lon","basin","subbasin","kind","source"}
    if not required.issubset(reader.fieldnames or []): raise ValueError("Missing columns: "+", ".join(sorted(required-set(reader.fieldnames or []))))
    groups=defaultdict(list); rejected=0
    for i,row in enumerate(reader):
        if i>=450000: raise ValueError("Excessive input; select smaller period")
        try:
            get=lambda k: (row.get(k) or "").strip()
            if mode=="ibtracs":
                if not get("ISO_TIME"): continue
                if "spur" in get("TRACK_TYPE").lower(): continue
                sid,name,basin,sub,t=get("SID"),get("NAME"),get("BASIN"),get("SUBBASIN"),get("ISO_TIME")
                lat,rawlon=float(get("LAT")),float(get("LON"))
                agency=get("WMO_AGENCY");source="NOAA IBTrACS v04r01 / WMO "+agency
                kind,issue="observed",None
                wind,pres=optional(get("WMO_WIND")),optional(get("WMO_PRES"))
                track_type,nature,unc=get("TRACK_TYPE"),get("NATURE"),None
            else:
                sid,name,basin,sub,t=get("sid"),get("name"),get("basin"),get("subbasin"),get("time_utc")
                lat,rawlon=float(get("lat")),float(get("lon"))
                kind,source=get("kind").lower(),get("source")
                agency=get("agency");issue=time_utc(get("issue_utc")) if get("issue_utc") else None
                wind,pres=optional(get("wind_kt")),optional(get("pressure_hpa"))
                track_type,nature,unc=get("track_type"),get("nature"),optional(get("uncertainty_km"))
                if kind not in ("observed","forecast","synthetic") or (kind=="forecast" and issue is None): raise ValueError()
                if kind=="forecast" and time_utc(t)<issue: raise ValueError()
                if kind!="forecast" and issue is not None: raise ValueError("Issue times belong to forecasts")
            if not sid or not source or not math.isfinite(lat) or not -90<=lat<=90 or not math.isfinite(rawlon) or not -180<=rawlon<=360: raise ValueError()
            # Missing pressure remains missing; no invented wind or pressure.
            if pres is not None and pres<=0: pres=None
            point=Point(sid,name,basin.upper(),time_utc(t),lat,lon180(rawlon),wind,pres,kind,source,issue,track_type,unc,sub.upper(),nature,agency)
            groups[(sid,kind,issue)].append(point)
        except (ValueError,TypeError,KeyError,OverflowError):rejected+=1
    result={}
    for k,points in groups.items():
        by_time=defaultdict(set)
        for f in points:by_time[f.time].add(f)
        chosen=[]
        for t,pts in sorted(by_time.items()):
            if len(pts)==1:chosen.append(next(iter(pts)))
            else:rejected+=len(pts)
        if any(p.basin=="NI" for p in chosen): result[k]=chosen
    return result,rejected

def normalize(groups):
    rows=[]
    for fixes in groups.values():
        for f in fixes:
            rows.append(dict(sid=f.sid,name=f.name,basin=f.basin,subbasin=f.subbasin,time_utc=f.time.isoformat(),
                             lat=f.lat,lon=f.lon,wind_kt=f.wind_kt,pressure_hpa=f.pressure_hpa,kind=f.kind,source=f.source,
                             issue_utc=f.issue.isoformat() if f.issue else "",uncertainty_km=f.uncertainty_km,
                             nature=f.nature,agency=f.agency,track_type=f.track_type))
    return records_csv(rows)

def ni_runs(points):
    run=[]
    for f in points:
        if f.basin=="NI":run.append(f)
        elif run:
            yield run;run=[]
    if run:yield run

def basin_origin(points):
    first=next((p for p in points if p.basin=="NI"),None)
    return {"AS":"Arabian Sea","BB":"Bay of Bengal"}.get(first.subbasin,"Unknown / other NI") if first else "Unknown / other NI"

def season(month):
    if not 1<=month<=12:raise ValueError("Invalid month")
    return "Winter (Jan–Feb)" if month<=2 else "Pre-monsoon (Mar–May)" if month<=5 else "Monsoon (Jun–Sep)" if month<=9 else "Post-monsoon (Oct–Dec)"

def summary(groups, start_year,end_year,origin="All", min_wind=None,kind=None):
    """Count one first NI fix per track; no forecast mix in observed statistics."""
    if start_year>end_year: raise ValueError("Reversed period")
    result={}
    for k,points in groups.items():
        ni=[p for p in points if p.basin=="NI"]
        if not ni or (kind and k[1]!=kind) or k[1]=="forecast":continue
        first=ni[0]; b=basin_origin(points)
        wind=max((p.wind_kt for p in ni if p.wind_kt is not None),default=None)
        if not start_year<=first.time.year<=end_year or (origin!="All" and b!=origin):continue
        if min_wind is not None and (wind is None or wind<min_wind):continue
        result[k]=dict(sid=k[0],name=first.name,kind=k[1],first_ni_utc=first.time.isoformat(),
                       year=first.time.year,month=first.time.month,season=season(first.time.month),
                       origin=b,peak_ni_wind_kt=wind,
                       min_ni_pressure_hpa=min((p.pressure_hpa for p in ni if p.pressure_hpa is not None),default=None))
    return result

def monthly(rows):
    counts=Counter(r["month"] for r in rows)
    return [dict(month=m,tracks=counts[m]) for m in range(1,13)]

def season_counts(rows):
    counts=Counter(r["season"] for r in rows)
    return [dict(season=s,tracks=counts[s]) for s in (season(1),season(3),season(6),season(10))]

class PreparedLand:
    """Same ring parity test as V1.9A, indexed by one-degree latitude bins."""
    def __init__(self, obj):
        self.polygons=Land(obj).polygons
        self.bins=defaultdict(list)
        for rings,label in self.polygons:
            ring_bins=[]
            for r in rings:
                edges=defaultdict(list)
                for a,b in r.edges:
                    if a[1]==b[1]:continue
                    for y in range(math.floor(min(a[1],b[1])),math.floor(max(a[1],b[1]))+1):edges[y].append((a,b))
                ring_bins.append((r.box,edges))
            for y in range(math.floor(rings[0].box[1]),math.floor(rings[0].box[3])+1):
                self.bins[y].append((ring_bins,label))
    @staticmethod
    def _inside(ring,x,y):
        (xmin,ymin,xmax,ymax),edges=ring
        if not xmin<=x<=xmax or not ymin<=y<=ymax:return False
        inside=False
        for (x1,y1),(x2,y2) in edges.get(math.floor(y),[]):
            if (y1>y)!=(y2>y) and x<(x2-x1)*(y-y1)/(y2-y1)+x1:inside=not inside
        return inside
    def matching(self,lat,lon):
        for rings,label in self.bins.get(math.floor(lat),[]):
            if self._inside(rings[0],lon,lat) and not any(self._inside(r,lon,lat) for r in rings[1:]):yield label
    def contains(self,lat,lon):return next(self.matching(lat,lon),None) is not None
    def names(self,lat,lon):return sorted(set(n for n in self.matching(lat,lon) if n))

def state_features(obj):
    """Normalize coastal administrative labels, never infer state from a nearest city."""
    if obj.get("type")!="FeatureCollection":raise ValueError("State boundary file must be FeatureCollection")
    features=[];names=set()
    for feature in obj.get("features",[]):
        p=feature.get("properties") or {}
        raw=p.get("shapeName") or p.get("name") or p.get("NAME_1") or p.get("NAME") or ""
        n=coastal_name(raw)
        if not n or not feature.get("geometry"):continue
        features.append({"type":"Feature","properties":{"name":n},"geometry":feature["geometry"]});names.add(n)
    if not features:raise ValueError("No recognized coastal state / UT polygons")
    return {"type":"FeatureCollection","features":features},sorted(names)

def classify(event,a,b,land,states,probe_km=5.):
    """Use only on-track samples on land, never nearest-state assignment."""
    if not 0<=probe_km<=10:raise ValueError("Probe distance out of range")
    if b.time<=a.time:return [],"Unclassified"
    frac=(event.time-a.time)/(b.time-a.time)
    d=distance(a,b)
    observed=set()
    for km in sorted({0.,min(.2,probe_km),min(1.,probe_km),min(3.,probe_km),probe_km}):
        f=min(1.,frac+km/max(d,1e-9))
        p=interpolate(a,b,f)
        if land.contains(*p):observed.update(states.names(*p))
    names=sorted(observed)
    return names, "Classified" if len(names)==1 else "Ambiguous" if names else "No coastal-state match"

def analyze(points,land,states,step_km=5.,gap=12,probe_km=5.):
    events=[];raw=[];skipped=0
    for run in ni_runs(points):
        for a,b in zip(run,run[1:]):
            es,s=crossings([a,b],land,step_km,gap);skipped+=s
            for e in es:
                ns,status=classify(e,a,b,land,states,probe_km)
                label=ns[0] if status=="Classified" else status
                group=COAST_GROUPS.get(label,"Unresolved")
                row=dict(sid=a.sid,name=a.name,**e.record(),state=label,candidate_states="; ".join(ns),
                         coast_group=group,classification=status,origin=basin_origin(points),
                         season=season(e.time.month),probe_km=probe_km)
                raw.append(replace(e,region=label));events.append(row)
    return events,raw,skipped

def state_counts(rows):
    counts=Counter(r["state"] for r in rows if r["classification"]=="Classified")
    storms=defaultdict(set)
    for r in rows:
        if r["classification"]=="Classified":storms[r["state"]].add((r["sid"],r["kind"]))
    return [dict(state=n,coast=COAST_GROUPS[n],crossing_events=counts[n],unique_tracks=len(storms[n]))
            for n in sorted(COAST_GROUPS)]
