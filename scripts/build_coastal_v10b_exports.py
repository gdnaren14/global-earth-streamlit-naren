from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from xml.etree.ElementTree import Element,tostring
from live_engine.coastal_v10b import engine as e,exports as x,graphics as g
from live_engine.coastal_v10a import kml
from live_engine.coastal_v10a.kml import NS,sub
from shapely.geometry import box
import io
from PIL import Image
root=e.ROOT;dest=root/"google_earth/coastal_v10b";dest.mkdir(parents=True,exist_ok=True)
ext=e.REGIONS["India & northern Indian Ocean"];day="2025-08-15"
for name,kind in [("imerg","rain"),("sst","sst"),("flood","flood")]:
    img=(e.DATA/f"{name}_{day}.png").read_bytes()
    (dest/f"{name}_archive.kmz").write_bytes(x.overlay(img,ext,e.LAYERS[kind],"NASA EOSDIS GIBS rendered archive; not numerical grid; "+day,day,(e.DATA/f"{kind}_legend.png").read_bytes()))
(dest/"global_river_atlas.kmz").write_bytes(kml.kmz(title="Natural Earth major rivers & coastal atlas",scale=50,rivers=True))
rootel=Element("{"+NS+"}kml");doc=sub(rootel,"Document");sub(doc,"name","NASA GIBS coastal layers via local gateway")
for kind in ("rain","sst","flood"):
    n=sub(doc,"NetworkLink");sub(n,"name",e.LAYERS[kind]);sub(n,"visibility","0" if kind!="rain" else "1");link=sub(n,"Link");sub(link,"href",f"http://127.0.0.1:8769/overlay.kmz?kind={kind}");sub(link,"refreshMode","onInterval");sub(link,"refreshInterval","900")
(dest/"live_coastal_imagery_network.kml").write_bytes(tostring(rootel,encoding="utf-8",xml_declaration=True))
# Export regional chart preview without pretending to georeference a chart.
fig,ax=g.map_base(ext,"North Indian Ocean • coastal waterways and NASA IMERG • 15 Aug 2025",True)
im=Image.open(e.DATA/f"imerg_{day}.png")
ax.imshow(im,extent=(ext[0],ext[2],ext[1],ext[3]),origin="upper",alpha=.9,zorder=0)
fig.set_layout_engine(None);fig.subplots_adjust(left=.10,right=.98,top=.91,bottom=.19)
fig.text(.5,.035,"NASA GIBS IMERG archive • Natural Earth 1:50m generalized rivers and coastline",ha="center",fontsize=9)
(root/"docs/COASTAL_V1_0B_Archive_Preview.png").write_bytes(g.png(fig))
print("KMZs, NetworkLink and archive preview built.")
