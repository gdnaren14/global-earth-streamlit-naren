"""Missingness-aware coastal research summaries."""
import math,csv,io,statistics
from datetime import timedelta
from .providers import utc
from .coastline import coords,distance_km

def accumulation(series,key):
    if series["units"].get(key)!="mm":raise ValueError("Expected mm increment data")
    if series["interval"] not in ("hourly","daily"):raise ValueError("Unsupported interval")
    dt=timedelta(hours=1 if series["interval"]=="hourly" else 24)
    times=list(map(utc,series["times"]));vals=series["series"][key]
    out=[];total=0.;valid=True
    for i,v in enumerate(vals):
        if i and times[i]-times[i-1]!=dt:valid=False
        if v is None or v<0:valid=False
        if valid:total+=v
        out.append(round(total,6) if valid else None)
    return out

def daily_precip(s):
    """Hourly increments belong to preceding hour; group by interval start in UTC."""
    if s["interval"]!="hourly" or s["units"].get("precipitation")!="mm":raise ValueError("Expected hourly precipitation in mm")
    d={}
    for t,v in zip(s["times"],s["series"]["precipitation"]):
        instant=utc(t)
        if instant.minute or instant.second or instant.microsecond:raise ValueError("Expected hourly UTC boundary")
        start=instant-timedelta(hours=1);d.setdefault(start.date().isoformat(),[]).append((start.hour,v))
    return {day:round(sum(v for _,v in rows),6) if len(rows)==24 and {h for h,_ in rows}==set(range(24)) and all(v is not None and v>=0 for _,v in rows) else None for day,rows in sorted(d.items())}

def compare(rain,river):
    d=daily_precip(rain)
    return [{"date":utc(t).date().isoformat(),"precipitation_mm":d.get(utc(t).date().isoformat()),"river_discharge":q} for t,q in zip(river["times"],river["series"]["river_discharge"]) if utc(t).date().isoformat() in d]

def monthly(s):
    if s["interval"]!="daily" or s["units"].get("precipitation_sum")!="mm":raise ValueError("Expected daily precipitation")
    import calendar
    d={}
    for t,v in zip(s["times"],s["series"]["precipitation_sum"]):
        date=utc(t).date();d.setdefault(date.isoformat()[:7],[]).append((date.day,v))
    result=[]
    for m,rows in sorted(d.items()):
        y,mo=map(int,m.split("-"));expected=calendar.monthrange(y,mo)[1]
        valid=[v for _,v in rows if v is not None and v>=0]
        complete=len(rows)==expected and len({day for day,_ in rows})==expected and len(valid)==expected
        result.append({"month":m,"days_with_data":len(valid),"calendar_days":expected,"total_mm":round(sum(valid),6) if complete else None})
    return result
def nearest_hour(s,instant):
    target=utc(instant);return min(range(len(s["times"])),key=lambda i:abs(utc(s["times"][i])-target))
def track_csv(blob):
    """IBTrACS v4 CSV subset. Never derive wind intensity categories from mixed averages."""
    if len(blob)>15_000_000:raise ValueError("Use a subset smaller than 15 MB")
    reader=csv.DictReader(io.StringIO(blob.decode("utf-8-sig")))
    required={"SID","NAME","ISO_TIME","LAT","LON"}
    if not required<=set(reader.fieldnames or []):raise ValueError("Required fields: "+", ".join(sorted(required)))
    rows=[];skipped=0;seen=set()
    for index,row in enumerate(reader):
        if index>=75000:raise ValueError("Select a smaller basin/storm CSV")
        # The NOAA CSV units row has blank SID or ISO_TIME.
        try:
            sid=row["SID"].strip();t=utc(row["ISO_TIME"].strip()).isoformat().replace("+00:00","Z")
            lat,lon=coords(row["LAT"],row["LON"])
            if not sid or (sid,t) in seen:raise ValueError("Missing or duplicate SID/time")
        except (ValueError,TypeError,AttributeError):skipped+=1;continue
        def val(k):
            try:
                v=float(row.get(k,""))
                return v if math.isfinite(v) and v>=0 else None
            except (ValueError,TypeError):return None
        seen.add((sid,t))
        rows.append(dict(sid=sid[:60],name=row["NAME"][:80],time=t,lat=lat,lon=lon,usa_wind_kt=val("USA_WIND"),wmo_wind_kt=val("WMO_WIND"),wmo_agency=(row.get("WMO_AGENCY") or "")[:80],nature=(row.get("NATURE") or "")[:20]))
    return sorted(rows,key=lambda r:(r["sid"],r["time"])),skipped
def proximity(track,scale=110):
    if len(track)>500:raise ValueError("Select ≤500 track samples to avoid slow computation")
    return [dict(r,distance_km=round(distance_km(r["lat"],r["lon"],scale),2)) for r in track]
