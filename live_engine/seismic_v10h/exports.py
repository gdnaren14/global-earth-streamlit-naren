"""Only explicitly synthetic fixture KML. No remote/private stations exported."""
import xml.etree.ElementTree as ET
from live_engine.seismic_v10f.schema import iso
def event_kml(e):
    if e.get("mode")!="SYNTHETIC_ONLY":raise ValueError("Only synthetic fixture KML supported")
    ns="http://www.opengis.net/kml/2.2";ET.register_namespace("",ns)
    def add(p,k,v=None):
        r=ET.SubElement(p,"{"+ns+"}"+k)
        if v is not None:r.text=str(v)
        return r
    root=ET.Element("{"+ns+"}kml");doc=add(root,"Document");add(doc,"name","SYNTHETIC ONLY — research epicenter")
    add(doc,"description","Fictional event, illustrative station locations and constant-velocity model. NOT an earthquake observation or warning. Reference "+iso(e["truth"]["origin_epoch"]))
    for label,color in [("truth","ffad6c20"),("fit","ff2ca4e1"),("station","ff747474")]:
        s=add(doc,"Style");s.set("id",label);ic=add(s,"IconStyle");add(ic,"color",color);add(ic,"scale",1.)
    def point(label,row,style):
        p=add(doc,"Placemark");add(p,"name",label);add(p,"styleUrl","#"+style)
        add(p,"description","SYNTHETIC ONLY; no actual event or instrument asserted.")
        add(add(p,"Point"),"coordinates",f"{row['lon']},{row['lat']},0")
    point("Synthetic input source",e["truth"],"truth")
    point("Synthetic fitted source",e["fit"],"fit")
    for p in e["picks"]:
        if p["phase"]=="P":point(p["station_id"]+" — illustrative",p,"station")
    return ET.tostring(root,encoding="utf-8",xml_declaration=True)
