import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import argparse,json
from pathlib import Path
from live_engine.eqsat_v10c.demo import result
from live_engine.eqsat_v10c.pipeline import load_prepared
from live_engine.eqsat_v10b.exports import geotiff,kmz
p=argparse.ArgumentParser();p.add_argument('--synthetic',action='store_true');p.add_argument('--npz');p.add_argument('--manifest');p.add_argument('--output',required=True)
a=p.parse_args()
if a.synthetic and not a.npz and not a.manifest:r=result();prefix='SYNTHETIC_'
elif not a.synthetic and a.npz and a.manifest:r=load_prepared(a.npz,json.loads(Path(a.manifest).read_text()));prefix=''
else:p.error('Supply --synthetic OR --npz and --manifest')
grid,los,meta,*_=r;out=Path(a.output);out.mkdir(parents=True,exist_ok=True)
(out/(prefix+'corrected_LOS.tif')).write_bytes(geotiff(grid,los,meta));(out/(prefix+'corrected_LOS.kmz')).write_bytes(kmz(grid,los,meta,80));(out/(prefix+'provenance.json')).write_text(json.dumps(meta,indent=2))
print(json.dumps(meta,indent=2))
