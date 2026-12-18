"""Local or hosted KML NetworkLinks; static KMZ with transparent missing cells."""
from pathlib import Path
from urllib.parse import urlparse
from ._core.render import document,node,xml,kmz_bytes,VISIBLE
from ._core.store import atomic_bytes
FILES={"wind":"live_wind","wave":"live_waves","temperature":"live_temperature","pm25":"live_pm25"}
def add_link(doc,name,href):
    n=node(doc,"NetworkLink");node(n,"name",name);l=node(n,"Link");node(l,"href",href);node(l,"refreshMode","onInterval");node(l,"refreshInterval",300)
def export(fields,root,public_base="",allow_synthetic=False):
    kinds={s.meta["kind"] for s in fields.values()}
    if len(kinds)>1:raise ValueError("Cannot export mixed model and synthetic fields")
    demo=kinds=={"synthetic"}
    if demo and (not allow_synthetic or public_base):raise ValueError("Synthetic export requires explicit local demo mode")
    if public_base and (urlparse(public_base).scheme!="https" or not urlparse(public_base).netloc):raise ValueError("Public base must be HTTPS")
    root=Path(root);root.mkdir(parents=True,exist_ok=True)
    index,d=document("SYNTHETIC REGRESSION DEMO — NOT OBSERVATIONS" if demo else "Global Earth scientific layers")
    for field in VISIBLE:
        if demo and field not in fields:continue
        stem=("demo_"+field) if demo else FILES.get(field,"live_"+field)
        kld,doc=document(stem)
        if field in fields:
            s=fields[field];pair={"wind":("u10","v10"),"ocean_speed":("ocean_u","ocean_v")}.get(field,("",""));u=fields.get(pair[0]);v=fields.get(pair[1])
            atomic_bytes(root/(stem+".kmz"),kmz_bytes(s,u,v))
            href=(public_base.rstrip("/")+"/" if public_base else "")+stem+".kmz"
            add_link(doc,stem,href);add_link(d,stem,href)
        else:
            node(doc,"description","Unavailable: no validated provider grid. Publish a real snapshot first.")
            (root/(stem+".kmz")).unlink(missing_ok=True)
        atomic_bytes(root/(stem+".kml"),xml(kld))
    atomic_bytes(root/("network_links_demo.kml" if demo else "network_links.kml"),xml(index))
