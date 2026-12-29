"""Google Earth KML/KMZ geographic layers; observations, stats and climatology separate."""
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile,ZIP_DEFLATED
import math,os,tempfile,html,json
from . import providers as p
NS='http://www.opengis.net/kml/2.2';ET.register_namespace('',NS)
OUT=p.ROOT/'google_earth/coastal_v10o'
COLORS=['ff905220','ffb66a28','ffd68e32','ffcad94c','ff70dc7a','ff29c5c4','ff2478f2','ff2526d8']
def sub(parent,k,t=None,**kw):
    a=ET.SubElement(parent,'{'+NS+'}'+k,kw)
    if t is not None:a.text=str(t)
    return a
def doc(name,descr):
    r=ET.Element('{'+NS+'}kml');d=sub(r,'Document');sub(d,'name',name);sub(d,'description',descr);return r,d
def output(path,root,kmz=False,extras=None):
    path.parent.mkdir(parents=True,exist_ok=True);b=ET.tostring(root,encoding='utf-8',xml_declaration=True)
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:tmp=Path(f.name)
    try:
        if kmz:
            with ZipFile(tmp,'w',ZIP_DEFLATED) as z:
                z.writestr('doc.kml',b)
                for n,v in (extras or {}).items():z.writestr(n,v)
        else:tmp.write_bytes(b)
        os.replace(tmp,path)
    finally:
        if tmp.exists():tmp.unlink()
from . import analysis as a
from matplotlib import colormaps,colors
MAPS={'mhw_event_status.kmz':('Global','event'),'sst_anomaly.kmz':('Global','anomaly'),'sst_temperature.kmz':('Global','sst'),'mhw_category.kmz':('Global','category'),'mhw_duration.kmz':('Global','duration'),'mhw_uncertainty.kmz':('Global','uncertainty'),'arabian_sst_anomaly.kmz':('Arabian Sea','anomaly'),'bay_bengal_sst_anomaly.kmz':('Bay of Bengal','anomaly')}
FILES=tuple(MAPS)+('enso_region.kmz','iod_regions.kmz','monsoon_sample_region.kmz')
def kmlcolor(hex_):return 'ff'+hex_[5:7]+hex_[3:5]+hex_[1:3]
def palette(key):
    if key=='event':return ['#c4d6e0','#d4563c','#ad83c8','#e9ba4c']
    if key=='category':return ['#c4d6e0','#f3c54c','#f08e39','#d94d3a','#a42d52','#5d2677']
    if key=='duration':return ['#c4d6e0','#f6e5a1','#f3c54c','#f08e39','#df5f38','#c23c51','#87296b','#4c246d']
    if key=='uncertainty':return [colors.to_hex(colormaps['Purples'](i/6)) for i in range(7)]
    return [colors.to_hex(colormaps['RdBu_r' if key=='anomaly' else 'turbo'](i/20)) for i in range(21)]
def bin_value(v,key):
    if key in ('category','uncertainty','event'):return int(v)
    if key=='duration':return sum(v>=x for x in (1,6,15,30,60,120,365))
    lo,hi=(-5,5) if key=='anomaly' else (-2,35)
    return int(max(0,min(20,round((v-lo)/(hi-lo)*20))))
def map_kmz(o,filename,region,key):
    date=o['valid_through']
    label='Derived CRW event state (0 no event; 1 duration ≥5 without uncertainty flag; 2 uncertainty; 3 candidate 1–4 days)' if key=='event' else p.FIELDS[key][0]
    if key=='event':unit='state'
    else:unit=p.FIELDS[key][1]
    srcs=' | '.join(s['url'] for s in o['sources'].values())
    details=f'{label} | provider day {date} | {region} | sampled grid center only, masks retained | '+('CRW daily categories are not event declarations. '+o['crw_method'] if key in ('event','category','duration','uncertainty') else 'OISST '+o['sst_status']+'; anomaly baseline 1971–2000; separate from CRW threshold.')+' | '+srcs
    r,d=doc(label,details)
    for j,c in enumerate(palette(key)):
        s=sub(d,'Style',id='b'+str(j));is_=sub(s,'IconStyle');sub(is_,'color',kmlcolor(c));sub(is_,'scale',.32);ls=sub(s,'LabelStyle');sub(ls,'scale',0)
    rows=a.points(o,region,key)
    for q in rows.itertuples(index=False):
        y,x=p.xy(q.lat,q.lon);v=float(q.value)
        m=sub(d,'Placemark');sub(m,'name',f'{v:g} {unit}');sub(m,'description',f'{v:g} {unit} at {y:.3f}°N, {x:.3f}°E | '+details);sub(m,'styleUrl','#b'+str(bin_value(v,key)))
        # Time extent of the analyzed observation day.
        ts=sub(m,'TimeStamp');sub(ts,'when',date)
        pt=sub(m,'Point');sub(pt,'coordinates',f'{x:.4f},{y:.4f},0')
    output(OUT/filename,r,True);return filename,len(rows)
