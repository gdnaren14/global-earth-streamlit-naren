"""KML with accurate time labels, town markers, catalogue provenance."""
from xml.etree.ElementTree import Element,SubElement,tostring,register_namespace
from .core import TOWNS
NS="http://www.opengis.net/kml/2.2"
register_namespace("",NS)
def add(p,k,t=None):
    e=SubElement(p,"{"+NS+"}"+k)
    if t is not None: e.text=str(t)
    return e

def make_kml(events=(),lines=(),cells=(),description="No catalogue observations included.",title="Karnataka seismic monitoring"):
    root=Element("{"+NS+"}kml")
    doc=add(root,"Document")
    add(doc,"name",title);add(doc,"description",description)
    for name,(lat,lon) in TOWNS.items():
        p=add(doc,"Placemark");add(p,"name",name)
        add(p,"description","Approximate town centre; not a seismic station.")
        add(add(p,"Point"),"coordinates",f"{lon},{lat},0")
    for e in events:
        p=add(doc,"Placemark")
        add(p,"name",f"{e['mag_type']} {e['mag']} | {e['place']}")
        add(p,"description",f"Source: {e['source']} | UTC: {e['time_utc']} | Depth: {e['depth_km']} km | ID: {e['id']} | {e['status']} | {e['url']}")
        add(add(p,"TimeStamp"),"when",e["time_utc"])
        add(add(p,"Point"),"coordinates",f"{e['lon']},{e['lat']},0")
    for name,coords in lines:
        p=add(doc,"Placemark");add(p,"name",name)
        line=add(p,"LineString");add(line,"tessellate","1")
        add(line,"coordinates"," ".join(f"{x},{y},0" for x,y in coords))
    for c in cells:
        x,y,s=c["west"],c["south"],c["step"]
        p=add(doc,"Placemark")
        add(p,"name",f"{c['count']} events / {c['per_million_km2']:.1f} per million km²")
        style=add(p,"Style");poly=add(style,"PolyStyle");add(poly,"color","7740aaff")
        ring=add(add(add(add(p,"Polygon"),"outerBoundaryIs"),"LinearRing"),"coordinates")
        ring.text=" ".join(f"{a},{b},0" for a,b in [(x,y),(x+s,y),(x+s,y+s),(x,y+s),(x,y)])
    return tostring(root,encoding="utf-8",xml_declaration=True)
