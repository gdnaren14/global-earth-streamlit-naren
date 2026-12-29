"""Run from repo root: python -m scripts.update_landfall_v19a --archive active"""
import argparse
from pathlib import Path
from live_engine.landfall_v19a.snapshot import fetch,save_bundle,SOURCES,LAND_URL,load_bundle

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--archive",choices=["active","recent","both"],default="active")
    p.add_argument("--refresh-land",action="store_true")
    p.add_argument("--root",type=Path,default=Path("data/cyclone_landfall/provider"))
    args=p.parse_args()
    if args.refresh_land or not (args.root/"land.json").exists():
        print("Land:",save_bundle(args.root,"land",fetch(LAND_URL,20_000_000),LAND_URL))
    else:
        load_bundle(args.root,"land")
    for name in SOURCES if args.archive=="both" else [args.archive]:
        print(name,save_bundle(args.root,name,fetch(SOURCES[name],60_000_000),SOURCES[name]))
if __name__=="__main__": main()
