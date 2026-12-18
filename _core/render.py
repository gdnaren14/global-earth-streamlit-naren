"""Common discrete scientific colors, plot data and standalone KML/KMZ."""
from pathlib import Path
import io,json,math,zipfile,xml.etree.ElementTree as ET
from urllib.parse import urlparse
import numpy as np
from PIL import Image,ImageDraw
from .grid import FIELDS,aligned_wind,direction_from
from .store import atomic_bytes
from ..cams_catalog import SPECIES,COMPOSITION_FIELDS,description
from ..marine_catalog import FIELDS as OCEAN_CATALOG,OCEAN_FIELDS,interpretation as ocean_interpretation
from ..hydro_catalog import FIELDS as HYDRO_FIELDS
NS="http://www.opengis.net/kml/2.2";ET.register_namespace("",NS)
# Fixed engineering visualization ranges, not alert or health thresholds.
SCALES={
 "wind":(0,40,["#13244a","#235a93","#22a2ab","#f2ce62","#ed7045","#b72c5c"]),
 "temperature":(-50,50,["#3c2c83","#3572bc","#a8d6ef","#fff2b7","#e67a43","#aa2545"]),
 "wave":(0,12,["#111d49","#2367aa","#2db7c2","#e8d369","#d96d40","#991e55"]),
 "pm25":(0,150,["#09293d","#35798c","#a5bf87","#f7c662","#f07540","#8f294c"]),
 "pm10":(0,250,["#09293d","#35798c","#a5bf87","#f7c662","#f07540","#8f294c"]),
 "rainfall":(0,20,["#101f3a","#205898","#2db8b3","#ebd265","#ed7646","#9d2c6b"]),
 "clouds":(0,100,["#172a40","#466881","#8fb0ba","#e6eef4","#ffffff"]),
 "pressure":(950,1050,["#55378a","#3b8bcc","#b0e1e4","#f1d87e","#c34a45"]),
 "ocean_speed":(0,2,["#101e42","#2065a4","#23b5af","#f1d879","#e36b42"]),
}
for _key in COMPOSITION_FIELDS:
    if _key not in SCALES:
        _s=SPECIES[_key]
        SCALES[_key]=(_s.display_min,_s.display_max,["#102737","#326a89","#4eb6aa","#e5d27a","#eb8259","#923b74"])
for _key,_s in OCEAN_CATALOG.items():
    if _key not in SCALES:
        palette=["#162d55","#3475a1","#d9ece7","#dda65d","#952e47"] if _key in ("ocean_u","ocean_v","ocean_ssh") else ["#123247","#377d98","#76c3ad","#f4d57e","#c65c4f"]
        if _key=="ocean_ice":palette=["#102737","#326a89","#74b7ca","#d6edf2","#ffffff"]
        SCALES[_key]=(*_s.limits,palette)
for _key,_s in HYDRO_FIELDS.items():
    palette=["#164058","#287f96","#80c9bb","#edd571","#ce643b"] if _s.limits[0]>=0 else ["#9c4934","#e4b374","#efeee4","#79abcf","#244d82"]
    SCALES[_key]=(*_s.limits,palette)
VISIBLE=tuple(SCALES)
def _rgb(h):return [int(h[i:i+2],16) for i in (1,3,5)]
def rgba(s):
    s.validate();low,high,palette=SCALES[s.field]
    a=np.asarray(s.values,float)
    mask=np.isfinite(a)
    t=np.clip(np.where(mask,(a-low)/(high-low),0),0,1)
    colors=np.asarray([_rgb(c) for c in palette])
    rgb=np.stack([np.interp(t,np.linspace(0,1,len(colors)),colors[:,i]) for i in range(3)],axis=-1)
    pic=np.empty(a.shape+(4,),dtype=np.uint8)
    pic[:,:,:3]=np.rint(rgb).astype(np.uint8);pic[:,:,3]=np.where(mask,230,0)
    return pic[::-1,:,:].copy()

def png(a):
    b=io.BytesIO();Image.fromarray(a,"RGBA").save(b,format="PNG");return b.getvalue()

