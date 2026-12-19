"""Regular global scalar grid; explicit metadata and transparent missing cells."""
import io,json,zipfile
import numpy as np
from PIL import Image
from kml_live import document,node
import xml.etree.ElementTree as ET

def validate_scalar(g):
    if g.get("schema")!=1 or g.get("kind") not in ("synthetic","model"):
        raise ValueError("Unknown scalar schema or kind")
    for k in ("source","variable","units"):
        if not g.get(k):raise ValueError("Missing "+k)
    if g["kind"]=="model" and not g.get("valid_time"):
        raise ValueError("Missing valid time")
    x,y=np.asarray(g["lon"],float),np.asarray(g["lat"],float)
    if x.ndim!=1 or y.ndim!=1 or min(len(x),len(y))<2:
        raise ValueError("Bad axes")
    dx,dy=np.diff(x),np.diff(y)
    if not (np.all(np.isfinite(x)) and np.all(np.isfinite(y))
            and np.all(dx>0) and np.all(dy>0)
            and np.allclose(dx,dx[0]) and np.allclose(dy,dy[0])
            and np.isclose(dx[0]*len(x),360)
            and np.isclose(x[0]-dx[0]/2,-180)
            and np.isclose(x[-1]+dx[0]/2,180)
            and y[0]-dy[0]/2>=-90-1e-8
            and y[-1]+dy[0]/2<=90+1e-8):
        raise ValueError("Expected cell-centered regular lat/lon grid")
    a=np.asarray(g["values"],dtype=float)
    if a.shape != (len(y),len(x)) or a.size>260000 or np.isinf(a).any():
        raise ValueError("Bad shape, size, or infinity")
    return x,y,a

def scalar_demo():
    lon=np.arange(-177.5,180,5.)
    lat=np.arange(-87.5,90,5.)
    X,Y=np.meshgrid(np.radians(lon),np.radians(lat))
    v=20*np.cos(Y)+5*np.sin(X)
    return {"schema":1,"kind":"synthetic","source":"Toy scalar field",
            "units":"demo units","variable":"Illustrative scalar",
            "valid_time":None,"lon":lon.tolist(),"lat":lat.tolist(),
            "values":v.tolist()}

def load_scalar(data):
    if len(data)>20_000_000:raise ValueError("File too large")
    def reject(s):raise ValueError("Nonstandard JSON "+s)
    g=json.loads(data,parse_constant=reject)
    validate_scalar(g)
    return g

def rgba(g,low,high):
    if not np.isfinite([low,high]).all() or high<=low:
        raise ValueError("Color limits must be finite and increasing")
    x,y,a=validate_scalar(g)
    mask=np.isfinite(a)
    t=np.clip(np.where(mask,(a-low)/(high-low),0),0,1)
    # Original blue-to-amber palette; transparent no-data.
    img=np.empty(a.shape+(4,),dtype=np.uint8)
    img[...,0]=(25+225*t).astype(np.uint8)
    img[...,1]=(65+120*t).astype(np.uint8)
    img[...,2]=(145-100*t).astype(np.uint8)
    img[...,3]=np.where(mask,210,0)
    return img[::-1,:,:] # north-up image rows

def scalar_kmz(g,low,high):
    x,y,a=validate_scalar(g)
    image=Image.fromarray(rgba(g,low,high),"RGBA")
    png=io.BytesIO();image.save(png,format="PNG")
    root,doc=document(g["variable"])
    o=node(doc,"GroundOverlay")
    node(o,"name",g["kind"]+" | "+g["variable"])
    node(o,"description",f"{g['source']} | {low} to {high} {g['units']} "
         f"| valid {g.get('valid_time')} | clipped linear color range")
    if g.get("valid_time"):
        stamp=node(o,"TimeStamp");node(stamp,"when",g["valid_time"])
    icon=node(o,"Icon");node(icon,"href","overlay.png")
    box=node(o,"LatLonBox")
    for k,v in (("north",y[-1]+(y[1]-y[0])/2),
                ("south",y[0]-(y[1]-y[0])/2),
                ("east",180),("west",-180)):
        node(box,k,v)
    out=io.BytesIO()
    with zipfile.ZipFile(out,"w",zipfile.ZIP_DEFLATED) as z:
        z.writestr("doc.kml",ET.tostring(root,encoding="utf-8",xml_declaration=True))
        z.writestr("overlay.png",png.getvalue())
    return out.getvalue()
