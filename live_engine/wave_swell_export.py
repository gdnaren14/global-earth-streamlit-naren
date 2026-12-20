"""Publish stable Google Earth KMZ paths and optional HTTPS NetworkLink templates."""
import os,tempfile,xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import urlsplit
from .wave_swell import ROOT,KEYS,load,LABELS
from .wave_swell_render import kmz,node,NS
def atomic(path,b):
    p=Path(path);p.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(dir=p.parent)
    try:
        with os.fdopen(fd,"wb") as f:f.write(b)
        os.replace(tmp,p)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)
def export(root,dest):
    f,m=load(root)
    # Generate all layers before replacing stable paths.
    files={k:kmz(f,k) for k in KEYS}
    for k,b in files.items():atomic(Path(dest)/(k+".kmz"),b)
    return m
def network_link(base,layer,seconds=1800):
    url=urlsplit(base)
    if url.scheme!="https" or not url.netloc or url.username or url.password or url.query or url.fragment or layer not in KEYS or seconds<300:raise ValueError("Public HTTPS base directory and known field required")
    root=ET.Element("{"+NS+"}kml");doc=node(root,"Document");node(doc,"name","Published NOAA wave/swell model")
    nl=node(doc,"NetworkLink");node(nl,"name",LABELS[layer]);node(nl,"description","Only works if the published KMZ URL is accessible without authorization. Model refresh frequency is separate from link interval.")
    link=node(nl,"Link");node(link,"href",base.rstrip("/")+"/"+layer+".kmz");node(link,"refreshMode","onInterval");node(link,"refreshInterval",seconds)
    return ET.tostring(root,encoding="utf-8",xml_declaration=True)
def main():
    import argparse
    p=argparse.ArgumentParser();p.add_argument("--root",type=Path,default=ROOT/"latest");p.add_argument("--dest",type=Path,default=ROOT.parents[1]/"google_earth"/"wave_swell"/"latest");p.add_argument("--network-base")
    a=p.parse_args();m=export(a.root,a.dest);print("Exported",len(KEYS),"layers for",m["cycle"])
    if a.network_base:
        for k in ("height","primary_period","primary_direction","swell1_height"):atomic(a.dest.parent/(k+"_network_link.kml"),network_link(a.network_base,k))
if __name__=="__main__":main()
