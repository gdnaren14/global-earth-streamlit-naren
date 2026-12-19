"""Publish a synthetic, clearly labeled test KML, never as live observations."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from grid_tools import make_demo,point_samples
from kml_live import points_kml
root=Path(__file__).resolve().parents[1]
out=root/"public"/"latest.kml"
out.parent.mkdir(exist_ok=True)
tmp=out.with_suffix(".tmp")
g=make_demo()
tmp.write_bytes(points_kml(point_samples(g),g["source"]))
tmp.replace(out)
print(out)
