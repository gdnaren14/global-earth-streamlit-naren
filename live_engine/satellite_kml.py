"""KMZ with embedded east/west hemispheres, exact requested date and provenance."""
import io, zipfile
import xml.etree.ElementTree as E
from PIL import Image
from .satellite_store import validate
from ._core.store import atomic_bytes
NS="http://www.opengis.net/kml/2.2"
E.register_namespace("",NS)
def node(parent,name,value=None):
    n=E.SubElement(parent,"{"+NS+"}"+name)
    if value is not None:n.text=str(value)
    return n
def kmz(raw,meta,opacity=85):
    validate(raw,meta)
    if not 0<=opacity<=100:raise ValueError("Opacity out of range")
    root=E.Element("{"+NS+"}kml");doc=node(root,"Document")
    prefix="SYNTHETIC — " if meta["kind"]=="synthetic_fixture" else ""
    node(doc,"name",prefix+meta["title"]+" "+meta["requested_time"])
    provider=meta["provider"]+(" (NASA ESDIS)" if meta["kind"]=="provider_browse" else "")
    desc=f"{provider} | {meta['kind']} | requested {meta['requested_time']} | {meta['time_status']} | {meta['limitation']} | {meta['url']} | SHA256 {meta['raster_sha256']}"
    node(doc,"description",desc)
    img=Image.open(io.BytesIO(raw)).convert("RGBA"); w,h=img.size
    buffer=io.BytesIO()
    with zipfile.ZipFile(buffer,"w",zipfile.ZIP_DEFLATED) as archive:
        for name,west,east,x1,x2 in [("west",-180,0,0,w//2),("east",0,180,w//2,w)]:
            ov=node(doc,"GroundOverlay");node(ov,"name",prefix+name)
            node(ov,"description",desc);node(ov,"color",f"{round(opacity*255/100):02x}ffffff")
            # No artificial temporal validity interval; timestamp is requested image date.
            icon=node(ov,"Icon");node(icon,"href",f"images/{name}.png")
            box=node(ov,"LatLonBox")
            for k,v in [("north",90),("south",-90),("east",east),("west",west)]:node(box,k,v)
            png=io.BytesIO();img.crop((x1,0,x2,h)).save(png,format="PNG")
            archive.writestr(f"images/{name}.png",png.getvalue())
        archive.writestr("doc.kml",E.tostring(root,encoding="utf-8",xml_declaration=True))
        archive.writestr("metadata.json",__import__("json").dumps(meta,indent=2))
    return buffer.getvalue()
def network_links(base,keys,minutes=60):
    from urllib.parse import urlparse
    parsed=urlparse(base)
    if parsed.scheme!="https" or not parsed.netloc or parsed.query or parsed.fragment:
        raise ValueError("Use HTTPS base URL without query/fragment")
    from .satellite_catalog import PRODUCTS
    if type(minutes)!=int or minutes<15:raise ValueError("Refresh at least 15 minutes apart")
    root=E.Element("{"+NS+"}kml");doc=node(root,"Document")
    node(doc,"name","Satellite imagery network links — published KMZ")
    for key in keys:
        product=PRODUCTS[key];link=node(doc,"NetworkLink");node(link,"name",product.title);node(link,"visibility",0)
        href=node(link,"Link");node(href,"href",base.rstrip("/")+"/"+key+".kmz")
        node(href,"refreshMode","onInterval");node(href,"refreshInterval",minutes*60)
    return E.tostring(root,encoding="utf-8",xml_declaration=True)
