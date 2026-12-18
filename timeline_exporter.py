"""Fixed-scale temporal payload and self-contained Google Earth time-enabled KMZ."""
import io,json,zipfile
from pathlib import Path
from ._core.render import document,node,xml,rgba,png,legend,SCALES,desc,coastline,VISIBLE
from ._core.store import atomic_bytes
from ._core.grid import FIELDS
from .frontend_payload import build
from .timeline_archive import validate_index,intervals,gaps,validate_fields,signature
PAIRS={"wind":("u10","v10"),"ocean_speed":("ocean_u","ocean_v")}
MAX_PAYLOAD=32*1024*1024
def checked(idx,frames,key):
    validate_index(idx)
    if key not in idx["fields"] or key not in VISIBLE or len(frames)!=len(idx["frames"]):raise ValueError("Unavailable timeline layer or incorrect count")
    for row,fields in zip(idx["frames"],frames):
        if validate_fields(fields,idx["mode"],idx["kind"])!=(row["valid"],row["run"]) or signature(fields)!=idx["fields"]:raise ValueError("Series does not match index")
def payload(idx,frames,key):
    checked(idx,frames,key)
    rows=[]
    for r,fs,(start,end) in zip(idx["frames"],frames,intervals(idx)):
        fields={k:fs[k] for k in (key,*PAIRS.get(key,())) if k in fs}
        rows.append({"valid":r["valid"],"run":r["run"],"start":start,"end":end,"fields":build(fields)["fields"]})
    return {"schema":1,"kind":idx["kind"],"mode":idx["mode"],"layer":key,"cadence_hours":idx["cadence_hours"],"frames":rows,"gaps":gaps(idx),"coastlines":coastline()}
def payload_bytes(idx,frames,key):
    b=json.dumps(payload(idx,frames,key),separators=(",",":"),allow_nan=False).encode()
    if len(b)>MAX_PAYLOAD:raise ValueError("Timeline payload exceeds 32 MiB; reduce frame count/resolution")
    return b
def span(p,start,end):
    t=node(p,"TimeSpan");node(t,"begin",start);node(t,"end",end)
def kmz(idx,frames,key,allow_synthetic=False):
    checked(idx,frames,key)
    synthetic=idx["kind"]=="synthetic"
    if synthetic and not allow_synthetic:raise ValueError("Synthetic timeline requires explicit local demo export")
    root,doc=document(("SYNTHETIC DEMO — NOT OBSERVATIONS | " if synthetic else "")+FIELDS[key][1]+" timeline")
    node(doc,"description","Display windows use archive cadence; fields are snapshots or daily means, not interpolated forecasts. Missing slots are blank. All frames use the same color scale.")
    b=io.BytesIO()
    with zipfile.ZipFile(b,"w",zipfile.ZIP_DEFLATED) as z:
        for i,(fs,(start,end)) in enumerate(zip(frames,intervals(idx))):
            s=fs[key];im=rgba(s);half=len(s.lon)//2
            for name,left,right,west,east in (("west",0,half,-180,0),("east",half,len(s.lon),0,180)):
                path=f"frames/{i:03d}_{name}.png";z.writestr(path,png(im[:,left:right]))
                o=node(doc,"GroundOverlay");node(o,"name",s.meta["valid_time"]+" "+name);node(o,"description",desc(s));span(o,start,end)
                node(node(o,"Icon"),"href",path);box=node(o,"LatLonBox")
                for k,v in (("north",90),("south",-90),("east",east),("west",west)):node(box,k,v)
            path=f"frames/{i:03d}_legend.png";z.writestr(path,legend(s))
            o=node(doc,"ScreenOverlay");node(o,"name","Legend "+s.meta["valid_time"]);span(o,start,end)
            node(node(o,"Icon"),"href",path)
            node(o,"overlayXY",attrs={"x":"0","y":"0","xunits":"fraction","yunits":"fraction"})
            node(o,"screenXY",attrs={"x":"15","y":"15","xunits":"pixels","yunits":"pixels"})
            node(o,"size",attrs={"x":"455","y":"94","xunits":"pixels","yunits":"pixels"})
        z.writestr("doc.kml",xml(root))
    return b.getvalue()
def write(idx,frames,key,root,allow_synthetic=False):
    root=Path(root);root.mkdir(parents=True,exist_ok=True)
    if idx["kind"]=="synthetic" and not allow_synthetic:raise ValueError("Synthetic series cannot enter provider export")
    data=payload_bytes(idx,frames,key);archive=kmz(idx,frames,key,allow_synthetic)
    stem=("demo_" if idx["kind"]=="synthetic" else "")+key+"_timeline"
    atomic_bytes(root/(stem+".json"),data);atomic_bytes(root/(stem+".kmz"),archive)
    return stem
