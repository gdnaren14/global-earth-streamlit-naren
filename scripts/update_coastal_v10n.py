"""Refresh time-stamped buoy observations or explicitly rebuild fixed climatologies."""
from pathlib import Path
import argparse,sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from live_engine.coastal_v10n import providers, exports
def main():
    parser=argparse.ArgumentParser()
    p=parser.add_mutually_exclusive_group()
    p.add_argument('--export-only',action='store_true')
    p.add_argument('--rebuild-climatologies',action='store_true')
    args=parser.parse_args()
    if args.rebuild_climatologies:providers.rebuild_climatologies()
    elif not args.export_only:
        o=providers.refresh_mooring();print('NOAA PMEL provider timestamp',o['valid_through'])
    for f,n in exports.generate():print(f,n)
if __name__=='__main__':main()
