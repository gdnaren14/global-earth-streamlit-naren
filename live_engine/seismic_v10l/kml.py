"""Public terrain overlay and historical catalogue KML only."""
import io,zipfile,xml.etree.ElementTree as ET
import numpy as np
from PIL import Image
from matplotlib import colormaps
from .terrain import load_terrain,edges,norm_for
from .research import events,depth_rows
NS="http://www.opengis.net/kml/2.2"
ET.register_namespace("",NS)
def elem(parent,tag,text=None):
    e=ET.SubElement(parent,f"{{{NS}}}{tag}")
    if text is not None:e.text=str(text)
    return e
def document(name,description):
    root=ET.Element(f"{{{NS}}}kml");doc=elem(root,"Document");elem(doc,"name",name);elem(doc,"description",description)
    return root,doc
def xml(root):return ET.tostring(root,encoding="utf-8",xml_declaration=True)
def terrain_kmz():
    lat,lon,z,meta=load_terrain();west,east,south,north=edges(lat,lon)
    root,doc=document("NOAA ETOPO 2022 Western Ghats","Sampled 0.05 degree terrain model; source "+meta["citation"]+"; not for navigation or geological fault interpretation.")
    overlay=elem(doc,"GroundOverlay");elem(overlay,"name","Elevation and bathymetry");elem(overlay,"color","dfffffff");icon=elem(overlay,"Icon");elem(icon,"href","terrain_overlay.png")
    box=elem(overlay,"LatLonBox")
    for k,v in [("north",north),("south",south),("east",east),("west",west)]:elem(box,k,f"{v:.8f}")
    rgba=colormaps["terrain"](norm_for(z)(z),bytes=True);buf=io.BytesIO();Image.fromarray(np.flipud(rgba)).save(buf,format="PNG")
    result=io.BytesIO()
    with zipfile.ZipFile(result,"w",zipfile.ZIP_DEFLATED) as f:
        f.writestr("doc.kml",xml(root));f.writestr("terrain_overlay.png",buf.getvalue())
    return result.getvalue()
def depths_kml():
    meta,rows=events();root,doc=document("USGS regional historical earthquake locations","2015–2025 selected regional archive. Reported depths only, surface placemarks; not an earthquake risk map. Source "+meta["source_url"])
    for r in depth_rows(rows):
        p=elem(doc,"Placemark");elem(p,"name",f'{r["mag_type"]} {r["mag"]}: {r["place"]}')
        elem(p,"description",f'{r["time_utc"]} | Reported depth: {r["depth_km"]} km | {r["status"]} | {r["url"]}')
        pt=elem(p,"Point");elem(pt,"altitudeMode","clampToGround");elem(pt,"coordinates",f'{r["lon"]},{r["lat"]},0')
    return xml(root)
