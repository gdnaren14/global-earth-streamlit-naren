from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from live_engine.tectonic_v10a import engine as a,kml
from live_engine.seismic_v10l import terrain
from live_engine.tectonic_v10c import deformation as d,exports
root=Path(__file__).resolve().parents[1]
p=root/"google_earth/tectonic_v10c";p.mkdir(parents=True,exist_ok=True)
y,x,z,meta=terrain.load_terrain()
rows=[dict(lat=float(yy),lon=float(xx),elevation_m=float(z[i,j])) for i,yy in enumerate(y) if i%4==0 for j,xx in enumerate(x) if j%4==0]
ref=a.load("ncs_reviewed_reference.json")
h=dict(id=ref["id"],title=ref["title"],time=ref["time"],lat=ref["lat"],lon=ref["lon"],category="Reviewed NCS fixed reference",reference=ref["url"])
ls=[d.points_layer(rows,"Sampled NOAA ETOPO regional relief — no displacement data",["elevation_m"],"#76ba89",meta["source_url"]),d.points_layer(a.districts(),"Karnataka approximate district headquarters",["district","plate","context"],"#75b3d8","TECTONIC-V1.0A reference points")]
(p/"deformation_reference.kmz").write_bytes(kml.kmz(exports.export(ls,[h])))
(p/"live_deformation_network.kml").write_bytes(kml.network_link("http://127.0.0.1:8767/live_timeline.kml"))
