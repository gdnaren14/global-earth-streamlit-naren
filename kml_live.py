"""Safe KML generation using XML escaping."""
import xml.etree.ElementTree as ET
from urllib.parse import urlsplit
NS="http://www.opengis.net/kml/2.2"
ET.register_namespace("",NS)
def node(parent, name, value=None):
    e=ET.SubElement(parent, "{"+NS+"}"+name)
    if value is not None: e.text=str(value)
    return e

def document(title):
    root=ET.Element("{"+NS+"}kml")
    doc=node(root,"Document")
    node(doc,"name",title)
    return root,doc

def points_kml(samples, source, valid_time=None):
    root,doc=document("Earth digital twin samples")
    for s in samples:
        lat,lon=float(s["lat"]),float(s["lon"])
        if not(-90<=lat<=90 and -180<=lon<=180):
            raise ValueError("Coordinate out of bounds")
        p=node(doc,"Placemark")
        node(p,"name",s.get("name","Grid sample"))
        node(p,"description",source+" | "+str(s.get("description",s)))
        if valid_time:
            stamp=node(p,"TimeStamp")
            node(stamp,"when",valid_time)
        pt=node(p,"Point")
        node(pt,"coordinates",f"{lon:.6f},{lat:.6f},0")
    return ET.tostring(root,encoding="utf-8",xml_declaration=True)

def network_link(url, seconds=1800):
    p=urlsplit(url)
    if p.scheme!="https" or not p.netloc or p.username or p.password:
        raise ValueError("Use a public HTTPS file URL")
    if seconds<300:
        raise ValueError("Refresh interval too short for this demo")
    root,doc=document("Published Earth snapshot")
    link=node(doc,"NetworkLink")
    node(link,"name","Latest validated snapshot")
    target=node(link,"Link")
    node(target,"href",url)
    node(target,"refreshMode","onInterval")
    node(target,"refreshInterval",seconds)
    return ET.tostring(root,encoding="utf-8",xml_declaration=True)
