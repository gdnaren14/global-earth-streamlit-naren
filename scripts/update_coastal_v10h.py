"""Refresh public NOAA data; optional PSMSL re-download. All timestamps UTC."""
import argparse,json
from live_engine.coastal_v10h import providers as p
def main():
    ap=argparse.ArgumentParser();ap.add_argument('--reference',action='store_true',help='Also refresh historical PSMSL archive');ap.add_argument('--provider',action='append',choices=list(p.jobs(True)));a=ap.parse_args()
    r=p.refresh(reference=a.reference or bool(a.provider and 'psmsl' in a.provider),names=a.provider);print(json.dumps(r,indent=2))
    return 0 if any(v.get('state')=='success' for v in r.values()) else 1
if __name__=='__main__':raise SystemExit(main())
