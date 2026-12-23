"""Self-contained 2D Canvas map: CPU rendering, no external tiles or WebGL."""
import json
from .engine import depth_bin, mag_bin, DEPTH, MAG
from pathlib import Path
def render(lines,coasts,events,labels,extent=(-180,180,-75,85),standalone=False):
    contents=dict(lines=lines,coasts=coasts,events=[dict(e,depth_class=depth_bin(e["depth"]),mag_class=mag_bin(e["mag"])) for e in events],labels=labels,extent=extent,standalone=standalone)
    blob=json.dumps(contents,ensure_ascii=True,allow_nan=False).replace("<","\\u003c").replace(">","\\u003e").replace("&","\\u0026")
    return Path(__file__).with_name("map.html").read_text(encoding="utf-8").replace("__PAYLOAD__",blob)
