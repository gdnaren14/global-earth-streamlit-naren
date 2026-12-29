"""Google Earth KML/KMZ geographic layers; observations, stats and climatology separate."""
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile,ZIP_DEFLATED
import math,os,tempfile,html,json
from . import providers as p
NS='http://www.opengis.net/kml/2.2';ET.register_namespace('',NS)
OUT=p.ROOT/'google_earth/coastal_v10m'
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
def export_points(filename,title,rows,unit,details,stamp=None,log=False,range_=None):
    r,d=doc(title,details);rows=[q for q in rows if q.get('lat') is not None and q.get('lon') is not None and q.get('value') is not None and math.isfinite(q['value'])]
    if not rows:raise ValueError('No valid export data')
    v=lambda x:math.log1p(max(0,x)) if log else x
    a,b=range_ or (min(q['value'] for q in rows),max(q['value'] for q in rows));a,b=v(a),v(b)
    for i,c in enumerate(COLORS):
        s=sub(d,'Style',id='c'+str(i));is_=sub(s,'IconStyle');sub(is_,'color',c);sub(is_,'scale',.45);ls=sub(s,'LabelStyle');sub(ls,'scale',0)
    for q in rows:
        y,x=p.xy(q['lat'],q['lon']);z=q['value'];i=max(0,min(len(COLORS)-1,int((v(z)-a)/max(b-a,1e-12)*len(COLORS))))
        m=sub(d,'Placemark');sub(m,'name',q.get('name',f'{z:,.3g} {unit}'));sub(m,'description',f"{z:,.5g} {unit} | "+details);sub(m,'styleUrl','#c'+str(i))
        if stamp:ts=sub(m,'TimeStamp');sub(ts,'when',stamp)
        pt=sub(m,'Point');sub(pt,'altitudeMode','clampToGround');sub(pt,'coordinates',f'{x:.7f},{y:.7f},0')
    output(OUT/filename,r,True);return filename,len(rows)
def desc(o):
    return o['kind']+' | Source period: '+o['valid_through']+' | Sources: '+', '.join(s['url'] for s in o['sources'])
def polygon(parent,rings):
    g=sub(parent,'Polygon');sub(g,'tessellate',1);sub(g,'altitudeMode','clampToGround')
    for i,ring in enumerate(rings):
        edge=sub(g,'outerBoundaryIs' if i==0 else 'innerBoundaryIs');lr=sub(edge,'LinearRing')
        pts=[]
        for x,y,*_ in ring:
            p.xy(y,x);pts.append(f'{x:.7f},{y:.7f},0')
        sub(lr,'coordinates',' '.join(pts))
def grid_styles(d):
    for i,c in enumerate(COLORS):
        s=sub(d,'Style',id='grid'+str(i));ls=sub(s,'LineStyle');sub(ls,'color','70808080');sub(ls,'width',.5);ps=sub(s,'PolyStyle');sub(ps,'color','a0'+c[2:]);sub(ps,'outline',1)
def grid_folder(d,key):
    o,_=p.load('obis_'+key);rows=o['rows'];a=min(math.log10(r['value']) for r in rows);b=max(math.log10(r['value']) for r in rows)
    f=sub(d,'Folder');sub(f,'name',o['taxon']+' historical grid');sub(f,'description',desc(o)+' | '+o['license']+' | OBIS (2026), IOC UNESCO, https://obis.org | contributors '+o['contributor_query']+' | Colors scaled separately for each taxon; use placemark labels for counts.')
    for q in rows:
        c=max(0,min(7,int((math.log10(q['value'])-a)/max(b-a,1e-12)*8)))
        m=sub(f,'Placemark');sub(m,'name',str(q['value'])+' indexed records');sub(m,'description',f"Historical cutoff {p.CUTOFF}; {q['value']} records aggregated in {o['width_deg']}° × {o['height_deg']}° cell. Not exact animal locations, abundance or habitat. Provider: OBIS (IOC UNESCO) {o['contributor_query']}");sub(m,'styleUrl','#grid'+str(c))
        x,X,y,Y=q['west'],q['east'],q['south'],q['north'];polygon(m,[[(x,y),(X,y),(X,Y),(x,Y),(x,y)]])
    return len(rows)
