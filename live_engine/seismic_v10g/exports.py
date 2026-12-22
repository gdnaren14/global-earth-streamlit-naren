"""Quality summaries and opt-in KML; no credentials or private waveform samples."""
import csv,io
import xml.etree.ElementTree as ET
from .quality import health
from live_engine.seismic_v10f.schema import iso
def metrics_csv(rows):
    if not rows:return ""
    f=io.StringIO();w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows);return f.getvalue()
def quality_kml(stations,now):
    ns="http://www.opengis.net/kml/2.2";ET.register_namespace("",ns)
    def add(el,name,value=None):
        sub=ET.SubElement(el,"{"+ns+"}"+name)
        if value is not None:sub.text=str(value)
        return sub
    root=ET.Element("{"+ns+"}kml");doc=add(root,"Document")
    add(doc,"name","Seismic instrument quality — research / demonstration")
    add(doc,"description","As-of gateway UTC: "+iso(now)+". Operator-declared locations and status only. Synthetic and historical are not live. Not an earthquake hazard map.")
    for id,color in (("demo","ffae6728"),("review","ff20a5ef"),("recent","ff53823c")):
        style=add(doc,"Style");style.set("id",id);ic=add(style,"IconStyle");add(ic,"color",color);add(ic,"scale",1.05)
    for r in stations:
        if not r["publish_kml"]:continue
        q=health(r)
        p=add(doc,"Placemark");add(p,"name",r["label"])
        style="demo" if r["source_kind"] in ("historical_replay","synthetic_acceleration") else "recent" if q["overall"].startswith("recent") else "review"
        add(p,"styleUrl","#"+style)
        add(p,"description",f"Source: {r['source_kind']}\nBasis: {r['location_basis']}\n{q['overall']}\nHeartbeat: {q['heartbeat_status']}\nSample freshness: {q['sample_status']}\nNot verified ground motion.")
        add(add(p,"Point"),"coordinates",f"{r['lon']},{r['lat']},0")
    return ET.tostring(root,encoding="utf-8",xml_declaration=True)
