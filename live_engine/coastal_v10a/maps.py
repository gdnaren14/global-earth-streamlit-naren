"""Canvas-based geographic maps and forecast markers; no tile provider or WebGL."""
import json,math
from pathlib import Path
from . import coastline as coast

def marker(lat,lon,label,detail="",value=None):
    y,x=coast.coords(lat,lon)
    return dict(lat=y,lon=x,label=str(label),detail=str(detail),value=value)
def local_extent(lat,lon,span=6):
    y,x=coast.coords(lat,lon)
    return [max(-180,x-span),min(180,x+span),max(-90,y-span*.65),min(90,y+span*.65)]
def render(markers=(),tracks=(),extent=(-180,180,-85,85),title="Coastline atlas",unit="",standalone=False,scale=110,rivers=False):
    data=dict(lines=coast.lines(scale),rivers=coast.rivers() if rivers else [],scale=scale,markers=list(markers),tracks=list(tracks),extent=list(extent),title=title,unit=unit,standalone=standalone)
    payload=json.dumps(data,ensure_ascii=True,allow_nan=False).replace("<","\\u003c").replace(">","\\u003e").replace("&","\\u0026")
    return Path(__file__).with_name("map.html").read_text(encoding="utf-8").replace("__PAYLOAD__",payload)
