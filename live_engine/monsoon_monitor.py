"""Regional monsoon context + physically coherent NOAA surface snapshot diagnostics.
Not an onset, withdrawal, rainfall-accumulation or hazard-warning algorithm.
"""
from __future__ import annotations
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
import argparse, io, json, math, zipfile
import numpy as np
from ._core.grid import aligned_wind, direction_from
from ._core.store import manifest, read_field, atomic_bytes
from ._core.remote import read_manifest, read_remote_field
from ._core.render import document, node, xml, rgba, png, legend, timestamp, desc, SCALES, network_link

ROOT=Path(__file__).resolve().parents[1]
HIST=ROOT/"data/historical/20261214_00Z"
LATEST=ROOT/"data/latest"
KEYS=("u10","v10","rainfall","pressure")
SCALARS=("rainfall","wind","pressure")
GLOBAL="global"

@dataclass(frozen=True)
class Region:
    label:str
    box:tuple[float,float,float,float]  # west,south,east,north; non-crossing
    months:tuple[int,...]
    season:str

# Engineering view windows, NOT official monsoon footprints; geographic windows overlap.
REGIONS={
    "india_sw":Region("Indian southwest monsoon",(40,-10,100,35),(6,7,8,9),"Jun–Sep (IMD seasonal window)"),
    "india_ne":Region("Indian northeast monsoon",(70,0,95,22),(10,11,12),"Oct–Dec (IMD seasonal window)"),
    "east_asia":Region("East Asian summer monsoon",(100,15,145,45),(6,7,8),"Jun–Aug illustrative summer core"),
    "west_africa":Region("West African monsoon",(-20,0,25,25),(6,7,8),"Jun–Aug illustrative summer core"),
    "australia":Region("Northern Australian monsoon",(110,-25,155,0),(12,1,2,3),"Dec–Mar typical core"),
    "north_america":Region("North American monsoon",(-125,15,-90,40),(6,7,8,9),"Jun–Sep broad seasonal window"),
    "south_america":Region("South American monsoon",(-80,-30,-35,5),(12,1,2),"Dec–Feb illustrative summer core"),
    "maritime_asia":Region("Maritime Southeast Asia",(95,-12,140,15),(),"Timing varies across the region; no single calendar flag"),
}

def load_fields(source,*,remote=False):
    m=read_manifest(source) if remote else manifest(source)
    if m.get("kind")!="model" or not set(KEYS).issubset(m.get("layers",{})):
        raise ValueError("Published model archive must contain u10, v10, rainfall and pressure.")
    reader=read_remote_field if remote else read_field
    f={k:reader(source,k,m) for k in KEYS}
    u=f["u10"]
    for k,s in f.items():
        if s.meta["kind"]!="model":raise ValueError("Model data only.")
        for name in ("source","run_time","valid_time"):
            if s.meta.get(name)!=u.meta.get(name):raise ValueError("Mixed source/model cycle: "+k)
        if not np.array_equal(u.lon,s.lon) or not np.array_equal(u.lat,s.lat):
            raise ValueError("Mismatched display grid: "+k)
    f["wind"]=aligned_wind(f["u10"],f["v10"])
    return f

def age_hours(fields,now=None):
    now=now or datetime.now(timezone.utc)
    if now.tzinfo is None:raise ValueError("Timezone-aware clock required")
    valid=datetime.fromisoformat(fields["wind"].meta["valid_time"].replace("Z","+00:00"))
    return (now-valid).total_seconds()/3600

def season_context(region,month):
    if not 1<=month<=12:raise ValueError("Calendar month out of range")
    r=REGIONS[region]
    return "Varies by subregion" if not r.months else ("Within highlighted months" if month in r.months else "Outside highlighted months")

def region_slice(s,region):
    w,so,e,n=(-180,-90,180,90) if region==GLOBAL else REGIONS[region].box
    ix=np.flatnonzero((s.lon>=w)&(s.lon<e))
    iy=np.flatnonzero((s.lat>=so)&(s.lat<n))
    if len(ix)==0 or len(iy)==0:raise ValueError("Selected region has no display-grid cells")
    dx=float(s.meta["grid_resolution_deg"])/2
    bounds=(float(s.lon[ix[0]]-dx),float(s.lat[iy[0]]-dx),float(s.lon[ix[-1]]+dx),float(s.lat[iy[-1]]+dx))
    return iy,ix,bounds

