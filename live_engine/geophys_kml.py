"""KML/KMZ export for points, polylines, gridded fields and nonspatial series."""
import io,zipfile,json,math,xml.etree.ElementTree as ET
from datetime import datetime
import numpy as np
from PIL import Image,ImageDraw
from .geophys_models import split_line
from .geophys_render import map_rgba,legend_png,line_png

NS="http://www.opengis.net/kml/2.2"
ET.register_namespace("",NS)
def add(parent,tag,text=None,**attrs):
    e=ET.SubElement(parent,"{"+NS+"}"+tag,attrs)
    if text is not None:e.text=str(text)
    return e
def doc(title,meta):
    root=ET.Element("{"+NS+"}kml");d=add(root,"Document");add(d,"name",title)
    add(d,"description",json.dumps(meta,ensure_ascii=False,indent=2,allow_nan=False))
    return root,d
def png(img):
    buf=io.BytesIO();img.save(buf,format="PNG");return buf.getvalue()
def archive(root,meta,files):
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,"w",zipfile.ZIP_DEFLATED) as z:
        z.writestr("doc.kml",ET.tostring(root,encoding="utf-8",xml_declaration=True))
        z.writestr("metadata.json",json.dumps(meta,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False))
        for filename,raw in files.items():z.writestr(filename,raw)
    return buf.getvalue()

def screen(d,label,filename,x=.02,y=.98):
    s=add(d,"ScreenOverlay");add(s,"name",label);icon=add(s,"Icon");add(icon,"href",filename)
    add(s,"overlayXY",x="0",y="1",xunits="fraction",yunits="fraction")
    add(s,"screenXY",x=str(x),y=str(y),xunits="fraction",yunits="fraction")
    add(s,"size",x="0",y="0",xunits="pixels",yunits="pixels")
def grid_kmz(title,g,meta,scale,style="thermal"):
    im=map_rgba(g,scale,style);w,h=im.size
    meta={**meta,"unit":g.unit,"scale":list(map(float,scale)),"rendering":"Nearest native sample; missing cells transparent; raster WGS84 bounds"}
    root,d=doc(title,meta);files={}
    for label,x0,x1,west,east in [("west",0,w//2,-180,0),("east",w//2,w,0,180)]:
        name=label+".png";files[name]=png(im.crop((x0,0,x1,h)))
        o=add(d,"GroundOverlay");add(o,"name",title+" — "+label);add(o,"color","ccffffff")
        add(add(o,"Icon"),"href",name)
        box=add(o,"LatLonBox")
        for k,v in [("north",90),("south",-90),("east",east),("west",west)]:add(box,k,v)
    files["legend.png"]=png(legend_png(title,g.unit,scale,style));screen(d,"Colour scale","legend.png")
    return archive(root,meta,files)

def icon_image(color):
    im=Image.new("RGBA",(32,32));draw=ImageDraw.Draw(im);draw.ellipse((4,4,28,28),fill=color,outline="white",width=2);return png(im)
def point_kmz(title,rows,meta,kind):
    root,d=doc(title,meta);files={}
    colors={"small":"#5fc4ea","moderate":"#f6c45a","large":"#ee615b","unknown":"#9ca8b8","volcano":"#f1a248","station":"#6fd5a5"}
    for k,c in colors.items():
        filename=k+".png";files[filename]=icon_image(c)
        s=add(d,"Style",id=k);sty=add(s,"IconStyle");add(sty,"scale",{"small":.65,"moderate":.85,"large":1.2}.get(k,.85));add(add(sty,"Icon"),"href",filename)
        add(add(s,"LabelStyle"),"scale",0)
    for r in rows:
        if kind=="earthquakes":
            m=r["magnitude"];name=f"M {m:g} — {r['place']}" if m is not None else "Magnitude unavailable — "+r["place"]
            key="unknown" if m is None else "small" if m<4 else "moderate" if m<6 else "large"
        else:name=r["name"];key="volcano" if kind=="volcanoes" else "station"
        p=add(d,"Placemark");add(p,"name",name);add(p,"styleUrl","#"+key)
        add(p,"description",json.dumps(r,ensure_ascii=False,indent=2,allow_nan=False))
        if kind=="earthquakes":add(add(p,"TimeStamp"),"when",r["time"])
        q=add(p,"Point");add(q,"altitudeMode","clampToGround");add(q,"coordinates",f"{r['lon']},{r['lat']},0")
    return archive(root,meta,files)

def lines_kmz(title,rows,meta):
    root,d=doc(title,meta);s=add(d,"Style",id="line");ls=add(s,"LineStyle");add(ls,"color","ff35d0ff");add(ls,"width",2)
    for r in rows:
        for part in split_line(r["points"]):
            p=add(d,"Placemark");add(p,"name",r.get("name",title));add(p,"styleUrl","#line")
            add(p,"description",str(r.get("type","")))
            g=add(p,"LineString");add(g,"tessellate",1);add(g,"altitudeMode","clampToGround")
            add(g,"coordinates"," ".join(f"{x:.7f},{y:.7f},0" for x,y in part))
    return archive(root,meta,{})

def chart_kmz(title,im,meta):
    meta={**meta,"rendering":"Non-geographic chart drawn as ScreenOverlay; no geographic placement of series."}
    root,d=doc(title,meta);screen(d,title,"chart.png")
    return archive(root,meta,{"chart.png":png(im)})

def network_links(base_url,keys,interval=900):
    from urllib.parse import urlsplit
    p=urlsplit(base_url)
    if p.scheme!="https" or not p.netloc or p.username or p.password or p.query or p.fragment or interval<60:
        raise ValueError("Require trusted HTTPS base URL and interval >=60 seconds")
    root,d=doc("Geophysical network links",{"note":"Requires a deployed static host. Archive timestamps may be stale."})
    for key in keys:
        if not key.replace("_","").isalnum():raise ValueError("Invalid export key")
        n=add(d,"NetworkLink");add(n,"name",key);add(n,"visibility",0)
        l=add(n,"Link");add(l,"href",base_url.rstrip("/")+"/"+key+".kmz");add(l,"refreshMode","onInterval");add(l,"refreshInterval",interval)
    return ET.tostring(root,encoding="utf-8",xml_declaration=True)

def series_xy(rows,field):
    def dt(t):return datetime.fromisoformat(t.replace("Z","+00:00"))
    start=dt(rows[0]["time"])
    x=np.array([(dt(r["time"])-start).total_seconds()/3600 for r in rows]);y=np.array([r.get(field) if r.get(field) is not None else np.nan for r in rows],float)
    return x,y

SERIES_FIELDS={
"kp":{"Kp":("Planetary Kp","index",3)},
"wind":{"proton_speed":("Proton speed","km/s",1/60),"proton_density":("Proton density","cm⁻³",1/60),"proton_temperature":("Proton temperature","K",1/60)},
"mag":{"bt":("Interplanetary total field","nT",1/60),"bz_gsm":("IMF Bz (GSM)","nT",1/60)},
}
def series_image(key,rows,field):
    title,unit,cadence=SERIES_FIELDS[key][field]
    x,y=series_xy(rows,field)
    return line_png(title,x,y,"Hours since first UTC sample",unit,rows[0]["time"]+" to "+rows[-1]["time"],gap=cadence*2.1)
