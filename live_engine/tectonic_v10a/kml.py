"""KML/KMZ export; source labels and timestamps preserved."""
import xml.etree.ElementTree as ET
import io,zipfile
from .engine import depth_bin,DEPTH
NS="http://www.opengis.net/kml/2.2"
ET.register_namespace("",NS)
def add(el,tag,text=None,**attrs):
    child=ET.SubElement(el,f"{{{NS}}}{tag}",attrs)
    if text is not None:child.text=str(text)
    return child
def doc(name,description):
    root=ET.Element(f"{{{NS}}}kml"); d=add(root,"Document");add(d,"name",name);add(d,"description",description);return root,d
def folder(doc,name):
    f=add(doc,"Folder");add(f,"name",name);return f
def encode(root):return ET.tostring(root,encoding="utf-8",xml_declaration=True)
def export(lines,regions,districts,events,source):
    root,d=doc("TECTONIC-V1.0A",source+" | PB2002 by Peter Bird / Hugo Ahlenius; reference points, not official district polygons or local faults.")
    f=folder(d,"PB2002 major plate boundaries")
    for line in lines:
        p=add(f,"Placemark");add(p,"name",line["name"]);add(p,"description",f'{line["a"]}/{line["b"]}; model record {line["id"]}; {line["type"]}')
        s=add(add(p,"Style"),"LineStyle");add(s,"color","ff56b4f2");add(s,"width",2)
        l=add(p,"LineString");add(l,"tessellate",1);add(l,"coordinates"," ".join(f"{x},{y},0" for x,y,*_ in line["coordinates"]))
    for name,rows in [("22 proposed Indian monitoring regions",regions),("Karnataka district headquarters",districts),("Reported seismic events (provider in placemark)",events)]:
        f=folder(d,name)
        for r in rows:
            p=add(f,"Placemark");add(p,"name",r.get("name") or r.get("district") or r.get("title"))
            add(p,"description"," | ".join(f"{k}: {v}" for k,v in r.items() if k not in ("lat","lon","name","district","title") and v is not None))
            if "time" in r:add(add(p,"TimeStamp"),"when",r["time"])
            add(add(p,"Point"),"coordinates",f'{r["lon"]},{r["lat"]},0')
    return encode(root)
def kmz(data):
    out=io.BytesIO()
    with zipfile.ZipFile(out,"w",zipfile.ZIP_DEFLATED) as z:z.writestr("doc.kml",data)
    return out.getvalue()
def network_link(url="http://127.0.0.1:8765/live_events.kml"):
    root,d=doc("Live reported earthquakes","Run scripts/serve_tectonic.py first. Local network link; updates every five minutes when server responds.")
    n=add(d,"NetworkLink");add(n,"name","USGS reported earthquakes");l=add(n,"Link");add(l,"href",url);add(l,"refreshMode","onInterval");add(l,"refreshInterval",300)
    return encode(root)
