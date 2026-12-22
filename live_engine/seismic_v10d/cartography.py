"""Low-resolution Natural Earth coastlines for orientation, not local fault geometry."""
from functools import lru_cache
import json
from matplotlib.collections import LineCollection
from .sources import DATA
@lru_cache(maxsize=1)
def coastlines():
    d=json.loads((DATA/"assets/coastlines.geojson").read_text())
    lines=[]
    for f in d["features"]:
        g=f["geometry"]
        if g["type"]=="LineString":lines.append(g["coordinates"])
        elif g["type"]=="MultiLineString":lines.extend(g["coordinates"])
    return lines
def draw_coastlines(ax):
    ax.set_facecolor("#f7fafc")
    ax.add_collection(LineCollection(coastlines(),linewidths=.65,colors="#79909b",zorder=1),autolim=False)
