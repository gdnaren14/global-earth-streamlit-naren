"""USGS global past-day catalog; not a prediction or alert service."""
from datetime import datetime,timezone
import math
from .api_client import fetch_json,envelope
URL="https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/all_day.geojson"
def parse(obj):
    if obj.get("type")!="FeatureCollection":raise ValueError("Expected USGS GeoJSON")
    records=[]
    for f in obj["features"]:
        g,p=f["geometry"],f["properties"]
        if g["type"]!="Point":continue
        x,y,z=g["coordinates"][:3]
        if not all(math.isfinite(n) for n in (x,y,z)) or not -180<=x<=180 or not -90<=y<=90:raise ValueError("Invalid event coordinates")
        records.append({"id":f["id"],"lon":x,"lat":y,"depth_km":z,"magnitude":p["mag"],
                        "place":p["place"],"time":datetime.fromtimestamp(p["time"]/1000,timezone.utc).isoformat()})
    ts=datetime.fromtimestamp(obj["metadata"]["generated"]/1000,timezone.utc).isoformat()
    return envelope("USGS earthquakes (past day)",URL,records,ts)
def fetch():return parse(fetch_json(URL))
