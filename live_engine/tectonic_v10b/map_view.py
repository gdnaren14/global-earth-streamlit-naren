"""Offline canvas map for imported geometry, MMI contours and catalogue timeline."""
import json
from pathlib import Path
def render(layers,events,extent=(73,79,11,19),timeline=False,standalone=False):
    payload=dict(layers=layers,events=sorted(events,key=lambda e:e["time"]),extent=extent,timeline=timeline,standalone=standalone)
    escaped=json.dumps(payload,ensure_ascii=True,allow_nan=False).replace("<","\\u003c").replace(">","\\u003e").replace("&","\\u0026")
    return Path(__file__).with_name("map.html").read_text().replace("__PAYLOAD__",escaped)
