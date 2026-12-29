"""Build dated Google Earth research layers from verified source snapshots."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import pandas as pd,numpy as np
from live_engine.coastal_v10i import providers as p,analysis as a,exports as e
def build():
    root=p.ROOT/'google_earth/coastal_v10i';root.mkdir(parents=True,exist_ok=True);names=[]
    def write(name,desc,df,field=None,unit=''):
        if df.empty:return
        f=root/(name+'.kmz');f.write_bytes(e.kmz(name.replace('_',' '),desc,df.to_dict('records'),field,unit));names.append(f.name);print(f.name,len(df))
    o,_=p.load('heritage');h=pd.DataFrame(o['rows']);strong=h[h.linearity=='StrongLin'].copy()
    desc='Sabour et al. 2020 (CC BY 4.0), selected coastal Natural World Heritage sites, historical Landsat-derived transects through 2016; strong linearity, not current erosion. DOI:10.1088/1748-9326/ab968f.'
    write('global_heritage_shoreline_trends',desc,strong,'rate_m_year','m/year')
    ind=h[h.country=='India'].copy()
    write('india_heritage_shoreline_trends',desc+' Sundarbans only. All linearity classes included; see field.',ind,'rate_m_year','m/year')
    o,_=p.load('bathy');x,y=np.meshgrid(o['lon'],o['lat']);z=np.array(o['z']);sl=a.slope_grid(o)
    d=pd.DataFrame(dict(lat=y[::4,::4].ravel(),lon=x[::4,::4].ravel(),elevation_m=z[::4,::4].ravel(),slope_deg=sl[::4,::4].ravel(),name='ETOPO sampled grid cell'))
    write('karnataka_etopo_relief','ETOPO 2022 elevation positive up. Layer thinned again for display (~4 arcminute); not survey or navigation.',d,'elevation_m','m')
    write('karnataka_etopo_slope','Finite difference slope computed on ~1 arcminute ETOPO sample (not beach slope); displayed at ~4 arcminute intervals.',d,'slope_deg','degrees')
    o,_=p.load('wave');w=a.wave_frame(o);q=w[w.time==o['first_time']].copy()
    desc='Open-Meteo Marine model forecast, not observations. First valid hour '+o['first_time']+'; provider retrieval '+o['sources'][0]['retrieved_utc']+'; valid through '+o['valid_through']+'.'
    write('offshore_wave_height',desc,q,'wave_height','m')
    write('offshore_wave_energy',desc+' Deep-water mean-period proxy, not surf-zone power.',q,'power_kw_m','kW/m')
    try:ar,m=p.load_pair()
    except FileNotFoundError:ar=None
    if ar is not None:
        v,_=a.waterline_pair(ar,m)
        desc='Sentinel-2 L2A SCL class 6 ocean-connected candidate waterline; 20 m UTM grid. Not surveyed shoreline or erosion. Contains modified Copernicus Sentinel data (2019, 2025).'
        for i,letter,yr in [(0,'a','2019'),(1,'b','2025')]:
            d=pd.DataFrame(dict(lat=v['lat_'+letter],lon=v['lon_'+letter],name='SCL candidate waterline',row=v.row,time=m['scenes'][i]['datetime']))
            write('mangaluru_candidate_waterline_'+yr,desc+' '+m['scenes'][i]['id'],d)
        write('mangaluru_waterline_difference',desc+' Eastward coordinate difference, no tide correction or erosion rate.',v,'eastward_m','m')
    e.atlas(root/'doc.kml',names);e.atlas(root/'live_network_links.kml',names,True)
    return names
if __name__=='__main__':build()
