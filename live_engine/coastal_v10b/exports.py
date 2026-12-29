"""KMZ images preserve geographic extent; timed points retain valid time."""
from xml.etree.ElementTree import Element,tostring
from zipfile import ZipFile,ZIP_DEFLATED
from io import BytesIO
from live_engine.coastal_v10a.kml import NS,sub,kml,kmz
from .engine import bbox
def overlay(image,extent,title,detail,day=None,legend=None):
    w,s,e,n=bbox(extent)
    root=Element("{"+NS+"}kml"); d=sub(root,"Document");sub(d,"name",title)
    o=sub(d,"GroundOverlay");sub(o,"name",title);sub(o,"description",detail)
    if day:sub(sub(o,"TimeStamp"),"when",day)
    sub(sub(o,"Icon"),"href","overlay.png")
    b=sub(o,"LatLonBox")
    for k,v in [("north",n),("south",s),("east",e),("west",w)]:sub(b,k,v)
    if legend:
        sc=sub(d,"ScreenOverlay");sub(sc,"name","Provider legend");sub(sub(sc,"Icon"),"href","legend.png")
        sub(sc,"overlayXY",x="0",y="0",xunits="fraction",yunits="fraction")
        sub(sc,"screenXY",x="12",y="12",xunits="pixels",yunits="pixels")
        sub(sc,"size",x="0",y="0",xunits="pixels",yunits="pixels")
    z=BytesIO()
    with ZipFile(z,"w",ZIP_DEFLATED) as a:
        a.writestr("doc.kml",tostring(root,encoding="utf-8",xml_declaration=True));a.writestr("overlay.png",image)
        if legend:a.writestr("legend.png",legend)
    return z.getvalue()
def polygon_kmz(features,title,source):
    root=Element("{"+NS+"}kml"); doc=sub(root,"Document");sub(doc,"name",title);sub(doc,"description",source)
    st=sub(doc,"Style",id="area");sub(sub(st,"PolyStyle"),"color","4459b9e8");sub(sub(st,"LineStyle"),"color","ffb87938")
    for props,g in features:
        p=sub(doc,"Placemark");sub(p,"name",str(props.get("shapeName") or props.get("HYBAS_ID") or props.get("name") or "Area"));sub(p,"styleUrl","#area");sub(p,"description",str(props))
        multi=sub(p,"MultiGeometry")
        for poly in [g] if g.geom_type=="Polygon" else g.geoms:
            k=sub(multi,"Polygon")
            for label,rings in [("outerBoundaryIs",[poly.exterior]),("innerBoundaryIs",poly.interiors)]:
                for ring in rings: sub(sub(sub(k,label),"LinearRing"),"coordinates"," ".join(f"{x:.6f},{y:.6f},0" for x,y,*_ in ring.coords))
    z=BytesIO()
    with ZipFile(z,"w",ZIP_DEFLATED) as a:a.writestr("doc.kml",tostring(root,encoding="utf-8",xml_declaration=True))
    return z.getvalue()
