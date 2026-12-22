"""USGS live catalogue and USGS tectonic boundary service. No invented events."""
import json
from datetime import datetime
from urllib.request import Request, urlopen
from urllib.parse import urlencode
from pathlib import Path
from .core import UTC, iso, number

FEEDS = {"all_day": "https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/all_day.geojson",
         "all_week": "https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/all_week.geojson",
         "all_month": "https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/all_month.geojson"}
PLATE = "https://earthquake.usgs.gov/arcgis/rest/services/eq/map_plateboundaries/MapServer"
ROOT = Path(__file__).resolve().parents[2]
LATEST = ROOT/"data/seismic/latest"
SOURCES = [
 ("USGS live earthquake feeds","Automatic catalogue","https://earthquake.usgs.gov/earthquakes/feed/v1.0/"),
 ("NCS India (RISEQ)","Official Indian event reports; API access not verified","https://riseq.seismo.gov.in/riseq/earthquake/recent_earthquake"),
 ("KSNDMC","Karnataka station network; request access","https://ksndmc.org/en/Activities/Geological"),
 ("NCS waveform data","Request access","https://seismo.gov.in/datasupply"),
 ("EMSC","Alternative catalogue; documented API, not integrated","https://www.seismicportal.eu/fdsn-wsevent.html"),
 ("GFZ GEOFON","Alternative catalogue; not integrated","https://geofon.gfz.de/fdsnws/event/1/"),
 ("EarthScope","FDSN station waveform data; station IDs/access needed","https://service.earthscope.org/fdsnws/dataselect/1/"),
 ("EarthScope GNSS","Station position time series; not integrated","https://observablehq.com/@earthscope/gnss-data-access"),
 ("USGS tectonic boundaries","Automatic map geometry; static geology","https://earthquake.usgs.gov/arcgis/rest/services/eq/map_plateboundaries/MapServer"),
 ("GSI BhuKosh","Local geology/faults; obtain authoritative map","https://bhukosh.gsi.gov.in/Bhukosh/Public"),
 ("GEM","Active fault GIS; CC BY-SA 4.0","https://www.globalquakemodel.org/product/active-faults-database"),
 ("USGS Google Earth feeds","Auto-refresh KML","https://earthquake.usgs.gov/earthquakes/feed/v1.0/kml.php"),
]

def get_json(url, timeout=20, maximum=25_000_000):
    req = Request(url, headers={"User-Agent":"KarnatakaSeismicDigitalTwin/1.0 (research dashboard)", "Accept":"application/json"})
    with urlopen(req,timeout=timeout) as r:
        data = r.read(maximum+1)
    if len(data) > maximum:
        raise ValueError("Response too large")
    result = json.loads(data)
    if not isinstance(result,dict) or "error" in result:
        raise ValueError("Provider error or invalid JSON response")
    return result

def parse_usgs(obj):
    if obj.get("type") != "FeatureCollection" or not isinstance(obj.get("features"),list):
        raise ValueError("Not a USGS feature collection")
    meta=obj.get("metadata",{})
    generated=iso(datetime.fromtimestamp(number(meta["generated"])/1000,UTC))
    rows, skipped = {}, 0
    for f in obj["features"]:
        try:
            p=f["properties"]
            if p.get("type") != "earthquake":
                continue
            if f["geometry"]["type"] != "Point":
                raise ValueError("Point required")
            lon,lat,depth=map(number,f["geometry"]["coordinates"][:3])
            if not (-180<=lon<=180 and -90<=lat<=90):
                raise ValueError("Invalid coordinate")
            eid=str(f["id"])
            if not eid:
                raise ValueError("Missing ID")
            row={"id":eid,"source":"USGS","time_utc":iso(datetime.fromtimestamp(number(p["time"])/1000,UTC)),
                 "updated_utc":iso(datetime.fromtimestamp(number(p.get("updated",p["time"]))/1000,UTC)),
                 "lat":lat,"lon":lon,"depth_km":depth,"mag": None if p.get("mag") is None else number(p["mag"]),
                 "mag_type":p.get("magType") or "unspecified","place":str(p.get("place") or ""),
                 "status":p.get("status") or "unspecified","url":str(p.get("url") or "")}
            if eid not in rows or rows[eid]["updated_utc"] < row["updated_utc"]:
                rows[eid]=row
        except (ValueError,KeyError,TypeError,OverflowError,OSError):
            skipped+=1
    return list(rows.values()), generated, skipped

