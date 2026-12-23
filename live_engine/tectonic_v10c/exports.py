"""Geospatial KMZ export with explicit measurement/provenance labels."""
from live_engine.tectonic_v10a import kml as k
from live_engine.tectonic_v10b.exports import geometry
from live_engine.tectonic_v10b.providers import parse_time
def export(layers,records=()):
    root,d=k.doc("TECTONIC-V1.0C — Ground deformation research","Reference/model and operator-supplied scientific layers. No inference of earthquake prediction or cause.")
    for l in layers:
        f=k.folder(d,l["name"]);k.add(f,"description",l.get("provenance","Operator supplied"))
        for row in l["features"]:
            p=k.add(f,"Placemark");props=row["properties"];k.add(p,"name",str(props.get("name") or props.get("station") or props.get("id") or "Sample"));k.add(p,"description"," | ".join(f"{x}: {y}" for x,y in props.items()))
            style=k.add(p,"Style")
            col=l.get("color","#88ccaa").lstrip("#")
            if len(col)!=6 or any(c not in "0123456789abcdefABCDEF" for c in col):col="88ccaa"
            abgr="ff"+col[4:6]+col[2:4]+col[:2]
            line=k.add(style,"LineStyle");k.add(line,"color",abgr);k.add(line,"width",2)
            icon=k.add(style,"IconStyle");k.add(icon,"color",abgr);k.add(icon,"scale",.7)
            ps=k.add(style,"PolyStyle");k.add(ps,"color","33"+abgr[2:])
            geometry(p,row["geometry"])
    f=k.folder(d,"Dated historical records — supplied references")
    for r in records:
        p=k.add(f,"Placemark");k.add(p,"name",r["title"]);k.add(p,"description",r["category"]+" | "+r["reference"])
        k.add(k.add(p,"TimeStamp"),"when",parse_time(r["time"]))
        geometry(p,dict(type="Point",coordinates=[r["lon"],r["lat"]]))
    return k.encode(root)
