"""NOAA SWPC planetary Kp estimate; UTC, not local magnetic field."""
from .api_client import fetch_json,envelope
from ._core.grid import iso
URL="https://services.swpc.noaa.gov/products/noaa-planetary-k-index.json"
def parse(obj):
    if not isinstance(obj,list) or not obj:raise ValueError("Empty SWPC feed")
    if isinstance(obj[0],list):
        keys=obj[0];obj=[dict(zip(keys,row)) for row in obj[1:]]
    records=[]
    for row in obj:
        t=str(row["time_tag"]).replace(" ","T")
        if not t.endswith("Z") and "+" not in t[10:]:t+="Z"
        kp=float(row["Kp"])
        if not 0<=kp<=9:raise ValueError("Kp outside 0–9")
        records.append({"time":iso(t),"kp":kp,"station_count":row.get("station_count")})
    records.sort(key=lambda r:r["time"])
    return envelope("NOAA SWPC planetary Kp",URL,records,records[-1]["time"])
def fetch():return parse(fetch_json(URL))
