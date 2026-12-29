"""Execute from repository root: python -m scripts.update_coastal_v10f."""
import argparse,json
from live_engine.coastal_v10f import providers as p
def main():
    ap=argparse.ArgumentParser();ap.add_argument("--provider",action="append",choices=list(p.jobs()));args=ap.parse_args()
    result=p.refresh(args.provider);print(json.dumps(result,indent=2))
    return 0 if any(x["state"]=="success" for x in result.values()) else 1
if __name__=="__main__":raise SystemExit(main())
