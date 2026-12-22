"""Export only public catalogue data. No waveform or private station information."""
from xml.etree import ElementTree as ET
from .catalogue import validate_snapshot,archive
NS="http://www.opengis.net/kml/2.2"
def _kml(rows,label):
    ET.register_namespace("",NS)
    def add(p,k,v=None):
        e=ET.SubElement(p,"{"+NS+"}"+k)
        if v is not None:e.text=str(v)
        return e
    root=ET.Element("{"+NS+"}kml");doc=add(root,"Document");add(doc,"name",label)
    add(doc,"description",f"{len(rows)} reported records in layer. Incomplete catalogue. Zero records do not establish absence of earthquakes. Surface markers, not hazard estimates or forecasts.")
    for r in rows:
        p=add(doc,"Placemark");add(p,"name",f"M {r['mag']} — {r['id']}")
        add(p,"description",f"{r.get('source','USGS')} | {r.get('place','')} | {r['time_utc']} | reported depth {r['depth_km']} km | magnitude type {r.get('mag_type','unspecified')} | {r.get('status','unspecified')} | {label}")
        add(add(p,"TimeStamp"),"when",r["time_utc"]);add(add(p,"Point"),"coordinates",f"{r['lon']},{r['lat']},0")
    return ET.tostring(root,encoding="utf-8",xml_declaration=True)
def archive_kml():
    meta,rows=archive()
    return _kml(rows,"Bundled USGS regional historical catalogue — "+meta["retrieved_utc"])
def latest_kml(snapshot):
    s=validate_snapshot(snapshot)
    return _kml(s["events"],"USGS public regional query retrieved "+s["retrieved_utc"]+" | "+s["params"]["starttime"]+" to "+s["params"]["endtime"]+(" — AT LIMIT" if s["truncated_or_at_limit"] else ""))
