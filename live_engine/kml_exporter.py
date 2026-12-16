"""Local or hosted KML NetworkLinks; static KMZ with transparent missing cells."""
from pathlib import Path
from urllib.parse import urlparse
from ._core.render import document,node,xml,kmz_bytes,VISIBLE
from ._core.store import atomic_bytes
FILES={"wind":"live_wind","wave":"live_waves","temperature":"live_temperature","pm25":"live_pm25"}
def add_link(doc,name,href):
    n=node(doc,"NetworkLink");node(n,"name",name);l=node(n,"Link");node(l,"href",href);node(l,"refreshMode","onInterval");node(l,"refreshInterval",300)
def export(fields,root,public_base=""):
    if public_base and (urlparse(public_base).scheme!="https" or not urlparse(public_base).netloc):raise ValueError("Public base must be HTTPS")
    root=Path(root);root.mkdir(parents=True,exist_ok=True)
    index,d=document("Global Earth scientific layers")
    for field in VISIBLE:
        stem=FILES.get(field,"live_"+field)
        kld,doc=document(stem)
        if field in fields:
            s=fields[field];u=fields.get("u10") if field=="wind" else None;v=fields.get("v10") if field=="wind" else None
            atomic_bytes(root/(stem+".kmz"),kmz_bytes(s,u,v))
            href=(public_base.rstrip("/")+"/" if public_base else "")+stem+".kmz"
            add_link(doc,stem,href);add_link(d,stem,href)
        else:
            node(doc,"description","Unavailable: no validated provider grid. Publish a real snapshot first.")
            (root/(stem+".kmz")).unlink(missing_ok=True)
        atomic_bytes(root/(stem+".kml"),xml(kld))
    atomic_bytes(root/"network_links.kml",xml(index))
