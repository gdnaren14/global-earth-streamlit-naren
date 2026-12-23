"""Pure scientific helpers; no simulated events are returned as live data."""
from pathlib import Path
from datetime import datetime, timezone, timedelta
import json, math, urllib.request, urllib.parse
from collections import Counter

ROOT=Path(__file__).resolve().parents[2]
DATA=ROOT/"data/tectonic_v10a"
USGS="https://earthquake.usgs.gov/fdsnws/event/1/query"
FEED="https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/all_{}.geojson"
NCS_EVENT_ID="aEU0QS9iS2xnMHVVUzVOVFFEMmYxdz09"
NCS_LINKS={
    "Event bulletin":f"https://riseq.seismo.gov.in/riseq/earthquake/event/{NCS_EVENT_ID}/Reviewed",
    "Official interactive map":f"https://riseq.seismo.gov.in/riseq/interactive/index/{NCS_EVENT_ID}/Reviewed",
    "Official nearby seismicity":f"https://riseq.seismo.gov.in/riseq/nearby_seismicity/index/{NCS_EVENT_ID}/Reviewed",
    "Official felt report":f"https://riseq.seismo.gov.in/riseq/felt_report/index/{NCS_EVENT_ID}/Reviewed",
    "Official felt analysis":f"https://riseq.seismo.gov.in/riseq/dyfi/index/{NCS_EVENT_ID}/Reviewed",
}
PLATES={'AF': 'African', 'AM': 'Amur', 'AN': 'Antarctic', 'AP': 'Altiplano', 'AR': 'Arabian', 'AS': 'Aegean Sea', 'AT': 'Anatolia', 'AU': 'Australian', 'BH': 'Birds Head', 'BR': 'Balmoral Reef', 'BS': 'Banda Sea', 'BU': 'Burma', 'CA': 'Caribbean', 'CL': 'Caroline', 'CO': 'Cocos', 'CR': 'Conway Reef', 'EA': 'Easter', 'EU': 'Eurasian', 'FT': 'Futuna', 'GP': 'Galapagos', 'IN': 'Indian', 'JF': 'Juan de Fuca', 'JZ': 'Juan Fernandez', 'KE': 'Kermadec', 'MA': 'Mariana', 'MN': 'Manus', 'MO': 'Maoke', 'MS': 'Molucca Sea', 'NA': 'North American', 'NB': 'North Bismarck', 'ND': 'North Andes', 'NH': 'New Hebrides', 'NI': "Niuafo'ou", 'NZ': 'Nazca', 'OK': 'Okhotsk', 'ON': 'Okinawa', 'PA': 'Pacific', 'PM': 'Panama', 'PS': 'Philippine Sea', 'RI': 'Rivera', 'SA': 'South American', 'SB': 'South Bismarck', 'SC': 'Scotia', 'SL': 'Shetland', 'SO': 'Somalia', 'SS': 'Solomon Sea', 'SU': 'Sunda', 'SW': 'Sandwich', 'TI': 'Timor', 'TO': 'Tonga', 'WL': 'Woodlark', 'YA': 'Yangtze'}
# Stable feature index for this bundled PB2002 conversion, validated by pair and first coordinate below.
# Tags mean regional association, not a national boundary intersection.
TAGS={
 5:("Gulf of Aden / western Indian Ocean transition",["Somalia","Yemen","Offshore Indian Ocean"],("SO","IN")),
 13:("Carlsberg Ridge system",["Somalia","Offshore Indian Ocean"],("IN","SO")),
 60:("Northwestern India–Eurasia margin / Chaman region",["Pakistan","Afghanistan","Offshore Indian Ocean"],("EU","IN")),
 61:("Himalayan collision belt",["India","Pakistan","Nepal","Bhutan","China"],("EU","IN")),
 114:("Eastern margin / Indo-Burma region",["India","Myanmar","Bangladesh","China"],("IN","EU")),
 115:("Nicobar–Sumatra subduction sector",["India","Indonesia","Offshore Indian Ocean"],("BU","IN")),
 152:("Andaman–Nicobar subduction sector",["India","Myanmar","Offshore Indian Ocean"],("IN","BU")),
 153:("Northern Andaman / Arakan sector",["Myanmar","India","Offshore Indian Ocean"],("IN","BU")),
 157:("Diffuse central Indian Ocean boundary",["Offshore Indian Ocean"],("IN","AU")),
 218:("Murray Ridge / northern Arabian Sea",["Pakistan","Oman","Offshore Indian Ocean"],("AR","IN")),
 219:("Owen fracture zone / Arabian Sea",["Oman","Yemen","Offshore Indian Ocean"],("IN","AR"))
}
DEPTH=["≤30 km","31–70 km","71–150 km","151–300 km",">300 km"]
MAG=["<3","3.0–3.9","4.0–4.9","5.0–5.9","6.0–6.9","≥7"]
BOUNDS={"Global":None,"South Asia":[0,40,55,105],"Karnataka and surroundings":[11,19,73,79],"Himalayan belt":[25,37,72,98],"Andaman and Nicobar":[4,16,89,97],"Peninsular India":[7,25,67,89]}
def load(name): return json.loads((DATA/name).read_text(encoding="utf-8"))
def regions(): return load("regions.json")
def districts(): return load("districts.json")
def boundaries():
    out=[]
    for i,f in enumerate(load("PB2002_boundaries.geojson")["features"]):
        p=f["properties"]; pair=(p["PlateA"],p["PlateB"]); label=p["Name"]; countries=[]
        if i in TAGS:
            label,countries,expected=TAGS[i]
            if expected!=pair: raise ValueError(f"PB2002 segment {i} changed; review labels")
        out.append({"id":i,"a":pair[0],"b":pair[1],"name":label,"original":p["Name"],"type":p.get("Type") or "Not specified in conversion","countries":countries,"coordinates":f["geometry"]["coordinates"]})
    return out
