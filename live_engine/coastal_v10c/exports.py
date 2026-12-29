"""KML/KMZ output with explicit data category and valid time."""
import io,math
from zipfile import ZipFile,ZIP_DEFLATED
from xml.etree.ElementTree import Element,tostring
from live_engine.coastal_v10a import kml
from live_engine.coastal_v10b import exports as b
def samples(df,title,value,units,source,lat="lat",lon="lon",stamp=None,label=None):
    pts=[]
    for row in df.to_dict("records"):
        v=row.get(value)
        if v is None or not math.isfinite(float(v)):continue
        name=(str(row.get(label,""))+": " if label else "")+f"{float(v):.3f} {units}"
        add="; ".join(f"{k}: {row[k]}" for k in ("source","datum","vertical_reference","surge_source","tide_source","retrieved") if k in row)
        p=dict(lat=float(row[lat]),lon=float(row[lon]),label=name,detail=source+(" | "+add if add else ""))
        if stamp is not None:p["time"]=str(row[stamp]).replace("+00:00","Z")
        pts.append(p)
    if not pts:raise ValueError("No valid export samples")
    if len(pts)>50000:raise ValueError("Export at most 50,000 points; increase stride")
    return kml.kmz(pts,title=title,include_coast=False)
def river_lines(features,extent):
    from .gis import lines
    root=Element("{"+kml.NS+"}kml");doc=kml.sub(root,"Document");kml.sub(doc,"name","Natural Earth 1:10m river/lake centerlines");kml.sub(doc,"description","Generalized Natural Earth waterways; not flow paths, predicted inundation or navigation.")
    style=kml.sub(doc,"Style",id="river");ls=kml.sub(style,"LineStyle");kml.sub(ls,"color","ffffa34a");kml.sub(ls,"width",2)
    for l in lines(features,extent):kml.line(doc,l,style="river")
    out=io.BytesIO()
    with ZipFile(out,"w",ZIP_DEFLATED) as z:z.writestr("doc.kml",tostring(root,encoding="utf-8",xml_declaration=True))
    return out.getvalue()
def polygon_kmz(f,title,source):return b.polygon_kmz(f,title,source)
