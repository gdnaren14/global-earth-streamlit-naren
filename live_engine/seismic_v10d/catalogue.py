"""Conservative candidate duplicate and cluster grouping, not event confirmation."""
from collections import defaultdict
from live_engine.seismic_v10a.core import distance,number,iso
from .sources import utc,archive
from live_engine.seismic_v10c.history import snapshots

def normalize(events):
    if len(events)>4000:raise ValueError("At most 4000 source records per analysis")
    rows={}
    for e in events:
        a=dict(e);source=str(a["source"]);eid=str(a["id"])
        if not source or not eid:raise ValueError("Missing event identifier")
        a["time_utc"]=iso(utc(a["time_utc"]));a["lat"]=number(a["lat"]);a["lon"]=number(a["lon"])
        if abs(a["lat"])>90 or abs(a["lon"])>180:raise ValueError("Invalid coordinates")
        for key in ("depth_km","mag"):
            a[key]=None if a.get(key) is None else number(a[key])
        key=(source,eid)
        if key not in rows or utc(a.get("updated_utc") or a["time_utc"])>utc(rows[key].get("updated_utc") or rows[key]["time_utc"]):
            rows[key]=a
    return sorted(rows.values(),key=lambda e:(utc(e["time_utc"]),e["source"],e["id"]))

def bundled():
    d=archive("usgs_regional")
    return normalize(d["events"]+[e for s in snapshots() for e in s["events"]]),d["meta"]

def close(a,b,dt_km,seconds,depth_tol=40):
    if abs((utc(a["time_utc"])-utc(b["time_utc"])).total_seconds())>seconds:return False
    if distance((a["lat"],a["lon"]),(b["lat"],b["lon"]))>dt_km:return False
    if a["depth_km"] is not None and b["depth_km"] is not None and abs(a["depth_km"]-b["depth_km"])>depth_tol:return False
    return True

def candidate_groups(events,seconds=45,radius_km=40,depth_km=40):
    if not 0<seconds<=300 or not 0<radius_km<=200 or not 0<=depth_km<=200:raise ValueError("Invalid matching tolerance")
    rows=normalize(events);groups=[];ambiguous=[]
    for e in rows:
        fits=[];t=utc(e["time_utc"])
        for j in range(len(groups)-1,-1,-1):
            g=groups[j]
            if (t-utc(g[0]["time_utc"])).total_seconds()>seconds:break
            if e["source"] not in {x["source"] for x in g} and all(close(e,x,radius_km,seconds,depth_km) for x in g):
                fits.append(j)
        if len(fits)==1:groups[fits[0]].append(e)
        else:
            groups.append([e])
            if len(fits)>1:ambiguous.append(e)
    out=[]
    for i,g in enumerate(groups,1):
        for e in g:out.append(dict(e,candidate_group=i,group_size=len(g),ambiguous=any(e is x for x in ambiguous)))
    return out

def clusters(events,hours=24,radius_km=60):
    if not 0<hours<=720 or not 0<radius_km<=500:raise ValueError("Invalid cluster threshold")
    # Single provider avoids accidental double counting across catalogues.
    rows=normalize(events)
    if len({e["source"] for e in rows})>1:raise ValueError("Cluster a single provider at a time")
    parent=list(range(len(rows)))
    def find(x):
        while parent[x]!=x:parent[x]=parent[parent[x]];x=parent[x]
        return x
    for j,b in enumerate(rows):
        bt=utc(b["time_utc"])
        for i in range(j-1,-1,-1):
            a=rows[i]
            if (bt-utc(a["time_utc"])).total_seconds()>hours*3600:break
            if distance((a["lat"],a["lon"]),(b["lat"],b["lon"]))<=radius_km:
                parent[find(j)]=find(i)
    labels={};counts=defaultdict(int)
    result=[]
    for i,e in enumerate(rows):
        r=find(i)
        if r not in labels:labels[r]=len(labels)+1
        counts[labels[r]]+=1;result.append(dict(e,cluster=labels[r]))
    return [dict(e,cluster_size=counts[e["cluster"]]) for e in result]
