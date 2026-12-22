from pathlib import Path
import tempfile
from live_engine.seismic_v10f.demo import make_demo,FIX
from live_engine.seismic_v10f.exports import stations_kml
ROOT=FIX.parents[2]
if __name__=="__main__":
 with tempfile.TemporaryDirectory() as tmp:
  d=make_demo(Path(tmp)/"demo.sqlite")
 p=ROOT/"google_earth/seismic_v10f/demo_station_registry.kml";p.parent.mkdir(parents=True,exist_ok=True)
 p.write_bytes(stations_kml(d["stations"],d["server_time"]))
 print("Generated demonstration:",d["stats"])
