"""Export only present hydrological layers; preserve source kind and periods."""
from pathlib import Path
from .hydro_catalog import HYDRO_FIELDS
from ._core.render import document,node,xml,kmz_bytes
from ._core.store import atomic_bytes
from .kml_exporter import add_link
from .frontend_payload import write
def export(fields,root,allow_synthetic=False):
    if not fields or set(fields)-set(HYDRO_FIELDS):raise ValueError("Expected hydrology-only fields")
    kinds={s.meta["kind"] for s in fields.values()}
    if len(kinds)!=1 or ("synthetic" in kinds and not allow_synthetic):raise ValueError("Synthetic export requires isolated demo mode")
    root=Path(root);root.mkdir(parents=True,exist_ok=True);kind=next(iter(kinds))
    title="SYNTHETIC — NOT OBSERVATIONS" if kind=="synthetic" else kind.upper()+" hydrology fields"
    r,d=document(title)
    prefix="demo_" if kind=="synthetic" else "hydro_"
    for k,s in sorted(fields.items()):
        stem=prefix+k.removeprefix("hydro_")
        atomic_bytes(root/(stem+".kmz"),kmz_bytes(s))
        add_link(d,stem,stem+".kmz")
    atomic_bytes(root/"network_links.kml",xml(r))
    write(fields,root/"data.json")
