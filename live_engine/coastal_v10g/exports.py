"""Portable KML/KMZ placemarks and vectors, with explicit provenance."""
import io, math, zipfile
from xml.etree import ElementTree as ET
from datetime import datetime
K="http://www.opengis.net/kml/2.2"
ET.register_namespace("",K)
def node(p,name,text=None):
    e=ET.SubElement(p,"{"+K+"}"+name)
    if text is not None:e.text=str(text)
    return e
def build(name,description,rows,value,unit,vector=False,scale_deg=1.0):
    rows=list(rows)
    vals=[float(r[value]) for r in rows if math.isfinite(float(r[value]))]
    lo,hi=(min(vals),max(vals)) if vals else (0,1)
    def color(v):
        t=max(0.,min(1.,(v-lo)/(hi-lo))) if hi>lo else .5
        red=round(33+208*t);green=round(115-27*t);blue=round(185-142*t)
        return f"ff{blue:02x}{green:02x}{red:02x}"
    root=ET.Element("{"+K+"}kml");doc=node(root,"Document");node(doc,"name",name);node(doc,"description",description)
    for r in rows:
        a,b,v=float(r["lat"]),float(r["lon"]),float(r[value])
        if not all(map(math.isfinite,(a,b,v))) or not -90<=a<=90 or not -180<=b<=180:continue
        pm=node(doc,"Placemark");node(pm,"name",f"{r.get('site','Grid sample')}: {v:.3g} {unit}")
        node(pm,"description",f"{description}\nTime: {r.get('time','not supplied')}\nLat {a:.4f}, Lon {b:.4f}\n{value}: {v:.4g} {unit}")
        if r.get("time") and str(r["time"])[:4].isdigit():
            t=str(r["time"]); t=t if "T" not in t or t.endswith("Z") or "+" in t else t+"Z"
            node(node(pm,"TimeStamp"),"when",t)
        style=node(pm,"Style")
        lc=node(style,"LineStyle");node(lc,"color",color(v));node(lc,"width","2")
        if vector:
            u,w=float(r["u"]),float(r["v"])
            # Angular display scale only; not trajectory or displacement forecast.
            scale=scale_deg; x=b+u*scale/max(.1,math.cos(math.radians(a)));y=a+w*scale
            x=(x+180)%360-180;y=max(-90,min(90,y))
            if abs(x-b)>180:
                doc.remove(pm);continue
            g=node(pm,"MultiGeometry")
            ls=node(g,"LineString");node(ls,"tessellate","1");node(ls,"coordinates",f"{b},{a},0 {x},{y},0")
            dx,dy=x-b,y-a
            if math.hypot(dx,dy)>1e-8:
                for sign in (-1,1):
                    hx=x-.3*dx+sign*.16*dy;hy=y-.3*dy-sign*.16*dx
                    if -180<=hx<=180 and -90<=hy<=90:
                        ln=node(g,"LineString");node(ln,"tessellate","1");node(ln,"coordinates",f"{x},{y},0 {hx},{hy},0")
        else:
            # Compact per-placemark styling; native GE icon. SST/other values shown in label.
            isty=node(style,"IconStyle");node(isty,"color",color(v));node(isty,"scale","0.45")
            lab=node(style,"LabelStyle");node(lab,"scale","0.55")
            node(node(pm,"Point"),"coordinates",f"{b},{a},0")
    if not doc.findall("{"+K+"}Placemark"):raise ValueError("No finite exportable values")
    xml=ET.tostring(root,encoding="utf-8",xml_declaration=True);out=io.BytesIO()
    with zipfile.ZipFile(out,"w",zipfile.ZIP_DEFLATED) as z:z.writestr("doc.kml",xml)
    return out.getvalue()
