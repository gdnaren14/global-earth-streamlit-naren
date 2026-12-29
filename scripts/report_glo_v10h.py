from pathlib import Path
import sys,json
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import pandas as pd
from live_engine.glo_live_v10h import science as s
from live_engine.glo_live_v10h.acquire import SITES,WEATHER
from live_engine.glo_live_v10h.io import get
o=Path(sys.argv[1]);o.mkdir(exist_ok=True,parents=True);pre='GLO_LIVE_V1_0H_'
q=pd.concat([s.discharge_table(id) for id,*_ in SITES],ignore_index=True)
r=pd.concat([s.rain_table(id).assign(site=id) for id,*_ in WEATHER],ignore_index=True)
m=pd.concat([s.runoff(id).assign(site=id) for id,*_ in WEATHER],ignore_index=True)
a,b=s.historical_events()
for n,d in [('Basin_Grid_Inventory',s.point_table().merge(s.basin_inventory([id for id,*_ in SITES]),on='basin_id')),('River_Discharge_Review',q),('Precipitation_Review',r),('Snowmelt_Scenario',m),('Historical_Flood_Records',a)]:
 d.to_csv(o/(pre+n+'.csv'),index=False)
(o/(pre+'Provider_Status.json')).write_text(json.dumps({'status':get('status'),'official_summary':{k:v for k,v in s.official_snapshot().items() if k not in ('rows','document_sha256')},'viirs':s.viirs()[1]},indent=2))
print('discharge rows',len(q),'reference screened',q.percentile.notna().sum(),'rain rows',len(r),'rain evaluated',r.percentile.notna().sum(),'scenario max mass residual',m.mass_residual_mm.abs().max(),'GDACS',len(a),'case studies',len(b),flush=True)
