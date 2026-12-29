from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from live_engine.coastal_v10k import providers as p, analysis as a, exports as e
def build():
    dest=p.ROOT/'google_earth/coastal_v10k';dest.mkdir(parents=True,exist_ok=True);names=[]
    def write(f,b,count):
        (dest/f).write_bytes(b);names.append(f);print(f,count,flush=True)
    def points(f,d,desc,field=None,unit=''):
        if d.empty:return
        d=d.astype(object).where(d.notna(),None);write(f,e.points(f.removesuffix('.kmz'),desc,d.to_dict('records'),field,unit),len(d))
    o,_=p.load('microplastics');d=a.frame(o);desc='NOAA NCEI marine microplastics archive, sampled dates '+o['first_sample']+'–'+o['valid_through']+'. Heterogeneous protocols. Not current concentration field. Cite individual record references. '
    for m,unit,f in [('Ocean water','pieces/m3','micro_ocean_water.kmz'),('Beach','pieces/m3','micro_beach.kmz'),('Ocean sediment','pieces kg-1 d.w.','micro_sediment.kmz'),('Beach-Nurdle Patrol','pieces/10 mins','micro_nurdle_coverage.kmz')]:
        z=d[(d.medium==m)&(d.unit==unit)]
        points(f,z,desc+('Nurdle survey location coverage only; numeric measurements may be missing.' if m=='Beach-Nurdle Patrol' else m),None if m=='Beach-Nurdle Patrol' else 'value',unit)
    points('micro_india_region_coverage.kmz',a.region(d,'India-region window'),desc+'Geographic rectangle; mixed methods/units, coverage only; not jurisdiction.')
    o,_=p.load('river_plastic');d=a.frame(o);desc='Meijer et al. 2021 published riverine floating macroplastic model mid-point scenario (doi:10.6084/m9.figshare.14515590.v1); tonnes/year, NOT observed flux. '
    points('river_plastic_global_top2000.kmz',a.ranked_rivers(d,2000),desc+'Highest 2,000 modeled points; not full total.','tonnes_per_year','t/yr')
    points('river_plastic_india_region.kmz',a.region(d,'India-region window'),desc+'Rectangular study window includes neighboring countries; not India national total.','tonnes_per_year','t/yr')
    points('river_plastic_karnataka_region.kmz',a.region(d,'Karnataka-region window'),desc+'Rectangular window includes parts of neighboring states; not Karnataka total.','tonnes_per_year','t/yr')
    o,_=p.load('ospar_beach_litter');d=a.frame(o);points('ospar_beach_litter_2018_2020.kmz',d,'OSPAR 114 Northeast Atlantic survey sites; median total counts per survey site, 2018–2020, not India.','median_total_count','items')
    o,_=p.load('sar_catalogue');write('sentinel1_scene_footprints.kmz',e.scenes(o['rows']),len(o['rows']))
    e.atlas(dest/'doc.kml',names);e.atlas(dest/'live_network_links.kml',names,True)
    return names
if __name__=='__main__':build()