def legend(s):
    low,high,palette=SCALES[s.field]
    im=Image.new("RGBA",(455,94),(14,27,43,235));d=ImageDraw.Draw(im)
    label=FIELDS[s.field][1].replace("Near-surface","Surface")
    units=s.meta["units"].replace("µ","u").replace("³","3").replace("°","deg ")
    d.text((12,9),f"{label} ({units})",fill="white")
    rgb=np.asarray([_rgb(c) for c in palette])
    for i in range(431):
        color=tuple(int(np.interp(i/430,np.linspace(0,1,len(rgb)),rgb[:,j])) for j in range(3))
        d.line((12+i,29,12+i,49),fill=color+(255,))
    for i,t in enumerate([low,(low+high)/2,high]):
        d.text((12+int(i*195),54),f"{t:g}",fill="white")
    stamp=s.meta.get("valid_time") or "no model time"
    d.text((12,72),f"{s.meta['kind'].upper()} | {stamp}",fill="white")
    b=io.BytesIO();im.save(b,format="PNG");return b.getvalue()

def node(p,tag,value=None,attrs=None):
    e=ET.SubElement(p,"{"+NS+"}"+tag,attrs or {})
    if value is not None:e.text=str(value)
    return e
def document(name):
    root=ET.Element("{"+NS+"}kml");d=node(root,"Document");node(d,"name",name);return root,d
def xml(root):return ET.tostring(root,encoding="utf-8",xml_declaration=True)
def timestamp(p,s):
    if s.field in HYDRO_FIELDS and s.meta["period_start"]!=s.meta["period_end"]:
        span=node(p,"TimeSpan");node(span,"begin",s.meta["period_start"]);node(span,"end",s.meta["period_end"])
    elif s.meta["kind"] in ("model","observation") or s.field in HYDRO_FIELDS:
        node(node(p,"TimeStamp"),"when",s.meta["valid_time"])
def desc(s):
    return (f"{s.meta['kind'].upper()} | {s.meta['source']} | {s.meta['product']} | "
            f"run {s.meta.get('run_time')} | valid {s.meta.get('valid_time')} | retrieved {s.meta['retrieved_at']} | "
            f"{s.meta['units']} | {s.meta['grid_resolution_deg']}° display grid | "
            f"nearest-source-cell resampling | colors clipped to {SCALES[s.field][:2]} | not an official warning"
            + (" | "+HYDRO_FIELDS[s.field].note+" | period "+s.meta["period_start"]+" to "+s.meta["period_end"]+" | "+s.meta["provenance_note"] if s.field in HYDRO_FIELDS else "")
            + (" | "+description(s.field) if s.field in COMPOSITION_FIELDS else "")
            + (" | "+s.meta["attribution"] if s.meta.get("attribution") else "")
            + (" | "+ocean_interpretation(s.field)+" | native depth "+str(s.meta.get("actual_depth_m"))+" m | daily mean" if s.field in OCEAN_FIELDS and s.meta.get("time_semantics")=="daily_mean" else ""))
def arrows(doc,u,v,step=12):
    from ..vector_field import merge_components,direction_toward
    ocean=u.field=="ocean_u"
    s=merge_components(u,v,"ocean_speed" if ocean else "wind");folder=node(doc,"Folder");node(folder,"name","Sampled flow direction (schematic arrow length)")
    style=node(doc,"Style",attrs={"id":"arrow"});line=node(style,"LineStyle")
    node(line,"color","ff80ffff");node(line,"width",1.2)
    step=max(1,int(step))
    for j in range(0,len(s.lat),step):
        y=float(s.lat[j])
        if abs(y)>80:continue
        for i in range(0,len(s.lon),step):
            a,b=float(u.values[j,i]),float(v.values[j,i]);m=math.hypot(a,b)
            if not math.isfinite(m) or m<0.1:continue
            x=float(s.lon[i])
            dx=a/m*0.6/max(math.cos(math.radians(y)),0.2);dy=b/m*0.6
            ex=x+dx;ey=y+dy
            if not -180<=ex<=180:continue # no seam-spanning lines
            p=node(folder,"Placemark");node(p,"name",f"{m:.2f} m/s, {'toward' if ocean else 'from'} {float(direction_toward(a,b) if ocean else direction_from(a,b)):.0f}°")
            node(p,"styleUrl","#arrow");timestamp(p,s)
            ls=node(p,"LineString");node(ls,"tessellate",1);node(ls,"coordinates",f"{x},{y},0 {ex},{ey},0")
            # Small arrowhead, approximate geodetic glyph only.
            for sign in (-1,1):
                ang=math.atan2(dy,dx)+sign*0.48
                hx=ex-0.23*math.cos(ang);hy=ey-0.23*math.sin(ang)
                if not(-180<=hx<=180 and -90<=hy<=90):continue
                q=node(folder,"Placemark");node(q,"styleUrl","#arrow");timestamp(q,s)
                l=node(q,"LineString");node(l,"coordinates",f"{ex},{ey},0 {hx},{hy},0")