def export_grids(filename,title,keys):
    r,d=doc(title,'OBIS historical aggregated noncommercial research. Grid polygons are statistical reporting cells, not biological range, tracks or protection boundaries. Source-level credits and licenses included in source package. No individual records, nesting or live wildlife positions.');grid_styles(d)
    count=sum(grid_folder(d,k) for k in keys);extras={}
    # Include exact reconciled attribution atomically in the individual KMZ.
    for k in keys:
        o,_=p.load('obis_'+k)
        if 'contributors' in o:extras['credits_'+k+'.json']=json.dumps(o['contributors'],ensure_ascii=False,separators=(',',':')).encode()
    output(OUT/filename,r,True,extras)
    return filename,count
def export_ca():
    o,_=p.load('ca_mpa');name='california_mpa_boundaries.kmz';r,d=doc('NOAA California MPA visualization boundaries',desc(o)+' | Public domain; generalized, topology-repaired, not legal boundary or navigation.');grid_styles(d)
    for q in o['rows']:
        m=sub(d,'Placemark');sub(m,'name',q['name']);sub(m,'styleUrl','#grid3');sub(m,'description',f"NOAA 2023 inventory | site {q['id']} | source marine area {q['value']} km² | display simplified, not used for area measurement.")
        g=q['geometry'];polys=[g['coordinates']] if g['type']=='Polygon' else g['coordinates'];mg=sub(m,'MultiGeometry')
        for a in polys:polygon(mg,a)
    output(OUT/name,r,True);return name,len(o['rows'])
def generate():
    out=[]
    for k,fn in [('global','biodiversity_global'),('india','biodiversity_india'),('karnataka','biodiversity_karnataka'),('coral','coral_occurrence_grid'),('cetacea','cetacean_occurrence_grid'),('turtle','sea_turtle_occurrence_grid'),('fish','fish_occurrence_grid')]:
        out.append(export_grids(fn+'.kmz',fn.replace('_',' ').title(),[k]))
    out.append(export_grids('seagrass_occurrence_grids.kmz','Selected seagrass taxonomic reporting grids',['seagrass_zoster','seagrass_cym','seagrass_pos','seagrass_hal']))
    o,_=p.load('mpa_coverage');y=int(o['valid_through']);rows=[dict(**r,**o['countries'][r['code']],name=o['countries'][r['code']]['country']) for r in o['rows'] if r['year']==y and r['code']!='WLD'];out.append(export_points('marine_protected_coverage.kmz','Country marine-protection coverage (reference coordinates)',rows,'%',desc(o)+' | Country reference points only; not MPA polygons.',range_=(0,100)))
    q,_=p.load('us_mpa');out.append(export_points('us_mpa_sites.kmz','NOAA US MPA inventory reference sites',q['rows'],q['unit'],desc(q)+' | No inference of current legal status or animal locations.',log=True))
    out.append(export_ca())
    q,_=p.load('reef_stations');rows=[dict(**r,value=r['stress_code']) for r in q['rows']];out.append(export_points('coral_heat_stress.kmz','NOAA Coral Reef Watch regional heat stress',rows,'category code',desc(q)+' | Satellite derived heat stress; not confirmed bleaching.',q['valid_through'],range_=(0,7)))
    q,_=p.load('gmw_v4');rows=[dict(r,lat=o['countries'][r['code']]['lat'],lon=o['countries'][r['code']]['lon'],value=r['area_km2']) for r in q['rows'] if r['code'] in o['countries']];out.append(export_points('mangrove_country_extent.kmz','GMW v4.0.19 country mangrove extent indicators',rows,'km²',desc(q)+' | Country reference points, not mangrove boundaries. Remapped 2020 baseline.',log=True))
    for live in (False,True):
        r,d=doc('COASTAL-V1.0M Marine Biodiversity','Historical reporting grids and separate conservation source datasets. No live wildlife tracking.')
        for f,c in out:
            nl=sub(d,'NetworkLink');sub(nl,'name',f.replace('_',' ').replace('.kmz',''));sub(nl,'visibility',0);l=sub(nl,'Link');sub(l,'href',('https://raw.githubusercontent.com/gdnaren14/global-earth-streamlit-naren/main/google_earth/coastal_v10m/' if live else '')+f)
            if live:sub(l,'refreshMode','onInterval');sub(l,'refreshInterval',3600)
        output(OUT/('live_network.kml' if live else 'local_index.kml'),r)
    return out
if __name__=='__main__':
    for x in generate():print(*x)
