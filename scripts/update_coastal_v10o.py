"""Refresh NOAA/NASA datasets independently; failed fetches preserve good archives."""
from pathlib import Path
import argparse,sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from live_engine.coastal_v10o import providers,exports
def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--export-only',action='store_true');args=parser.parse_args()
    if not args.export_only:
        results=providers.refresh_all()
        for n,r in results.items():print(n,'PASS' if r['ok'] else 'FAILED (retaining archive)',r['detail'],flush=True)
        if not any(r['ok'] for r in results.values()):raise SystemExit('No provider refresh succeeded.')
    for f,n in exports.generate():print(f,n,flush=True)
if __name__=='__main__':main()
