import argparse,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from live_engine.eqsat_v10b.acquisition import download
p=argparse.ArgumentParser(description='Download a selected official ASF product with Earthdata token from environment.')
p.add_argument('url');p.add_argument('--dest',default='local_products');p.add_argument('--max-gb',type=float,default=2)
a=p.parse_args()
try:
    result=download(a.url,a.dest,int(a.max_gb*1e9))
except Exception as exc:
    print('Download failed:',type(exc).__name__,'(see provider account/URL/cap; credentials not printed)',file=sys.stderr);raise SystemExit(1)
print(result)
