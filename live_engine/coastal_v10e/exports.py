"""Standalone Google Earth KML/KMZ exports for point samples and reference arrows."""
import io,math
from zipfile import ZipFile,ZIP_DEFLATED
from xml.etree.ElementTree import Element,SubElement,tostring,register_namespace
import numpy as np
NS="http://www.opengis.net/kml/2.2";register_namespace("",NS)
def sub(el,k,text=None,**attrs):
    e=SubElement(el,"{"+NS+"}"+k,attrs)
    if text is not None:e.text=str(text)
    return e
def start(title,note):
    root=Element("{"+NS+"}kml");doc=sub(root,"Document");sub(doc,"name",title);sub(doc,"description",note)
    return root,doc
def pack(root):
    f=io.BytesIO()
    with ZipFile(f,"w",ZIP_DEFLATED) as z:z.writestr("doc.kml",tostring(root,encoding="utf-8",xml_declaration=True))
    return f.getvalue()
def points(d,title,note,value,units="",limit=2000):
    if len(d)>limit:raise ValueError("Reduce exported rows to 2000 points")
    root,doc=start(title,note)
    for i,r in enumerate(d.to_dict("records")):
        y,x=float(r["latitude"]),float(r["longitude"])
        if not np.isfinite([x,y]).all() or abs(y)>90 or abs(x)>180:raise ValueError("Invalid coordinates")
        z=float(r[value])
        if not math.isfinite(z):continue
        p=sub(doc,"Placemark");sub(p,"name",f"{r.get('site',i)}: {z:.2f} {units}")
        desc=note+" | value="+str(z)+" "+units
        if "time_utc" in r:
            t=r["time_utc"]
            # Used only on actual UTC hourly records (not seasonal totals).
            import pandas as pd
            t=pd.Timestamp(t)
            if t.tzinfo is None:t=t.tz_localize("UTC")
            sub(sub(p,"TimeStamp"),"when",t.isoformat().replace("+00:00","Z"))
            desc+=" | valid UTC "+str(t)
        sub(p,"description",desc);sub(sub(p,"Point"),"coordinates",f"{x:.6f},{y:.6f},0")
    return pack(root)
def vectors(d,title,note,scale=100.):
    if not math.isfinite(scale) or scale<=0:raise ValueError("Invalid vector scale")
    root,doc=start(title,note+" | arrow length visual scale: 1 degree per "+str(scale)+" kg m-1 s-1, capped at 2 degrees; not displacement")
    style=sub(doc,"Style",id="vec");line=sub(style,"LineStyle");sub(line,"color","ff00aaff");sub(line,"width","3")
    for r in d.to_dict("records"):
        x,y,u,v=[float(r[k]) for k in ("longitude","latitude","partial_east_kg_m_s","partial_north_kg_m_s")]
        if not np.isfinite([x,y,u,v]).all():continue
        if abs(x)>180 or abs(y)>90:raise ValueError("Invalid vector coordinates")
        m=math.hypot(u,v);length=min(2.,m/scale)
        if m==0:continue
        dx=length*u/m/max(.2,math.cos(math.radians(y)));dy=length*v/m
        end=(x+dx,y+dy)
        if abs(end[0])>180 or abs(end[1])>90:continue
        p=sub(doc,"Placemark");sub(p,"name",f"{r['site']}: {m:.1f} kg m⁻¹ s⁻¹");sub(p,"description",note+f" | east={u:.3f}, north={v:.3f} kg/m/s | valid {r['time_utc']}")
        sub(p,"styleUrl","#vec");g=sub(p,"MultiGeometry")
        # Arrowhead wings are a fixed proportion of the rendered vector length.
        n=math.hypot(dx,dy);hx,hy=dx/n,dy/n
        wing=.25*n
        a=(end[0]-wing*(hx+.6*hy),end[1]-wing*(hy-.6*hx))
        b=(end[0]-wing*(hx-.6*hy),end[1]-wing*(hy+.6*hx))
        for q,z in (((x,y),end),(end,a),(end,b)):
            if abs(z[0])>180 or abs(z[1])>90:continue
            l=sub(g,"LineString");sub(l,"tessellate","1");sub(l,"coordinates",f"{q[0]},{q[1]},0 {z[0]},{z[1]},0")
    return pack(root)
def atlas(names,note):
    root,doc=start("COASTAL-V1.0E research atlas",note)
    for n in names:
        a=sub(doc,"NetworkLink");sub(a,"name",n);sub(sub(a,"Link"),"href",n)
    return tostring(root,encoding="utf-8",xml_declaration=True)
