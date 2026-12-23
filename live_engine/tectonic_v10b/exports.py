"""Export user-supplied geometry and temporal earthquake records to KML/KMZ."""
from live_engine.tectonic_v10a import kml as a
from .gis import polygons
from .providers import parse_time
def geometry(parent,g):
    t=g["type"];c=g["coordinates"]
    def coords(seq):return " ".join(f"{x},{y},0" for x,y in seq)
    if t=="Point":a.add(a.add(parent,"Point"),"coordinates",f"{c[0]},{c[1]},0")
    elif t=="LineString":
        l=a.add(parent,"LineString");a.add(l,"tessellate",1);a.add(l,"coordinates",coords(c))
    elif t=="Polygon":
        x=a.add(parent,"Polygon");a.add(x,"tessellate",1)
        for i,r in enumerate(c):
            b=a.add(x,"outerBoundaryIs" if i==0 else "innerBoundaryIs");a.add(a.add(b,"LinearRing"),"coordinates",coords(r))
    elif t in ("MultiPolygon","MultiLineString"):
        multi=a.add(parent,"MultiGeometry")
        for part in c:geometry(multi,{"type":"Polygon" if t=="MultiPolygon" else "LineString","coordinates":part})
    else:raise ValueError("Unsupported geometry")
def export(layers,events,source):
    root,d=a.doc("TECTONIC-V1.0B — regional catalogue and GIS",source+" | Review layer provenance and data reuse permissions before distributing.")
    for layer in layers:
        f=a.folder(d,layer["name"]);a.add(f,"description",layer.get("provenance","Operator-supplied layer"))
        for x in layer["features"]:
            p=a.add(f,"Placemark");props=x["properties"];a.add(p,"name",str(props.get("name") or props.get("district") or ("MMI "+str(props["mmi"]) if "mmi" in props else "GIS feature")))
            a.add(p,"description"," | ".join(f"{k}: {v}" for k,v in props.items()))
            style=a.add(p,"Style");ls=a.add(style,"LineStyle")
            palette=["b4c4d8","a4c9f1","7ac7e1","73d1be","badb76","f9cb65","f5a255","ee795b","df4f72","aa4994","763aa2","59348a","4b246e"]
            rgb=palette[max(0,min(12,int(float(props["mmi"])+.5)))] if layer["name"]=="USGS MMI contours" else layer.get("color","#d5bb53").lstrip("#")
            if len(rgb)!=6 or any(c not in "0123456789abcdefABCDEF" for c in rgb):rgb="d5bb53"
            bgr=rgb[4:6]+rgb[2:4]+rgb[:2]
            a.add(ls,"color","ff"+bgr);a.add(ls,"width",2)
            ps=a.add(style,"PolyStyle");a.add(ps,"color","33"+bgr)
            geometry(p,x["geometry"])
    f=a.folder(d,"Reported events — time-enabled")
    for r in events:
        p=a.add(f,"Placemark");a.add(p,"name",f'M {r["mag"]} · {r["title"]}')
        a.add(p,"description",f'{r["source"]} | {r["time"]} | depth {r["depth"]} km | {r.get("district_matches","")}')
        a.add(a.add(p,"TimeStamp"),"when",parse_time(r["time"]))
        geometry(p,{"type":"Point","coordinates":[r["lon"],r["lat"]]})
    return a.encode(root)