def select_boundaries(plate=None,country=None):
    return [b for b in boundaries() if (not plate or plate in (b["a"],b["b"])) and (not country or country in b["countries"])]
def neighbours():
    return Counter(b["b"] if b["a"]=="IN" else b["a"] for b in select_boundaries("IN"))
def finite(v):
    try: return math.isfinite(float(v))
    except (ValueError,TypeError,OverflowError): return False
def depth_bin(d):
    if not finite(d):return "Unknown"
    return DEPTH[sum(float(d)>v for v in (30,70,150,300))]
def mag_bin(m):
    if not finite(m):return "Unknown"
    return MAG[sum(float(m)>=v for v in (3,4,5,6,7))]
def iso(ms):
    return datetime.fromtimestamp(ms/1000,timezone.utc).isoformat()
def parse_catalogue(obj):
    if obj.get("type")!="FeatureCollection" or not isinstance(obj.get("features"),list):
        raise ValueError("Invalid provider FeatureCollection")
    events=[]
    for f in obj["features"]:
        if not isinstance(f,dict):continue
        p=f.get("properties") or {}; g=f.get("geometry") or {}; c=g.get("coordinates") or []
        if g.get("type")!="Point" or len(c)<3 or not all(finite(v) for v in c[:3]) or not finite(p.get("time")):continue
        x,y,d=map(float,c[:3])
        if abs(x)>180 or abs(y)>90:continue
        try: t=iso(float(p["time"]))
        except (ValueError,OverflowError,OSError):continue
        m=float(p["mag"]) if finite(p.get("mag")) else None
        url=p.get("url") or ""
        if not url.startswith("https://earthquake.usgs.gov/"):url=""
        events.append(dict(id=str(f.get("id") or ""),source="USGS",title=str(p.get("place") or p.get("title") or "Unnamed event"),time=t,lat=y,lon=x,depth=d,mag=m,mag_type=p.get("magType"),status=p.get("status"),event_type=p.get("type"),felt=p.get("felt"),cdi=p.get("cdi"),mmi=p.get("mmi"),url=url))
    return sorted(events,key=lambda e:e["time"],reverse=True)
