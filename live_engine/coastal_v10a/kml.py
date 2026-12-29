"""Offline coastline, model forecast samples and historical cyclone track exports."""
from xml.etree.ElementTree import Element,SubElement,tostring,register_namespace
from io import BytesIO
from zipfile import ZipFile,ZIP_DEFLATED
from . import coastline as c

NS="http://www.opengis.net/kml/2.2";register_namespace("",NS)
def sub(p,tag,text=None,**attrs):
    node=SubElement(p,"{"+NS+"}"+tag,attrs)
    if text is not None:node.text=str(text)
    return node
def line(folder,line,name=None,style="coast"):
    p=sub(folder,"Placemark")
    if name:sub(p,"name",name)
    sub(p,"styleUrl","#"+style)
    g=sub(p,"LineString");sub(g,"tessellate",1);sub(g,"coordinates"," ".join(f"{x:.6f},{y:.6f},0" for x,y in line))
def point(folder,p):
    n=sub(folder,"Placemark");sub(n,"name",p["label"]);sub(n,"description",p.get("detail",""))
    if p.get("time"):
        stamp=sub(n,"TimeStamp");sub(stamp,"when",p["time"])
    g=sub(n,"Point");sub(g,"coordinates",f"{p['lon']:.7f},{p['lat']:.7f},0")
def split(line):
    part=[]
    for coord in line:
        if part and abs(coord[0]-part[-1][0])>180:
            if len(part)>1:yield part
            part=[]
        part.append(coord)
    if len(part)>1:yield part
def kml(points=(),tracks=(),include_coast=True,title="Global coastal context",scale=110,rivers=False):
    root=Element("{"+NS+"}kml");doc=sub(root,"Document");sub(doc,"name",title)
    sub(doc,"description",f"Natural Earth 1:{scale}m generalized coastline. Forecast samples/model or imported historical records as labeled. Not navigation, flood or cyclone warning guidance.")
    style=sub(doc,"Style",id="coast");ls=sub(style,"LineStyle");sub(ls,"color","ffdecc80");sub(ls,"width",2)
    if include_coast:
        folder=sub(doc,"Folder");sub(folder,"name","Natural Earth coastline")
        for l in c.lines(scale):
            for p in split(l):line(folder,p)
    if rivers:
        style=sub(doc,"Style",id="river");ls=sub(style,"LineStyle");sub(ls,"color","ffe89d5c");sub(ls,"width",1.2)
        folder=sub(doc,"Folder");sub(folder,"name","Natural Earth major rivers and lake centerlines 1:50m")
        for l in c.rivers():
            for part in split(l):line(folder,part,style="river")
    if points:
        folder=sub(doc,"Folder");sub(folder,"name","Data samples")
        for p in points:point(folder,p)
    if tracks:
        folder=sub(doc,"Folder");sub(folder,"name","Historical track line; not landfall estimate")
        for l in tracks:
            for p in split(l):line(folder,p)
    return tostring(root,encoding="utf-8",xml_declaration=True)
def kmz(*args,**kwargs):
    out=BytesIO()
    with ZipFile(out,"w",ZIP_DEFLATED) as z:z.writestr("doc.kml",kml(*args,**kwargs))
    return out.getvalue()
def series_points(s,key):
    return [dict(lat=s["grid"][0],lon=s["grid"][1],label=key+" · "+str(value)+" "+s["units"][key],detail=s["source"]+" | valid "+t+" | retrieved "+s["retrieved"]+" | requested "+str(s["requested"]),time=t) for t,value in zip(s["times"],s["series"][key]) if value is not None]
def network(url):
    root=Element("{"+NS+"}kml");doc=sub(root,"Document");sub(doc,"name","Coastal model layer — localhost")
    n=sub(doc,"NetworkLink");sub(n,"name","Weather at Mangaluru (model)");g=sub(n,"Link");sub(g,"href",url);sub(g,"refreshMode","onInterval");sub(g,"refreshInterval",900)
    return tostring(root,encoding="utf-8",xml_declaration=True)
