"""Combine individual NOAA KMZs into toggleable folders. Usage: script DIRECTORY OUTPUT"""
import sys,zipfile,xml.etree.ElementTree as ET,copy
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from live_b.render import document,node,xml,NS
def combine(source_dir,output):
    root,doc=document("NOAA model snapshots — inspect layer timestamps")
    ns={"k":NS}
    node(doc,"description","Model data; enable one layer folder at a time. Check each source and valid time.")
    source_dir=Path(source_dir)
    with zipfile.ZipFile(output,"w",zipfile.ZIP_DEFLATED) as z:
        for key,label in [("wind","10 m wind speed"),("temperature","2 m temperature"),("wave","Significant wave height")]:
            folder=node(doc,"Folder");node(folder,"name",label);node(folder,"visibility",1 if key=="wind" else 0)
            with zipfile.ZipFile(source_dir/(key+".kmz")) as source:
                old=ET.fromstring(source.read("doc.kml")).find("k:Document",ns)
                for child in list(old):
                    if child.tag.endswith("}name"):continue
                    element=copy.deepcopy(child)
                    for href in element.findall(".//k:href",ns):
                        if href.text in ("west.png","east.png","legend.png"):href.text=key+"/"+href.text
                    folder.append(element)
                for name in source.namelist():
                    if name!="doc.kml":z.writestr(key+"/"+name,source.read(name))
        z.writestr("doc.kml",xml(root))
if __name__=="__main__":combine(sys.argv[1],sys.argv[2])
