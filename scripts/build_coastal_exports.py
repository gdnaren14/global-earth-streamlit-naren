"""Rebuild actual dataset-derived coastline and default local network link."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from live_engine.coastal_v10a import coastline as c,kml
root=Path(__file__).resolve().parents[1]
folder=root/"google_earth"/"coastal_v10a";folder.mkdir(parents=True,exist_ok=True)
sites=[{"lat":y,"lon":x,"label":n,"detail":"Approximate coastal city reference, not a weather station."} for n,(y,x) in c.SITES.items()]
(folder/"coastline_atlas.kmz").write_bytes(kml.kmz(sites,title="Natural Earth global coastline and coastal reference locations"))
(folder/"live_coastal_network.kml").write_bytes(kml.network("http://127.0.0.1:8768/live.kml?kind=weather&lat=12.91&lon=74.85"))
(folder/"coastline_rivers_50m.kmz").write_bytes(kml.kmz(sites,title="Natural Earth detailed coastline and major river context",scale=50,rivers=True))
print("Built coastline atlases and local network link.")
