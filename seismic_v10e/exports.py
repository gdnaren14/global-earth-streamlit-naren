"""KML projection of last snapshot at matched station metadata coordinates."""
from datetime import datetime,timezone
from pathlib import Path
import xml.etree.ElementTree as ET
from .stream import codes,iso
from live_engine.seismic_v10d.sources import archive,utc
K="http://www.opengis.net/kml/2.2"
ET.register_namespace("",K)
def tag(x):return "{"+K+"}"+x
def child(p,k,v=None):
    t=ET.SubElement(p,tag(k))
    if v is not None:t.text=str(v)
    return t
def metadata_match(d,station_rows):
    if not d["t"]:return None
    net,sta,_,_=codes(d["sid"]);start=datetime.fromtimestamp(d["t"][0],timezone.utc);end=datetime.fromtimestamp(d["t"][-1],timezone.utc)
    matches=[]
    for r in station_rows:
        if r["network"]==net and r["station"]==sta and r["kind"]=="provider metadata" and utc(r["start_utc"])<=start and (not r["end_utc"] or utc(r["end_utc"])>=end):
            if not any((a["lat"],a["lon"],a["start_utc"],a["end_utc"])==(r["lat"],r["lon"],r["start_utc"],r["end_utc"]) for a in matches):matches.append(r)
    return matches[0] if len(matches)==1 else None
def snapshot_kml(d,station_rows=None):
    if station_rows is None:station_rows=archive("stations_global")["stations"]+archive("stations_regional")["stations"]
    root=ET.Element(tag("kml"));doc=child(root,"Document");child(doc,"name","SEISMIC V1.0E — "+d["kind"]+" — "+d["sid"])
    warning="Historical replay; receipt times simulated; not Karnataka." if d["kind"]=="historical_replay" else "Collector snapshot, not verified operational telemetry or alert."
    info=f'{warning} Source: {d["source"]}; published UTC: {d["published_utc"]}; status: {d["status"]}; retained samples: {len(d["x"])}; internal gaps: {d["missing_internal"]}; raw digital counts, no calibrated ground motion.'
    r=metadata_match(d,station_rows)
    if not r:
        child(doc,"description",info+" No unique station metadata epoch match; no location plotted.");return ET.tostring(root,encoding="utf-8",xml_declaration=True)
    child(doc,"description",info)
    p=child(doc,"Placemark");child(p,"name",d["sid"]);child(p,"description",info+" Waveform UTC: "+iso(d["t"][0])+" to "+iso(d["t"][-1])+". Station metadata epoch: "+r["start_utc"]+" to "+(r["end_utc"] or "unspecified")+".")
    point=child(p,"Point");child(point,"altitudeMode","clampToGround");child(point,"coordinates",f'{r["lon"]},{r["lat"]},0')
    return ET.tostring(root,encoding="utf-8",xml_declaration=True)
def local_link(path):
    root=ET.Element(tag("kml"));d=child(root,"Document");child(d,"name","Local collector snapshot — V1.0E")
    n=child(d,"NetworkLink");child(n,"name","Local file snapshot (same host)")
    l=child(n,"Link");child(l,"href",Path(path).resolve().as_uri());child(l,"refreshMode","onInterval");child(l,"refreshInterval",10)
    return ET.tostring(root,encoding="utf-8",xml_declaration=True)