def polygon(d,name,box,descr):
    w,e,s,n=box
    m=sub(d,'Placemark');sub(m,'name',name);sub(m,'description',descr)
    st=sub(m,'Style');ls=sub(st,'LineStyle');sub(ls,'color','ff64a3ff');sub(ls,'width',2);ps=sub(st,'PolyStyle');sub(ps,'color','4056a3ff')
    p1=sub(m,'Polygon');sub(p1,'tessellate',1);outer=sub(p1,'outerBoundaryIs');ring=sub(outer,'LinearRing')
    pts=[(w,s),(e,s),(e,n),(w,n),(w,s)]
    for x,y in pts:p.xy(y,x)
    sub(ring,'coordinates',' '.join(f'{x},{y},0' for x,y in pts))
def climate_boxes(indices,rain):
    i=indices['series'];r,d=doc('Niño 3.4 index region','Geographic reference only, not a uniform SST anomaly map.')
    descr=f"NOAA CPC RONI latest {i['roni'][-1][2]} centered {i['roni'][-1][0]} index {i['roni'][-1][1]}; ONI {i['oni'][-1][0]} {i['oni'][-1][1]} °C. Not an event declaration. "+p.INDEX_URLS['roni']
    polygon(d,'Niño 3.4',(-170,-120,-5,5),descr);output(OUT/'enso_region.kmz',r,True)
    r,d=doc('Indian Ocean Dipole index regions','Geographic reference boxes only, not a uniform anomaly field.')
    desc=f"NOAA PSL DMI {i['dmi'][-1][0]} {i['dmi'][-1][1]} °C; west minus southeast. "+p.INDEX_URLS['dmi']
    polygon(d,'Western equatorial Indian Ocean',(50,70,-10,10),desc);polygon(d,'Southeastern equatorial Indian Ocean',(90,110,-10,0),desc);output(OUT/'iod_regions.kmz',r,True)
    r,d=doc('Central India precipitation sample locations',rain['kind']+'; not a spatially continuous precipitation map.')
    for j,(y,x) in enumerate(rain['points']):
        p.xy(y,x);m=sub(d,'Placemark');sub(m,'name',f'POWER grid sample {j+1}');sub(m,'description',f'{rain["kind"]} | through {rain["valid_through"]} | '+rain['sources'][f'point{j}']['url']);pt=sub(m,'Point');sub(pt,'coordinates',f'{x},{y},0')
    output(OUT/'monsoon_sample_region.kmz',r,True);return [('enso_region.kmz',1),('iod_regions.kmz',2),('monsoon_sample_region.kmz',len(rain['points']))]
def network(remote=False):
    r,d=doc('COASTAL-V1.0O Ocean climate '+('published network links' if remote else 'local index'),'Dated provider layers. Turn on one layer at a time. Geographic climate-index reference boxes are not raster anomalies.')
    for name in FILES:
        n=sub(d,'NetworkLink');sub(n,'name',name[:-4].replace('_',' ').title());sub(n,'visibility',0);link=sub(n,'Link')
        url=('https://raw.githubusercontent.com/gdnaren14/global-earth-streamlit-naren/main/google_earth/coastal_v10o/' if remote else '')+name;sub(link,'href',url)
        if remote:sub(link,'refreshMode','onInterval');sub(link,'refreshInterval',3600)
    output(OUT/('live_network.kml' if remote else 'local_index.kml'),r)
def generate():
    o,_=p.daily()
    res=[map_kmz(o,f,region,key) for f,(region,key) in MAPS.items()]
    i,_=p.load('indices');rain,_=p.load('rain');res+=climate_boxes(i,rain);network();network(True);return res
