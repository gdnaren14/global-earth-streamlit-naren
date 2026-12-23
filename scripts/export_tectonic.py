"""Rebuild the static KMZ and NetworkLink without network access."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from live_engine.tectonic_v10a import engine as e,kml
directory=e.ROOT/"google_earth/tectonic_v10a"
directory.mkdir(exist_ok=True,parents=True)
data=kml.export(e.select_boundaries("IN"),e.regions(),e.districts(),[],"Static PB2002 and authored regional context; no earthquake catalogue")
(directory/"india_tectonic_atlas.kmz").write_bytes(kml.kmz(data))
(directory/"india_tectonic_atlas.kml").write_bytes(data)
(directory/"live_network_link.kml").write_bytes(kml.network_link())

(directory/"ncs_reviewed_event.kmz").write_bytes(kml.kmz(kml.export(e.select_boundaries("IN"),e.regions(),e.districts(),[e.load("ncs_reviewed_reference.json")],"Verified NCS fixed reference bulletin; consult official links for latest revisions")))
