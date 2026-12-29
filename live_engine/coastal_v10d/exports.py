"""Portable KML 2.2 and KMZ exporters. No external WebGL dependency."""
import io
from zipfile import ZipFile,ZIP_DEFLATED
from xml.etree.ElementTree import Element,SubElement,tostring,register_namespace
import numpy as np
from PIL import Image
from matplotlib import colormaps
from matplotlib.colors import Colormap
NS="http://www.opengis.net/kml/2.2";register_namespace("",NS)
def sub(p,name,t=None,**attrs):
    a=SubElement(p,"{"+NS+"}"+name,attrs)
    if t is not None:a.text=str(t)
    return a
def start(title,source):
    root=Element("{"+NS+"}kml");d=sub(root,"Document");sub(d,"name",title);sub(d,"description",source);return root,d
def pack(root,files=None):
    f=io.BytesIO()
    with ZipFile(f,"w",ZIP_DEFLATED) as z:
        z.writestr("doc.kml",tostring(root,encoding="utf-8",xml_declaration=True))
        for k,v in (files or {}).items():z.writestr(k,v)
    return f.getvalue()
def image_kmz(raw,bounds,title,source):
    w,e,s,n=bounds
    if not (-180<=w<e<=180 and -90<=s<n<=90):raise ValueError("Invalid bounds")
    root,d=start(title,source);g=sub(d,"GroundOverlay");sub(g,"name",title);sub(g,"description",source);sub(sub(g,"Icon"),"href","overlay.png");b=sub(g,"LatLonBox")
    for k,v in (("north",n),("south",s),("east",e),("west",w)):sub(b,k,v)
    im=Image.open(io.BytesIO(raw));im.verify()
    return pack(root,{"overlay.png":raw})
def raster_png(values,cmap="viridis",lo=None,hi=None):
    a=np.asarray(values,float);valid=np.isfinite(a)
    if a.ndim!=2 or not valid.any():raise ValueError("No finite raster cells")
    lo=float(np.nanmin(a)) if lo is None else lo
    hi=float(np.nanmax(a)) if hi is None else hi
    if hi<lo:raise ValueError("Invalid color scale")
    z=np.zeros(a.shape);z[valid]=np.clip((a[valid]-lo)/(hi-lo if hi>lo else 1),0,1)
    rgba=(cmap if isinstance(cmap,Colormap) else colormaps[cmap])(z,bytes=True);rgba[...,3]=np.where(valid,215,0)
    f=io.BytesIO();Image.fromarray(np.flipud(rgba)).save(f,"PNG");return f.getvalue()
def grid_kmz(g,values,title,source,cmap="viridis",lo=None,hi=None):
    return image_kmz(raster_png(values,cmap,lo,hi),g.bounds,title,source)
def network_kmz(df,title,source):
    root,d=start(title,source);sty=sub(d,"Style",id="flow");ls=sub(sty,"LineStyle");sub(ls,"color","ffffbb22");sub(ls,"width",2)
    for r in df.itertuples():
        p=sub(d,"Placemark");sub(p,"name",f"{r.upstream_km2:.1f} km² upstream");sub(p,"styleUrl","#flow");l=sub(p,"LineString");sub(l,"tessellate",1);sub(l,"coordinates",f"{r.longitude},{r.latitude},0 {r.to_longitude},{r.to_latitude},0")
    return pack(root)
def points_kmz(rows,title,source,value,label="site",time=None):
    root,d=start(title,source)
    for r in rows:
        y,x=float(r["latitude"]),float(r["longitude"])
        if not np.isfinite([y,x]).all() or abs(y)>90 or abs(x)>180:raise ValueError("Invalid point")
        p=sub(d,"Placemark");sub(p,"name",str(r[label])+": "+str(r[value]));sub(p,"description",source+" | "+"; ".join(f"{k}: {r[k]}" for k in ("granule_id","vertical_reference","quality_flag","source","area_km2","discharge_m3s") if k in r))
        if time:sub(sub(p,"TimeStamp"),"when",str(r[time]))
        sub(sub(p,"Point"),"coordinates",f"{x},{y},0")
    return pack(root)
