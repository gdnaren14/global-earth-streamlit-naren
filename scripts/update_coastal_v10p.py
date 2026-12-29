from pathlib import Path
import argparse,sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from live_engine.coastal_v10p import providers as p,exports
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--export-only',action='store_true');ap.add_argument('--include-reference',action='store_true',help='Also re-fetch fixed-release WGMS, EPA and NASA references');args=ap.parse_args()
    if not args.export_only:
        report=p.refresh_all(args.include_reference)
        for k,r in report.items():print(k,'PASS' if r['ok'] else 'FAILED (archive retained)',r['detail'],flush=True)
        if not any(r['ok'] for r in report.values()):raise SystemExit('No provider refresh succeeded')
    for name,title,n in exports.generate():print(name,n,flush=True)