def fetch_catalogue(scope="South Asia",days=7,minmag=0,now=None):
    if scope not in BOUNDS or not 1<=days<=365 or not finite(minmag) or not -2<=minmag<=10:raise ValueError("Invalid query")
    now=now or datetime.now(timezone.utc)
    if scope=="Global" and days in (1,7,30):
        url=FEED.format({1:"day",7:"week",30:"month"}[days])
    else:
        params=dict(format="geojson",starttime=(now-timedelta(days=days)).isoformat(timespec="seconds"),endtime=now.isoformat(timespec="seconds"),minmagnitude=minmag,orderby="time",limit=20000)
        if BOUNDS[scope]:
            a,b,c,d=BOUNDS[scope]; params.update(minlatitude=a,maxlatitude=b,minlongitude=c,maxlongitude=d)
        url=USGS+"?"+urllib.parse.urlencode(params)
    req=urllib.request.Request(url,headers={"User-Agent":"GlobalEarthDigitalTwin/TECTONIC-V1.0A (educational catalogue viewer)","Accept":"application/json"})
    with urllib.request.urlopen(req,timeout=25) as r:
        raw=r.read(40_000_001)
        if len(raw)>40_000_000:raise ValueError("Response exceeds size limit")
    obj=json.loads(raw); events=parse_catalogue(obj)
    events=[e for e in events if e["mag"] is not None and e["mag"]>=minmag]
    count=len(obj["features"])
    return dict(events=events,source="USGS",url=url,retrieved=datetime.now(timezone.utc).isoformat(),provider_generated=obj.get("metadata",{}).get("generated"),raw_count=count,possibly_truncated=count>=20000)
def radians_unit(lat,lon):
    p,l=map(math.radians,(lat,lon));return (math.cos(p)*math.cos(l),math.cos(p)*math.sin(l),math.sin(p))
def dot(a,b):return sum(x*y for x,y in zip(a,b))
def cross(a,b):return (a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0])
def norm(a):return math.sqrt(dot(a,a))
def angle(a,b):return math.atan2(norm(cross(a,b)),max(-1,min(1,dot(a,b))))
def distance(lat,lon,lat2,lon2):return 6371.0088*angle(radians_unit(lat,lon),radians_unit(lat2,lon2))
def segment_distance(point,a,b):
    ab=angle(a,b); best=min(angle(point,a),angle(point,b)); normal=cross(a,b); n=norm(normal)
    if n<1e-12:return best
    normal=tuple(v/n for v in normal)
    projected=tuple(v-dot(point,normal)*w for v,w in zip(point,normal))
    qn=norm(projected)
    if qn<1e-12:return best
    for sign in (1,-1):
        q=tuple(sign*v/qn for v in projected)
        if angle(a,q)+angle(q,b)<=ab+1e-8:best=min(best,angle(point,q))
    return best
def nearest_boundary(lat,lon,lines):
    if not -90<=lat<=90 or not -180<=lon<=180:raise ValueError("Invalid coordinate")
    p=radians_unit(lat,lon);best=(math.inf,None)
    for line in lines:
        points=[radians_unit(y,x) for x,y,*_ in line["coordinates"]]
        for a,b in zip(points,points[1:]):
            d=6371.0088*segment_distance(p,a,b)
            if d<best[0]:best=(d,line)
    return best
def nearby(events,lat,lon,radius,exclude=None):
    result=[]
    for e in events:
        if exclude is not None and e["id"]==exclude:continue
        d=distance(lat,lon,e["lat"],e["lon"])
        if d<=radius:result.append(dict(e,distance_km=round(d,2)))
    return sorted(result,key=lambda e:e["distance_km"])