def region_stats(f,region):
    s=f["wind"]
    iy,ix,_=region_slice(s,region)
    take=lambda key:f[key].values[np.ix_(iy,ix)].astype(float)
    a,b,rain,pressure,wind=(take(k) for k in ("u10","v10","rainfall","pressure","wind"))
    dx=float(s.meta["grid_resolution_deg"])/2
    weights1=np.sin(np.deg2rad(np.minimum(90,s.lat[iy]+dx)))-np.sin(np.deg2rad(np.maximum(-90,s.lat[iy]-dx)))
    weights=np.broadcast_to(weights1[:,None],a.shape)
    ok=np.isfinite(a)&np.isfinite(b)&np.isfinite(rain)&np.isfinite(pressure)&np.isfinite(wind)
    good=float(weights[ok].sum()); total=float(weights.sum())
    m=int(s.meta["valid_time"][5:7]); label="Global" if region==GLOBAL else REGIONS[region].label
    result=dict(region=label,coverage_pct=100*good/total,calendar_month=m,
                calendar_context="Not applicable" if region==GLOBAL else season_context(region,m),
                mean_rain_mm_h=None,rain_area_ge_1_mm_h_pct=None,mean_wind_m_s=None,mean_u_m_s=None,
                mean_v_m_s=None,mean_vector_from_deg=None,mean_mslp_hpa=None,min_mslp_hpa=None)
    if not good:return result
    mean=lambda q:float(np.average(q[ok],weights=weights[ok]))
    u,v=mean(a),mean(b)
    result.update(mean_rain_mm_h=mean(rain),rain_area_ge_1_mm_h_pct=100*float(weights[ok&(rain>=1)].sum())/good,
        mean_wind_m_s=mean(wind),mean_u_m_s=u,mean_v_m_s=v,mean_vector_from_deg=float(direction_from(u,v)) if math.hypot(u,v)>=.05 else None,
        mean_mslp_hpa=mean(pressure),min_mslp_hpa=float(pressure[ok].min()))
    return result

def vector_glyphs(f,region,spacing_degrees=None):
    """Sampled flow-direction arrows, fixed schematic length in angular map space."""
    s=f["wind"];iy,ix,bounds=region_slice(s,region);w,so,e,n=bounds
    resolution=float(s.meta["grid_resolution_deg"])
    spacing=spacing_degrees or (12 if region==GLOBAL else max(2,round(max(e-w,n-so)/13)))
    stride=max(1,int(round(spacing/resolution)));length=min(1.4,spacing*.44)
    for j in iy[::stride]:
        y=float(s.lat[j])
        if abs(y)>82:continue
        for i in ix[::stride]:
            x=float(s.lon[i]);a,b=(float(f[k].values[j,i]) for k in ("u10","v10"));m=math.hypot(a,b)
            if not math.isfinite(m) or m<.1:continue
            # Arrow shows local direction in the cylindrical map; no implied travel distance.
            dx=length*a/m/max(.15,math.cos(math.radians(y)));dy=length*b/m
            ex,ey=x+dx,y+dy
            if not (w<=ex<=e and so<=ey<=n):continue
            ang=math.atan2(dy,dx)
            heads=[(ex-length*.36*math.cos(ang+k*.5),ey-length*.36*math.sin(ang+k*.5)) for k in (-1,1)]
            if not all(w<=hx<=e and so<=hy<=n for hx,hy in heads):continue
            yield [(x,y),(ex,ey)],[(ex,ey),heads[0]],[(ex,ey),heads[1]]

