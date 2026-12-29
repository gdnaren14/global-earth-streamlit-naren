"""Run from repository root: python -m scripts.update_india_cyclones_v19b --mode both."""
import argparse
from pathlib import Path
from live_engine.india_cyclone_v19b.snapshot import update_tracks,update_geometry

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--mode",choices=["active","archive","both","geometry"],default="active")
    p.add_argument("--refresh-geometry",action="store_true")
    p.add_argument("--root",type=Path,default=Path("data/india_cyclone/provider"))
    a=p.parse_args();a.root.mkdir(parents=True,exist_ok=True)
    if a.mode=="geometry" or a.refresh_geometry or not (a.root/"geometry.zip").exists():
        print("Geometry:",update_geometry(a.root)["recognized_coastal_labels"])
    if a.mode in ("both","archive"): print("Archive:",update_tracks(a.root,"archive"))
    if a.mode in ("both","active"): print("Active:",update_tracks(a.root,"active"))
if __name__=="__main__":main()