def kmz_bytes(s,u=None,v=None):
    if s.field not in VISIBLE:raise ValueError("Layer not renderable")
    img=rgba(s);root,doc=document(FIELDS[s.field][1]+" | "+s.meta["kind"])
    node(doc,"description",desc(s))
    # Split into western/eastern hemispheres rather than an ambiguous whole-world box.
    half=len(s.lon)//2
    assets={}
    for label,left,right,west,east in [("west",0,half,-180,0),("east",half,len(s.lon),0,180)]:
        image=f"{label}.png";assets[image]=png(img[:,left:right,:])
        o=node(doc,"GroundOverlay");node(o,"name",label+" | "+FIELDS[s.field][1]);node(o,"description",desc(s));timestamp(o,s)
        node(node(o,"Icon"),"href",image)
        box=node(o,"LatLonBox")
        for k,val in [("north",90),("south",-90),("east",east),("west",west)]:node(box,k,val)
    so=node(doc,"ScreenOverlay");node(so,"name","Scientific legend");node(node(so,"Icon"),"href","legend.png")
    node(so,"overlayXY",attrs={"x":"0","y":"0","xunits":"fraction","yunits":"fraction"})
    node(so,"screenXY",attrs={"x":"15","y":"15","xunits":"pixels","yunits":"pixels"})
    node(so,"size",attrs={"x":"455","y":"94","xunits":"pixels","yunits":"pixels"})
    assets["legend.png"]=legend(s)
    if s.field in ("wind","ocean_speed") and u is not None and v is not None:
        from ..vector_field import merge_components
        reconstructed=merge_components(u,v,s.field)
        if reconstructed.meta.get("valid_time")!=s.meta.get("valid_time") or not np.allclose(reconstructed.values,s.values,equal_nan=True):
            raise ValueError("Vector speed does not match supplied components")
        arrows(doc,u,v,step=max(1,round(12/s.meta["grid_resolution_deg"])))
    b=io.BytesIO()
    with zipfile.ZipFile(b,"w",zipfile.ZIP_DEFLATED) as z:
        z.writestr("doc.kml",xml(root))
        for k,val in assets.items():z.writestr(k,val)
    return b.getvalue()

def network_link(url,interval=1800):
    p=urlparse(url)
    if p.scheme!="https" or not p.netloc or p.username or p.password or not p.path.lower().endswith((".kmz",".kml")):
        raise ValueError("Enter public HTTPS .kmz or .kml URL")
    if interval<300:raise ValueError("Refresh must be at least 300 seconds")
    root,d=document("Global Earth Twin published snapshot");n=node(d,"NetworkLink")
    node(n,"name","Validated remote snapshot");l=node(n,"Link");node(l,"href",url)
    node(l,"refreshMode","onInterval");node(l,"refreshInterval",int(interval))
    return xml(root)

def coastline():
    p=Path(__file__).parent/"assets/coastline.geojson"
    if not p.exists():return []
    r=[]
    for f in json.loads(p.read_text())["features"]:
        g=f["geometry"]
        r.extend([g["coordinates"]] if g["type"]=="LineString" else g["coordinates"] if g["type"]=="MultiLineString" else [])
    return r
