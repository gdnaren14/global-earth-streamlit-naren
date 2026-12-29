import xml.etree.ElementTree as ET
from .engine import split_track
NS="http://www.opengis.net/kml/2.2"
ET.register_namespace("",NS)
def el(parent,tag,value=None):
    e=ET.SubElement(parent, "{"+NS+"}"+tag)
    if value is not None: e.text=str(value)
    return e

def kml_track(fixes, events, note="", gap_hours=12):
    root=ET.Element("{"+NS+"}kml")
    doc=el(root,"Document")
    el(doc,"name",f"{fixes[0].name} — {fixes[0].kind} track")
    el(doc,"description","Research visualization only. Not an official forecast or warning. "+note)
    # Break on reporting gaps and antimeridian. Points are always shown.
    for idx,f in enumerate(fixes):
        pm=el(doc,"Placemark");el(pm,"name",f"{f.kind}: {f.time.isoformat()}")
        el(pm,"description",f"Source: {f.source}; issue: {f.issue}; wind knots: {f.wind_kt}; pressure hPa: {f.pressure_hpa}")
        ts=el(pm,"TimeStamp");el(ts,"when",f.time.isoformat())
        pt=el(pm,"Point");el(pt,"coordinates",f"{f.lon},{f.lat},0")
        if idx:
            a=fixes[idx-1]
            if (f.time-a.time).total_seconds()>3600*gap_hours or abs(f.lon-a.lon)>180:continue
            pm=el(doc,"Placemark");el(pm,"name",f"{f.kind} track segment")
            style=el(pm,"Style");line=el(style,"LineStyle");el(line,"color","ff45adff" if f.kind=="forecast" else "ffffbb22");el(line,"width","3")
            ls=el(pm,"LineString");el(ls,"tessellate","1");el(ls,"coordinates",f"{a.lon},{a.lat},0 {f.lon},{f.lat},0")
    for e in events:
        pm=el(doc,"Placemark");el(pm,"name",f"Estimated {e.kind} sea-to-land crossing")
        el(pm,"description",f"UTC estimate: {e.time.isoformat()}; source interval: {e.start_utc} to {e.end_utc}; region: {e.region or 'not classified'}; not an official landfall.")
        ts=el(pm,"TimeStamp");el(ts,"when",e.time.isoformat())
        pt=el(pm,"Point");el(pt,"coordinates",f"{e.lon},{e.lat},0")
    return ET.tostring(root,encoding="utf-8",xml_declaration=True)
