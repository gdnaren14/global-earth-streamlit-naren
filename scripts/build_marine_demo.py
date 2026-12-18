"""Build local, isolated synthetic ocean store and graphical assets."""
from pathlib import Path
from live_engine.marine_live import demo_fields
from live_engine._core.store import publish
from live_engine.kml_exporter import export
from live_engine.frontend_payload import write
ROOT=Path(__file__).resolve().parents[1]
if __name__=="__main__":
    fields=demo_fields()
    publish(ROOT/"data/demo/marine",fields)
    export(fields,ROOT/"google_earth/marine_demo",allow_synthetic=True)
    write(fields,ROOT/"frontend/marine_demo/data.json")
    print("Synthetic marine demo generated; no provider data updated.")
