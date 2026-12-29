"""Local manifest of analyst-vetted same-frame LiCSAR GeoTIFFs -> bounded network."""
import sys,json,argparse
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import numpy as np
from live_engine.eqsat_v10d import ingest,timeseries as ts,exporters as ex
p=argparse.ArgumentParser();p.add_argument('--manifest',required=True);p.add_argument('--output',required=True);a=p.parse_args()
mp=Path(a.manifest).resolve();m=json.loads(mp.read_text());root=mp.parent
if m.get('confirmed_same_grid_frame_sign_reference_components') is not True or not m.get('source'):raise ValueError('Analyst review and source required')
rows=m['pairs']
if not 1<=len(rows)<=ts.MAX_PAIRS:raise ValueError('Too many pairs')
pairs=[];phase=[];coh=[];xx=yy=None
def read_path(name):
    q=(root/name).resolve()
    if not q.is_relative_to(root) or not q.is_file() or q.stat().st_size>80_000_000:raise ValueError('Invalid raster file')
    return q.read_bytes()
for r in rows:
    z,q,x,y=ingest.licsar_pair(read_path(r['phase']),read_path(r['coherence']),m['wavelength_m'],m['phase_to_away_sign'],m.get('coherence_scale',255),m.get('zero_phase_nodata',True))
    if xx is None:xx,yy=x,y
    if not np.array_equal(x,xx) or not np.array_equal(y,yy):raise ValueError('Stack grid differs')
    if (len(phase)+1)*z.size>ts.MAX_ELEMENTS:raise ValueError('Stack too large')
    phase.append(z);coh.append(q);pairs.append((r['earlier'],r['later']))
d=sorted(set(v for r in pairs for v in r));v,qa=ts.invert(d,pairs,phase,coh,m.get('minimum_coherence',.4),m.get('maximum_baseline_days'),tuple(m['reference_pixel']))
c=ingest.Cube(d,v,xx,yy,m['source'],'User-confirmed same-frame chronological LiCSAR phase differences; coherence weighted; reference pixel '+str(m['reference_pixel'])+'; no correction or unwrapping is performed.')
s,err,n=ts.velocity_map(d,v,min(5,len(d)));out=Path(a.output);out.mkdir(parents=True,exist_ok=True)
(out/'relative_velocity.kmz').write_bytes(ex.kmz(c,s));(out/'relative_velocity.tif').write_bytes(ex.geotiff(c,s));(out/'provenance.json').write_text(json.dumps({'source':c.source,'notes':c.notes,'dates':d,'complete_pixels':qa['complete_pixels']},indent=2));print('Wrote archive',qa['complete_pixels'],'complete pixels')