def kmz(f,region=GLOBAL,scalar="rainfall"):
    if scalar not in SCALARS:raise ValueError("Unsupported scalar")
    s=f[scalar];iy,ix,bounds=region_slice(s,region)
    w,so,e,n=bounds;label="Global monsoon regions" if region==GLOBAL else REGIONS[region].label
    root,d=document(label+" | "+scalar+" | "+s.meta["valid_time"])
    node(d,"description",desc(s)+" | Engineering region windows; not evidence of active monsoon/onset. Rainfall is instantaneous model rate, not accumulation. White arrows show modeled 10 m wind flow.")
    full=rgba(s)
    # rgba() already flipped vertically. ix/iy are contiguous, with ascending lat in the store.
    img=full[len(s.lat)-1-iy[-1]:len(s.lat)-iy[0],ix[0]:ix[-1]+1].copy()
    assets={}
    def overlay(name,arr,west,east,south,north):
        path=name+".png";assets[path]=png(arr)
        o=node(d,"GroundOverlay");node(o,"name",label+" — "+name);timestamp(o,s)
        node(node(o,"Icon"),"href",path)
        box=node(o,"LatLonBox")
        for k,v in (("west",west),("east",east),("south",south),("north",north)):node(box,k,v)
    if region==GLOBAL:
        half=img.shape[1]//2;overlay("west",img[:,:half],-180,0,-90,90);overlay("east",img[:,half:],0,180,-90,90)
    else:overlay("region",img,w,e,so,n)
    assets["legend.png"]=legend(s)
    sover=node(d,"ScreenOverlay");node(sover,"name","Scientific legend");node(node(sover,"Icon"),"href","legend.png")
    node(sover,"overlayXY",attrs={"x":"0","y":"0","xunits":"fraction","yunits":"fraction"})
    node(sover,"screenXY",attrs={"x":"15","y":"15","xunits":"pixels","yunits":"pixels"})
    node(sover,"size",attrs={"x":"455","y":"94","xunits":"pixels","yunits":"pixels"})
    for ident,color,width in (("flow","fffcf9ec","1.2"),("outline","ff9cdfff","2.1")):
        style=node(d,"Style",attrs={"id":ident});ls=node(style,"LineStyle");node(ls,"color",color);node(ls,"width",width)
    folder=node(d,"Folder");node(folder,"name","Sampled 10 m flow direction")
    for glyph in vector_glyphs(f,region):
        p=node(folder,"Placemark");node(p,"styleUrl","#flow");timestamp(p,s)
        geom=node(p,"MultiGeometry")
        for line in glyph:
            ls=node(geom,"LineString");node(ls,"tessellate",1);node(ls,"coordinates"," ".join(f"{x},{y},0" for x,y in line))
    folder=node(d,"Folder");node(folder,"name","Illustrative analysis windows (not official monsoon boundaries)")
    for k,r in REGIONS.items():
        if region!=GLOBAL and k!=region:continue
        a,b,c,e2=r.box
        p=node(folder,"Placemark");node(p,"name",r.label);node(p,"description",r.season);node(p,"styleUrl","#outline")
        ls=node(p,"LineString");node(ls,"tessellate",1);node(ls,"coordinates"," ".join(f"{x},{y},0" for x,y in [(a,b),(c,b),(c,e2),(a,e2),(a,b)]))
    out=io.BytesIO()
    with zipfile.ZipFile(out,"w",zipfile.ZIP_DEFLATED) as z:
        z.writestr("doc.kml",xml(root))
        for name,v in assets.items():z.writestr(name,v)
    return out.getvalue()

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("command",choices=("status","export","network-link"))
    g=p.add_mutually_exclusive_group();g.add_argument("--root",type=Path,default=LATEST);g.add_argument("--manifest-url")
    p.add_argument("--region",choices=(GLOBAL,*REGIONS),default=GLOBAL);p.add_argument("--scalar",choices=SCALARS,default="rainfall")
    p.add_argument("--out",type=Path);p.add_argument("--kmz-url")
    a=p.parse_args(argv)
    try:
        if a.command=="network-link":
            if not a.kmz_url or not a.out or a.out.suffix.lower()!=".kml":p.error("Supply --kmz-url and --out ending in .kml")
            print(atomic_bytes(a.out,network_link(a.kmz_url,21600)));return 0
        f=load_fields(a.manifest_url or a.root,remote=bool(a.manifest_url))
        m=f["wind"].meta
        print(json.dumps({"source":m["source"],"run_utc":m["run_time"],"valid_utc":m["valid_time"],"age_hours":age_hours(f),
            "regions":[region_stats(f,k) for k in REGIONS] if a.region==GLOBAL else [region_stats(f,a.region)]},indent=2,allow_nan=False))
        if a.command=="export":
            if not a.out or a.out.suffix.lower()!=".kmz":p.error("Supply --out ending in .kmz")
            print(atomic_bytes(a.out,kmz(f,a.region,a.scalar)))
        return 0
    except (ValueError,OSError,KeyError) as e:
        p.exit(1,f"Monsoon context unavailable: {e}\n")

if __name__=="__main__":raise SystemExit(main())
