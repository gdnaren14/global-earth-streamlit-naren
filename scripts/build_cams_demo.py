"""Rebuild an explicitly isolated, labeled synthetic demo store and KMZs."""
from pathlib import Path
from live_engine.atmospheric_composition import demo_fields
from live_engine._core.store import publish
from live_engine.kml_exporter import export
from live_engine.frontend_payload import write
ROOT=Path(__file__).resolve().parents[1]
if __name__=="__main__":
    fields=demo_fields()
    publish(ROOT/"data/demo/cams_composition",fields)
    export(fields,ROOT/"google_earth/demo",allow_synthetic=True)
    write(fields,ROOT/"frontend/demo/data.json")
    print("Created local synthetic demo only; no provider files changed.")