def fetch(feed):
    url=FEEDS[feed]
    raw=get_json(url)
    events,generated,skipped=parse_usgs(raw)
    return {"source":"USGS","url":url,"feed":feed,"provider_time":generated,
            "retrieved_utc":iso(datetime.now(UTC)),"invalid_rows":skipped,"events":events}

def save_json(path,obj):
    import os, tempfile
    path.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w",dir=path.parent,delete=False,encoding="utf-8") as f:
        name=f.name
        json.dump(obj,f,ensure_ascii=False,allow_nan=False)
    os.replace(name,path)

def load_archive(feed):
    path=LATEST/(feed+".json")
    obj=json.loads(path.read_text(encoding="utf-8"))
    if obj.get("source")!="USGS" or obj.get("feed")!=feed:
        raise ValueError("Archive source mismatch")
    return obj

def line_features(obj):
    if obj.get("type") != "FeatureCollection" or not isinstance(obj.get("features"),list):
        raise ValueError("GeoJSON FeatureCollection required")
    lines=[]
    for f in obj["features"]:
        g=f.get("geometry") or {}
        typ=g.get("type")
        if typ not in ("LineString","MultiLineString"):
            continue
        props=f.get("properties") or {}
        name=str(props.get("NAME") or props.get("Name") or props.get("name") or props.get("LABEL") or "Geological line")
        for line in ([g["coordinates"]] if typ=="LineString" else g["coordinates"]):
            coords=[]
            for point in line:
                x,y=map(number,point[:2])
                if not (-180<=x<=180 and -90<=y<=90):
                    raise ValueError("WGS84 longitude/latitude required")
                coords.append((x,y))
            if len(coords)>=2:
                lines.append((name,coords))
    return lines

def fetch_plates():
    lines=[]
    for layer in (0,1):
        offset=0
        for _ in range(20):
            params={"where":"1=1","geometry":"55,0,105,45","geometryType":"esriGeometryEnvelope",
                    "inSR":"4326","outSR":"4326","spatialRel":"esriSpatialRelIntersects",
                    "outFields":"NAME","returnGeometry":"true","f":"geojson",
                    "orderByFields":"OBJECTID","resultOffset":offset,"resultRecordCount":500}
            obj=get_json(f"{PLATE}/{layer}/query?"+urlencode(params))
            lines.extend(line_features(obj))
            count=len(obj["features"])
            if count<500 and not obj.get("exceededTransferLimit"):
                break
            if count==0: raise ValueError("Incomplete plate pagination")
            offset+=count
        else: raise ValueError("Plate pagination exceeded limit")
    if not lines:
        raise ValueError("Provider returned no boundary geometry")
    return lines

def bundled_plates():
    """Static scientific model; not a real-time tectonic movement feed."""
    obj=json.loads((ROOT/"data/seismic/assets/PB2002_boundaries.geojson").read_text())
    return [(name,coords) for name,coords in line_features(obj)
            if any(55<=x<=105 and 0<=y<=45 for x,y in coords)]

def parse_manual_catalogue(content):
    """User transcription/export of official reports; separate from USGS."""
    import csv,io
    from .core import timestamp
    reader=csv.DictReader(io.StringIO(content))
    required={"event_id","time_utc","latitude","longitude","depth_km","magnitude","magnitude_type","place","source_url"}
    if not required.issubset(reader.fieldnames or []):
        raise ValueError("Missing required columns: "+", ".join(sorted(required)))
    seen=set();rows=[]
    for row in reader:
        eid=row["event_id"].strip()
        if not eid or eid in seen: raise ValueError("Missing or duplicate event_id")
        seen.add(eid)
        lat,lon,depth,mag=map(number,(row["latitude"],row["longitude"],row["depth_km"],row["magnitude"]))
        if not (-90<=lat<=90 and -180<=lon<=180): raise ValueError("Invalid coordinates")
        url=row["source_url"].strip()
        if not url.startswith("https://"): raise ValueError("HTTPS source report URL required")
        rows.append({"id":eid,"time_utc":iso(timestamp(row["time_utc"])),"lat":lat,"lon":lon,"depth_km":depth,
                     "mag":mag,"mag_type":row["magnitude_type"].strip() or "unspecified",
                     "place":row["place"],"url":url,"source":"User-imported report (not verified)",
                     "status":"manual import"})
        if len(rows)>10000: raise ValueError("Maximum 10000 records")
    return rows
