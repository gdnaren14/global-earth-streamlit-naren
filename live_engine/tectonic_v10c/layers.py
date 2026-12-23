"""Scientific point/line layer builders with bounded visualization sampling."""
import math
from .deformation import points_layer
def los_layers(rows,provenance,cap=5000):
    if not rows:return []
    # all values retained in table; visualization uses deterministic sampling only.
    ss=rows[::max(1,math.ceil(len(rows)/cap))]
    peak=max(abs(r["los_mm"]) for r in rows) or 1.
    colors=["#2363a8","#5c9ac8","#a8c9dc","#d8dee5","#eabb8a","#d98052","#a9383e"]
    buckets=[[] for _ in colors]
    for r in ss:
        i=min(6,max(0,int((r["los_mm"]/peak+1)*3.5)))
        buckets[i].append(r)
    result=[]
    for i,rr in enumerate(buckets):
        if rr:
            lo=(i/3.5-1)*peak;hi=((i+1)/3.5-1)*peak
            result.append(points_layer(rr,f"LOS {lo:.1f} to {hi:.1f} mm",["los_mm","coherence","start_utc","end_utc"],colors[i],provenance))
    return result
def gnss_layers(vel,provenance,scale=1.):
    pts=points_layer(vel,"GNSS station velocities",[k for k in vel[0] if k not in ("lat","lon")] if vel else [],"#49c7dc",provenance)
    lines=[]
    for r in vel:
        dx=r["east_mm_yr"]*scale;dy=r["north_mm_yr"]*scale
        if math.hypot(dx,dy)>500 or abs(r["lat"])>60:continue
        end=[r["lon"]+dx/(111.195*math.cos(math.radians(r["lat"]))),r["lat"]+dy/111.195]
        if not -180<=end[0]<=180 or not -90<=end[1]<=90:continue
        lines.append(dict(type="Feature",properties=dict(name=r["station"],east_mm_yr=r["east_mm_yr"],north_mm_yr=r["north_mm_yr"],display_km_per_mm_yr=scale),geometry=dict(type="LineString",coordinates=[[r["lon"],r["lat"]],end])))
    return [pts,dict(name=f"GNSS horizontal velocity vectors · exaggerated {scale:g} km per mm/yr",color="#f5b96a",provenance=provenance,features=lines)]
