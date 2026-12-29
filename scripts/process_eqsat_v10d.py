"""Local MintPy geocoded cube or synthetic example to velocity GeoTIFF and KMZ."""
import argparse,sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from live_engine.eqsat_v10d import demo,ingest,timeseries as ts,exporters as ex
p=argparse.ArgumentParser()
mode=p.add_mutually_exclusive_group(required=True);mode.add_argument('--synthetic',action='store_true');mode.add_argument('--mintpy')
p.add_argument('--source');p.add_argument('--confirm-reference-and-sign',action='store_true');p.add_argument('--output',required=True)
a=p.parse_args()
if a.synthetic:c=demo.make()
else:
    if not a.source or not a.confirm_reference_and_sign:p.error('Supply --source and --confirm-reference-and-sign')
    c=ingest.mintpy(a.mintpy,a.source)
v,se,n=ts.velocity_map(c.dates,c.values,min(5,len(c.dates)))
out=Path(a.output);out.mkdir(parents=True,exist_ok=True);prefix='SYNTHETIC_' if 'SYNTHETIC' in c.source else ''
(out/(prefix+'velocity.tif')).write_bytes(ex.geotiff(c,v));(out/(prefix+'velocity.kmz')).write_bytes(ex.kmz(c,v))
(out/(prefix+'provenance.json')).write_text(json.dumps({'source':c.source,'notes':c.notes,'dates':c.dates,'velocity_unit':'m/year','positive':'away from satellite'},indent=2))
print('Wrote descriptive LOS velocity maps:',c.source)
