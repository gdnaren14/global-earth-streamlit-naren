import sys,argparse
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from live_engine.glacier_live_v10a import catalog,inventory,kml,velocity,GE
p=argparse.ArgumentParser();p.add_argument('--reference',action='store_true',help='Also rebuild 19 fixed inventory layers, WGMS and bundled velocity sample');a=p.parse_args()
GE.mkdir(parents=True,exist_ok=True)
d=catalog.load()
if d is None:raise SystemExit('No validated catalogue')
(GE/'glacier_satellite_catalogue.kml').write_bytes(kml.catalogue(d))
(GE/'glacier_live_network.kml').write_bytes(kml.network([('Satellite metadata','glacier_satellite_catalogue.kml')],True))
if a.reference:
 df,m=inventory.load();files=[]
 for num,title in inventory.REGIONS.items():
  name=f'rgi7_region_{num}.kmz';(GE/name).write_bytes(kml.inventory(df[df.o1region==num],title));files.append((title,name));print(name,flush=True)
 (GE/'global_glacier_inventory.kml').write_bytes(kml.network(files))
 p,meta=velocity.bundled();v=velocity.read(p,stride=4)
 (GE/'itslive_actual_surface_motion.kmz').write_bytes(kml.velocity_sample(velocity.points(v),{k:meta[k] for k in ('id','date1','date2','sha256')}))
 y=inventory.wgms('hma')['valid_through'];grid=inventory.mass_grid(y)
 (GE/'hma_annual_mass_change.kmz').write_bytes(kml.mass_grid(grid,y,'HMA WGMS annual estimates'))
 import pandas as pd
 g=inventory.wgms('global');d=pd.DataFrame(g['grid'],columns=g['grid_columns']);(GE/'global_annual_mass_change.kmz').write_bytes(kml.mass_grid(d,g['grid_year'],'Global WGMS annual estimates'))
print('Glacier publication complete (metadata and fixed reference products)',flush=True)
