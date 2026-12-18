"""Google Earth KML/KMZ ground and animated altitude paths."""
import io, json, zipfile
from xml.etree import ElementTree as E
K="http://www.opengis.net/kml/2.2"
GX="http://www.google.com/kml/ext/2.2"
E.register_namespace("",K);E.register_namespace("gx",GX)

def tag(parent,key,text=None,ns=K):
    e=E.SubElement(parent,f"{{{ns}}}{key}")
    if text is not None:e.text=str(text)
    return e

def kml(result):
    from .satellite_live_orbit import segments
    root=E.Element(f"{{{K}}}kml");doc=tag(root,"Document")
    tag(doc,"name",result["name"]+" — SGP4 predicted orbit")
    tag(doc,"description",f"{result['kind']} | epoch {result['epoch']} | {result['source']} | {result['method']} | KML absolute height uses sea-level convention; WGS84 ellipsoid height approximated as absolute height.")
    ground=tag(doc,"Folder");tag(ground,"name","Predicted ground track")
    for points in segments(result["points"]):
        if len(points)<2:continue
        p=tag(ground,"Placemark");tag(p,"name",points[0]["utc"]);g=tag(p,"LineString");tag(g,"tessellate",1);tag(g,"altitudeMode","clampToGround")
        tag(g,"coordinates"," ".join(f"{x['lon']:.8f},{x['lat']:.8f},0" for x in points))
    orb=tag(doc,"Placemark");tag(orb,"name","Animated predicted satellite altitude")
    track=tag(orb,"Track",ns=GX);tag(track,"altitudeMode","absolute")
    for p in result["points"]:tag(track,"when",p["utc"])
    for p in result["points"]:tag(track,"coord",f"{p['lon']:.8f} {p['lat']:.8f} {p['alt_km']*1000:.3f}",GX)
    return E.tostring(root,encoding="utf-8",xml_declaration=True)

def kmz(result):
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,"w",zipfile.ZIP_DEFLATED) as z:
        z.writestr("doc.kml",kml(result));z.writestr("metadata.json",json.dumps({k:v for k,v in result.items() if k!="points"},indent=2,allow_nan=False))
    return buf.getvalue()

def network_link(url, name="Hosted orbit KMZ"):
    from urllib.parse import urlsplit
    parts=urlsplit(url)
    if parts.scheme!="https" or not parts.hostname or parts.username or parts.password or parts.query or parts.fragment or not parts.path.lower().endswith(".kmz"):
        raise ValueError("Use a trusted publicly accessible HTTPS URL ending in .kmz; no credentials, query or fragment")
    root=E.Element(f"{{{K}}}kml");doc=tag(root,"Document");tag(doc,"name",name)
    link=tag(doc,"NetworkLink");tag(link,"name",name)
    ref=tag(link,"Link");tag(ref,"href",url);tag(ref,"refreshMode","onInterval");tag(ref,"refreshInterval",7200)
    return E.tostring(root,encoding="utf-8",xml_declaration=True)
