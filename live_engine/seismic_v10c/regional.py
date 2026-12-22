"""Regional station mapping and time-coincidence candidates, not source location."""
import csv,io,math
from datetime import timedelta
from live_engine.seismic_v10a.core import number,timestamp,iso,distance,REGION,select,UTC
from live_engine.seismic_v10a.kml import NS,add
from xml.etree.ElementTree import Element,tostring

def csv_rows(text,required,limit=10000):
    r=csv.DictReader(io.StringIO(text))
    if not set(required)<=set(r.fieldnames or []):raise ValueError("Required columns: "+",".join(required))
    results=[]
    for i,row in enumerate(r):
        if i>=limit:raise ValueError("Row limit exceeded")
        results.append(row)
    if not results:raise ValueError("Empty data")
    return results
def coords(row):
    lat,lon=number(row["latitude"]),number(row["longitude"])
    if not -90<=lat<=90 or not -180<=lon<=180:raise ValueError("Invalid coordinates")
    return lat,lon

def station_motion(text):
    """One common event/window, one row per station/component. No interpolation."""
    cols=["station_id","latitude","longitude","event_id","window_start_utc","window_end_utc","component","pga_m_s2","pgv_m_s","source"]
    rows=csv_rows(text,cols);out=[];seen=set();windows=set()
    for r in rows:
        lat,lon=coords(r);pga,pgv=number(r["pga_m_s2"]),number(r["pgv_m_s"])
        if min(pga,pgv)<0 or not all(r[k].strip() for k in ["station_id","event_id","component","source"]):raise ValueError("Require nonnegative peaks and provenance")
        if r["component"].upper() not in ("E","N","U","H_RESULTANT","3D_RESULTANT"):raise ValueError("Invalid component")
        begin,end=timestamp(r["window_start_utc"]),timestamp(r["window_end_utc"])
        if end<=begin:raise ValueError("Invalid sample window")
        windows.add((r["event_id"],iso(begin),iso(end),r["component"].upper()))
        if r["station_id"] in seen:raise ValueError("Repeated station ID")
        seen.add(r["station_id"])
        out.append({"station_id":r["station_id"],"lat":lat,"lon":lon,"pga_m_s2":pga,"pgv_m_s":pgv,
                    "source":r["source"],"event_id":r["event_id"],"window_start_utc":iso(begin),"window_end_utc":iso(end),"component":r["component"].upper()})
    if len(windows)!=1:raise ValueError("All rows must refer to the same event, window and component")
    return out
def phase_picks(text):
    rows=csv_rows(text,["station_id","latitude","longitude","phase","arrival_utc","source"])
    out=[];seen=set();station_coords={}
    for r in rows:
        lat,lon=coords(r);sid=r["station_id"].strip();phase=r["phase"].strip().upper()
        if not sid or not r["source"].strip() or phase not in ("P","S"):raise ValueError("Station, P/S phase and provenance required")
        t=timestamp(r["arrival_utc"]);key=(sid,phase,iso(t))
        if key in seen:raise ValueError("Duplicate phase pick")
        seen.add(key)
        if sid in station_coords and station_coords[sid]!=(lat,lon):raise ValueError("Station coordinate mismatch")
        station_coords[sid]=(lat,lon)
        out.append({"station_id":sid,"lat":lat,"lon":lon,"phase":phase,"arrival_utc":iso(t),"source":r["source"]})
    return out
def associate(picks,window_s=25.,min_stations=3,max_separation_km=250.,phase="P"):
    """Greedy fixed-window, pairwise-distance coincidence clusters.
    Not a velocity model, origin time, hypocentre or validated earthquake detector.
    Unassigned picks discarded; never combine phases or infer new observations.
    """
    if not 0<window_s<=120 or not 2<=min_stations<=20 or not 0<max_separation_km<=1000 or phase not in ("P","S"):
        raise ValueError("Invalid association settings")
    rows=sorted([p for p in picks if p["phase"]==phase],key=lambda p:timestamp(p["arrival_utc"]))
    groups=[];used=set()
    for i,anchor in enumerate(rows):
        if i in used:continue
        t0=timestamp(anchor["arrival_utc"]);chosen=[i];stations={anchor["station_id"]}
        for j in range(i+1,len(rows)):
            p=rows[j]
            if (timestamp(p["arrival_utc"])-t0).total_seconds()>window_s:break
            if j in used or p["station_id"] in stations:continue
            if any(distance((p["lat"],p["lon"]),(rows[k]["lat"],rows[k]["lon"]))>max_separation_km for k in chosen):continue
            chosen.append(j);stations.add(p["station_id"])
        if len(chosen)>=min_stations:
            used.update(chosen);r=[rows[k] for k in chosen]
            groups.append({"candidate_id":len(groups)+1,"phase":phase,"first_arrival_utc":r[0]["arrival_utc"],
                        "last_arrival_utc":r[-1]["arrival_utc"],"station_count":len(r),"stations":sorted(stations),"picks":r})
    return groups
def points_kml(name,rows,key,unit,provenance):
    root=Element("{"+NS+"}kml");doc=add(root,"Document");add(doc,"name",name);add(doc,"description",provenance)
    for r in rows:
        p=add(doc,"Placemark");add(p,"name",str(r.get("station_id","Grid node"))+" | "+format(number(r[key]),".5g")+" "+unit)
        add(p,"description",provenance+" | "+str(r.get("source","")))
        add(add(p,"Point"),"coordinates",f"{number(r['lon'])},{number(r['lat'])},0")
    return tostring(root,encoding="utf-8",xml_declaration=True)
