"""Export reproducible maps, charts and Google Earth overlays with separate provenance."""
import json
from pathlib import Path
from PIL import Image,ImageDraw
import numpy as np
from ._core.store import atomic_bytes
from .geophys_store import manifest,get,sha
from .geophys_catalog import CATALOG
from .geophys_kml import png,grid_kmz,point_kmz,lines_kmz,chart_kmz,series_image,network_links,SERIES_FIELDS
from .geophys_render import map_rgba,limits,line_png,legend_png
from .geophys_models import gravity_grid,wmm_grid,seismic_density,drift_track,tsunami_curve,geothermal_profile,WMM_SOURCE,split_line

def vector_image(rows,lines=None):
    im=Image.new("RGB",(720,360),"#142032");draw=ImageDraw.Draw(im)
    def p(x,y):return ((x+180)*2,(90-y)*2)
    for x in range(-180,181,30):draw.line([p(x,-90),p(x,90)],fill="#2b3b50")
    for y in range(-90,91,30):draw.line([p(-180,y),p(180,y)],fill="#2b3b50")
    for r in lines or []:
        for part in split_line(r["points"]):draw.line([p(x,y) for x,y in part],fill="#628099",width=1)
    for r in rows:
        x,y=p(r["lon"],r["lat"]);radius=2
        if "magnitude" in r:
            mag=r["magnitude"];radius=2 if mag is None else min(6,max(1,mag))
        draw.ellipse((x-radius,y-radius,x+radius,y+radius),fill="#ffc96b")
    return im

def grid_spec(key,g):
    if key=="aurora":return (0,100),"aurora"
    if key=="relief":return (-9000,9000),"relief"
    if key=="gravity":return (9.78,9.833),"thermal"
    if key=="wmm_total":return (20000,70000),"thermal"
    if key=="wmm_declination":return (-180,180),"diverging"
    if key=="wmm_inclination":return (-90,90),"diverging"
    return limits(g),"thermal"

def model_meta(title,source,kind,note,valid_time="reference / scenario"):
    return dict(title=title,source=source,kind=kind,note=note,valid_time=valid_time)

def build(root,dest,preview_dir=None,base_url=None,models=True):
    dest=Path(dest);preview_dir=Path(preview_dir) if preview_dir else None;products={};generated=[]
    def save(key,title,meta,kmz,im):
        atomic_bytes(dest/(key+".kmz"),kmz);generated.append(key)
        if preview_dir:
            raw=png(im)
            atomic_bytes(preview_dir/(key+".png"),raw)
            products[key]={**meta,"title":title,"preview":key+".png","preview_sha256":sha(raw),"kmz":key+".kmz"}
    def grid(key,title,g,meta):
        scale,style=grid_spec(key,g)
        im=map_rgba(g,scale,style);preview=Image.new("RGBA",(im.width,im.height+85),"#142032")
        preview.alpha_composite(im,(0,0));preview.alpha_composite(legend_png(title,g.unit,scale,style),(12,im.height+3))
        save(key,title,{**meta,"unit":g.unit,"color_scale":list(scale)},grid_kmz(title,g,meta,scale,style),preview)
    available=manifest(root)["products"];plate_rows=get(root,"plates")[0].data if "plates" in available else []
    for key in available:
        d,m=get(root,key);title=m["title"]
        if key=="plates":save(key,title,m,lines_kmz(title,d.data,m),vector_image([],d.data))
        elif key in ("earthquakes","volcanoes"):
            save(key,title,m,point_kmz(title,d.data,m,key),vector_image(d.data,plate_rows))
        elif key in ("aurora","tec","relief"):grid(key,title,d.data,m)
        elif key in SERIES_FIELDS:
            for field in SERIES_FIELDS[key]:
                name,label,_=SERIES_FIELDS[key][field]
                if not any(r.get(field) is not None for r in d.data):continue
                im=series_image(key,d.data,field)
                save(key+"_"+field,name,{**m,"unit":label},chart_kmz(name,im,m),im)
    if "earthquakes" in available:
        d,m=get(root,"earthquakes");g,n=seismic_density(d.data)
        meta={**m,"title":"Reported earthquakes M≥2.5 density","kind":"derived_catalogue_statistic","note":"Counts per million km² on 10° bins, past-week provider catalogue; not hazard or a forecast.","selected_count":n}
        grid("seismic_density",meta["title"],g,meta)
    if models:
        for key,field in [("wmm_total","total intensity (nT)"),("wmm_declination","declination (°)"),("wmm_inclination","inclination (°)")]:
            g=wmm_grid(2026.,field)
            m=model_meta("WMM2025 "+field,WMM_SOURCE,"reference_model","5° model sampling, 0 km ellipsoid height; not a measurement or navigation product; declination blackouts masked.","2026.0 decimal year")
            grid(key,m["title"],g,m)
        g=gravity_grid();m=model_meta("WGS84 normal gravity","Somigliana formula","reference_model","Reference ellipsoid h=0 only; not observed gravity anomaly.")
        grid("gravity",m["title"],g,m)
        track=drift_track(30,10,0,90,1,20);m=model_meta("Hypothetical Euler rotation","Rodrigues sphere rotation","educational_scenario","Arbitrary pole, point and rate; not a continental reconstruction or prediction.")
        xy=[(x["lon"],x["lat"]) for x in track];lines=[{"name":m["title"],"points":xy}]
        save("continental_drift",m["title"],m,lines_kmz(m["title"],lines,m),vector_image([],lines))
        x,y=tsunami_curve(4000);m=model_meta("Idealized shallow-water propagation","c = sqrt(g h)","educational_scenario","Uniform 4,000 m water depth; not a forecast, real route, inundation or warning.")
        im=line_png(m["title"],x,y,"Distance (km)","Hours","Educational uniform-depth ocean only")
        save("tsunami_theory",m["title"],m,chart_kmz(m["title"],im,m),im)
        x,y,q=geothermal_profile();m=model_meta("Illustrative conductive geotherm","Fourier conduction model","educational_scenario",f"Example constant gradient and conductivity; {q:g} mW/m²; no measured global geothermal anomaly.")
        im=line_png(m["title"],x,y,"Depth (km)","Temperature (°C)","Scenario only; no field observations")
        save("geothermal_theory",m["title"],m,chart_kmz(m["title"],im,m),im)
    if base_url:
        keys=sorted(generated)
        atomic_bytes(dest/"network_links.kml",network_links(base_url,keys))
    if preview_dir:atomic_bytes(preview_dir/"viewer.json",json.dumps({"schema":1,"products":products},indent=2,allow_nan=False).encode())
    return generated
