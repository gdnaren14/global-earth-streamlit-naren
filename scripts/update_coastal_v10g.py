"""Run from repository root; explicit or scheduled refresh."""
import argparse,json
from live_engine.coastal_v10g import providers as p
def main():
    ap=argparse.ArgumentParser();ap.add_argument("--provider",action="append",choices=list(p.jobs()));args=ap.parse_args()
    status=p.refresh(args.provider);print(json.dumps(status,indent=2))
    return 0 if any(v.get("state")=="success" for v in status.values()) else 1
if __name__=="__main__":raise SystemExit(main())
