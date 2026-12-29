"""Generate independent Google Earth atlas; no hypothetical hazards."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from live_engine.coastal_v10j import providers as p,analysis as a,exports as e
import pandas as pd
def build():
    root=p.ROOT/'google_earth/coastal_v10j';root.mkdir(parents=True,exist_ok=True);names=[]
    def write(name,desc,df,field=None,unit=''):
        if df.empty:return
        f=root/(name+'.kmz');f.write_bytes(e.kmz(name.replace('_',' '),desc,df.to_dict('records'),field,unit));names.append(f.name);print(f.name,len(df),flush=True)
    o,_=p.load('gmw_tiles');f=root/'gmw_v3_tile_coverage.kmz';f.write_bytes(e.tile_kmz(o['rows']));names.append(f.name)
    ar,m=p.load_pair();desc='GMW v3.0 CC BY 4.0 doi:10.5281/zenodo.6894273, selected N13E074 tile crop. Mapped class pixels, not validated habitat polygons. Class 0/nodata is unmapped background.'
    for yr in ['1996','2020','union']:
        d=a.mapped_pixels(ar,m,yr)
        write('mangaluru_gmw_'+yr,desc+' Epoch selection: '+yr+'; class code 1=2020 only, 2=1996 only, 3=both.',d,'classification','class')
    o,_=p.load('reef_stations');d=a.frame(o);d['time']=d.date+'T12:00:00Z'
    write('reef_virtual_station_status','NOAA CRW regional virtual station map markers, provider status '+o['valid_through']+'; not observed bleaching or reef outlines.',d,'stress_code','provider code')
    rows=[]
    for k in ['reef_lakshadweep','reef_maldives']:
        o,_=p.load(k);r=o['rows'][-1].copy();r.update(name=o['name'],lat=o['lat'],lon=o['lon'],time=r['date']+'T12:00:00Z');rows.append(r)
    write('indian_ocean_reef_dhw','NOAA regional virtual station DHW, date shown for each; marker location is regional reference, not local observation.',pd.DataFrame(rows),'dhw_c_weeks','°C-weeks')
    for k,region in [('chlorophyll','global'),('chlorophyll','india'),('chlorophyll','karnataka'),('kd490','karnataka'),('spm','karnataka'),('chl_recent','global'),('chl_recent','karnataka')]:
        try:o,_=p.load(k+'_'+region)
        except FileNotFoundError:continue
        d=a.frame(o);d=d[d.time==o['valid_through']].copy();d['name']=k+' grid sample'
        write(k+'_'+region,o['kind']+'; '+o['valid_through']+'; sampled cell centres only; no toxin or field water-quality inference.',d,'value',o['unit'])
    o,_=p.load('chlorophyll_history');d=a.chlorophyll_screen(o,o['dates'][-1]);d=d[d.screened].copy();d['name']='Elevated chlorophyll screen'
    write('elevated_chlorophyll_screen','Archived screening threshold 2× earlier sample median and ≥1 mg/m³, min 3 earlier samples. NOT confirmed HAB or safety warning.',d,'ratio_to_earlier_samples','ratio')
    e.atlas(root/'doc.kml',names);e.atlas(root/'live_network_links.kml',names,True)
    return names
if __name__=='__main__':build()
