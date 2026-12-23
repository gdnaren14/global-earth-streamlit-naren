from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from live_engine.tectonic_v10a import engine as old,kml
from live_engine.tectonic_v10b import exports
d=Path(__file__).resolve().parents[1]/"google_earth/tectonic_v10b";d.mkdir(parents=True,exist_ok=True)
(d/"live_timeline_network.kml").write_bytes(kml.network_link("http://127.0.0.1:8766/live_timeline.kml"))
reference=old.load("ncs_reviewed_reference.json")
(d/"ncs_reference_timeline.kmz").write_bytes(kml.kmz(exports.export([],[reference],"Fixed official NCS bulletin reference from V1.0A; not live NCS API data")))
