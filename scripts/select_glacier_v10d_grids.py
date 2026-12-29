"""Optional reproducible exploratory GloFAS grid-selection process. Not gauge matching."""
from pathlib import Path
import sys,json,requests
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from live_engine.glacier_live_v10d.basins import SPECS,references
from live_engine.glacier_live_v10d import ARCH
from shapely.geometry import Point
import numpy as np
refs=references()
if __name__=='__main__':
 print('This will issue 13 batched 25-location requests. Review API terms and rate limits.')
 selected={}
 for bid,_,_,lat,lon,_ in SPECS:
  if bid=='namco':continue
  xy=[(round(lat+i*.05,3),round(lon+j*.05,3)) for i in (-2,-1,0,1,2) for j in (-2,-1,0,1,2)]
  params=dict(latitude=','.join(str(a) for a,b in xy),longitude=','.join(str(b) for a,b in xy),daily='river_discharge',timezone='GMT',start_date='2025-07-14',end_date='2025-07-16')
  r=requests.get('https://flood-api.open-meteo.com/v1/flood',params=params,timeout=(15,60));r.raise_for_status();d=r.json()
  if not isinstance(d,list) or len(d)!=25:raise ValueError('Incomplete candidate grid packet')
  vals=[]
  for (a,b),v in zip(xy,d):
   q=v['daily']['river_discharge']
   if v['utc_offset_seconds']!=0 or v['daily_units']['river_discharge']!='m³/s' or v['daily']['time']!=['2025-07-14','2025-07-15','2025-07-16']:raise ValueError('Wrong data')
   if abs(v['latitude']-a)>.06 or abs(v['longitude']-b)>.06:raise ValueError('Unexpected candidate location')
   vals.append([float(np.mean(q)) if all(q0 is not None and np.isfinite(q0) and q0>=0 for q0 in q) else -1,a,b,v['latitude'],v['longitude']])
  c=[v for v in vals if v[0]>=0 and refs[bid][1].covers(Point(v[4],v[3]))]
  c.sort(key=lambda x:(-x[0],(x[1]-lat)**2+(x[2]-lon)**2,x[1],x[2]))
  if not c:raise ValueError('No interior candidate')
  best=c[0];selected[bid]=dict(anchor=[lat,lon],selected_request=best[1:3],returned_grid=best[3:5],historical_mean_m3s=best[0],within_basin_candidates=len(c),candidates=vals)
  print(bid,best,flush=True)
 # Deliberately create a candidate file, not replace the frozen production grid manifest.
 path=ARCH/'river_grid_selection_candidate.json'
 path.write_text(json.dumps(dict(method='Maximum mean daily modeled discharge over three reference days among interior nearby candidate grid centres; exploratory high-flow selection, not independently validated channel.',source='Open-Meteo GloFAS Flood API',selected=selected),indent=2))
 print('Candidate only:',path,'Review before replacing frozen grid selection and re-ingesting all river files.')
