from pathlib import Path
import sys,json
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from live_engine.glo_live_v10g import science as s
from live_engine.glo_live_v10g.io import get
import pandas as pd
out=Path(sys.argv[1]);out.mkdir(parents=True,exist_ok=True)
prefix='GLO_LIVE_V1_0G_'
d,z,m,dr,mask,clip,route=s.local_connectivity()
for n,t in [('Relative_Storage',s.storage()),('Modeled_River_Discharge',pd.DataFrame(get('flood')['rows'])),('RiverSP_Catalogue',pd.DataFrame(get('riversp_catalogue')['rows'])),('Glacier_Lake_Connectivity',d)]:
 t.to_csv(out/(prefix+n+'.csv'),index=False)
(out/(prefix+'Provider_Status.json')).write_text(json.dumps(get('status'),indent=2))
print({'glaciers_in_crop':len(d),'catchment_km2':float(mask.sum()*m['pixel_m']**2/1e6),'clipped':clip,'route_cells':len(route),'storage_intervals':len(s.storage()),'historical_glof_rows':len(s.events()),'association_rows':len(s.associations()),'swot_status':[p['status'] for p in get('swot')['packets']]})
