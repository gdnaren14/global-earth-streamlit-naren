"""Validated public-source snapshots. Failed acquisition never replaces good data."""
from pathlib import Path
from datetime import datetime, timezone, timedelta
from urllib.request import Request, urlopen
from urllib.parse import urlencode, urljoin
from html.parser import HTMLParser
from .xlsx_reader import xlsx
import hashlib,json,math,os,re,tempfile,csv,io
import numpy as np
ROOT=Path(__file__).resolve().parents[2]; DATA=ROOT/'data/coastal_v10m'; ARCH=DATA/'archive'
WB='https://api.worldbank.org/v2/'
def utcnow(): return datetime.now(timezone.utc)
def sha(b):return hashlib.sha256(b).hexdigest()
def canonical(o):return json.dumps(o,sort_keys=True,ensure_ascii=False,allow_nan=False,separators=(',',':')).encode()
def source(url,raw):return {'url':url,'sha256':sha(raw),'retrieved_utc':utcnow().isoformat()}
def download(url,limit=12_000_000,timeout=35):
    with urlopen(Request(url,headers={'User-Agent':'GlobalEarthDigitalTwin/COASTAL-V1.0M'}),timeout=timeout) as r:b=r.read(limit+1)
    if not 0<len(b)<=limit:raise ValueError('Invalid response size')
    return b
def save(path,o):
    path.parent.mkdir(parents=True,exist_ok=True); b=canonical({'payload':o,'sha256':sha(canonical(o))})
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:f.write(b);name=f.name
    os.replace(name,path)
def read(path):
    q=json.loads(path.read_bytes());o=q['payload']
    if sha(canonical(o))!=q['sha256']:raise ValueError('Snapshot checksum mismatch')
    return o
def load(name):
    if not re.fullmatch('[a-z0-9_]+',name):raise ValueError('Unsupported dataset key')
    for folder,mode in [(DATA/'latest','Refreshed provider snapshot'),(ARCH,'Bundled dated archive')]:
        try:return read(folder/(name+'.json')),mode
        except (OSError,ValueError,KeyError,TypeError):continue
    raise FileNotFoundError(name)
def retain(name,o):
    try:old,_=load(name)
    except FileNotFoundError:old=None
    if old and o['valid_through']<old['valid_through']:raise ValueError('Provider date rollback')
    save(DATA/'latest'/(name+'.json'),o)
def xy(y,x):
    y,x=float(y),float(x)
    if not math.isfinite(y+x) or not -90<=y<=90 or not -180<=x<=180:raise ValueError('Invalid coordinate')
    return y,x
OBIS='https://api.obis.org/v3/'
CUTOFF='2020-12-31'
LICENSES='https://obis-open-data.s3.amazonaws.com/licenses.tsv'
WB_COUNTRIES=WB+'country?format=json&per_page=400'
INDICATOR='ER.MRN.PTMR.ZS'
WB_URL=WB+'country/all/indicator/'+INDICATOR
WINDOWS={'india':(65,98,4,26),'karnataka':(69,76,11,17)}
TAXA={'coral':'Scleractinia','cetacea':'Cetacea','turtle':'Chelonioidea','seagrass_zoster':'Zosteraceae','seagrass_cym':'Cymodoceaceae','seagrass_pos':'Posidoniaceae','seagrass_hal':'Halophila','fish':'Actinopterygii'}
GRID_KEYS=('global','india','karnataka',*TAXA)
MIN_COUNT=10
def params(key):
    if key not in GRID_KEYS:raise ValueError('Unsupported aggregation')
    q={'enddate':CUTOFF}
    if key in WINDOWS:
        x,X,y,Y=WINDOWS[key];q={'geometry':f'POLYGON(({x} {y},{X} {y},{X} {Y},{x} {Y},{x} {y}))',**q}
    if key in TAXA:q={'scientificname':TAXA[key],**q}
    return q
def obis_url(key,endpoint='grid'):
    if endpoint not in ('grid','stats','datasets','years'):raise ValueError('Unsupported endpoint')
    path={'grid':'occurrence/grid/'+('3' if key in WINDOWS else '2'),'stats':'statistics','datasets':'dataset','years':'statistics/years'}[endpoint]
    return OBIS+path+'?'+urlencode(params(key))
def integer(v):
    if isinstance(v,bool) or not isinstance(v,int) or v<0:raise ValueError('Invalid non-negative integer')
    return v
def parse_grid(raw,key,sources,stats=None):
    r=json.loads(raw)
    if r.get('type')!='FeatureCollection' or not 0<len(r['features'])<100000:raise ValueError('Invalid grid response')
    w,h=(1.40625,1.40625) if key in WINDOWS else (11.25,5.625)
    seen=set();rows=[];suppressed=0;excluded=0;total=0
    for f in r['features']:
        g=f['geometry']
        if g['type']!='Polygon' or len(g['coordinates'])!=1:raise ValueError('Only rectangular aggregate cells allowed')
        ring=g['coordinates'][0]
        if len(ring)!=5 or ring[0]!=ring[-1]:raise ValueError('Invalid grid rectangle')
        points=[xy(v[1],v[0]) for v in ring];y,Y=min(a for a,b in points),max(a for a,b in points);x,X=min(b for a,b in points),max(b for a,b in points)
        corners={(y,x),(y,X),(Y,x),(Y,X)}
        if set(points)!=corners or abs(X-x-w)>1e-5 or abs(Y-y-h)>1e-5:raise ValueError('Unexpected grid resolution')
        ident=(x,y)
        if ident in seen:raise ValueError('Duplicate grid rectangle')
        seen.add(ident);n=integer(f['properties']['n']);total+=n
        if key in WINDOWS:
            a,b,c,d=WINDOWS[key]
            if X<a or x>b or Y<c or y>d:raise ValueError('Region mismatch')
        if n<MIN_COUNT:suppressed+=1;excluded+=n;continue
        rows.append(dict(west=x,east=X,south=y,north=Y,lat=(y+Y)/2,lon=(x+X)/2,value=n))
    if not rows:raise ValueError('No releasable cells')
    if stats is not None:
        if integer(stats['records'])!=total:raise ValueError('Grid/statistics count mismatch')
        for k in ('species','taxa','datasets','specieslevel'):integer(stats[k])
        if stats['yearrange'][1]>2020:raise ValueError('Provider returned observations past historical cutoff')
    return dict(kind='OBIS aggregated historical occurrence-record counts, not animal locations/density or abundance',key=key,taxon=TAXA.get(key,'All indexed taxa'),rows=sorted(rows,key=lambda c:(c['south'],c['west'])),unit='occurrence records',valid_through=CUTOFF,provider_cell_count=len(seen),suppressed_cells=suppressed,suppressed_record_total=excluded,grid_record_total=total,width_deg=w,height_deg=h,min_records=MIN_COUNT,statistics=stats or {},license='Research/noncommercial: OBIS aggregate includes CC BY-NC source datasets; contributor credits must be retained.',contributor_query=obis_url(key,'datasets'),sources=sources)
def parse_years(raw,sources):
    rows=json.loads(raw);decades={};seen=set()
    for r in rows:
        yr=integer(r['year']);n=integer(r['records'])
        if not 1000<=yr<=2020 or yr in seen:raise ValueError('Invalid historical year')
        seen.add(yr);d=(yr//10)*10;decades[d]=decades.get(d,0)+n
    if not decades:raise ValueError('No historical turtle records')
    return dict(kind='OBIS Chelonioidea historical occurrence record totals per decade; not population trends or individual migration tracks',unit='records',valid_through=CUTOFF,rows=[dict(decade=k,value=v) for k,v in sorted(decades.items()) if v>=MIN_COUNT],suppressed_decades=sum(v<MIN_COUNT for v in decades.values()),record_total=sum(decades.values()),sources=sources,contributor_query=obis_url('turtle','datasets'),license='Noncommercial research only, retain OBIS contributor credit')
def api_rows(raw):
    a=json.loads(raw)
    if not isinstance(a,list) or len(a)!=2 or int(a[0]['pages'])!=1 or int(a[0]['total'])!=len(a[1]):raise ValueError('Incomplete World Bank response')
    return a[0],a[1]
def mpa_url():return WB_URL+f'?format=json&date=1990:{utcnow().year}&per_page=20000'
def parse_wb(raw,country_raw,sources):
    h,rows=api_rows(raw);_,cs=api_rows(country_raw);countries={}
    for c in cs:
        if c['region']['value']=='Aggregates':continue
        try:y,x=xy(c['latitude'],c['longitude'])
        except (ValueError,TypeError):y=x=None
        countries[c['id']]=dict(country=c['name'],lat=y,lon=x)
    countries['WLD']=dict(country='World (provider aggregate)',lat=None,lon=None)
    seen=set();out=[]
    for r in rows:
        if r['indicator']['id']!=INDICATOR:raise ValueError('Unexpected indicator')
        code=r['countryiso3code']
        if code not in countries or r['value'] is None:continue
        yr=int(r['date']);v=float(r['value'])
        if not 1990<=yr<=utcnow().year or not math.isfinite(v) or not 0<=v<=100 or (code,yr) in seen:raise ValueError('Invalid coverage record')
        seen.add((code,yr));out.append(dict(code=code,year=yr,value=v))
    if len(out)<1000 or not any(r['code']=='IND' for r in out):raise ValueError('Insufficient coverage')
    return dict(kind='World Bank WDI ER.MRN.PTMR.ZS: marine protected areas (% of territorial waters), source Protected Planet WDPA/WD-OECM',countries=countries,rows=out,unit='%',valid_through=str(max(r['year'] for r in out)),provider_revision=h.get('lastupdated'),sources=sources,license='CC BY 4.0')
def parse_us(raw,count_raw,sources):
    a=json.loads(raw);n=integer(json.loads(count_raw)['count']);features=a['features']
    if a.get('exceededTransferLimit') or len(features)!=n:raise ValueError('US inventory incomplete')
    seen=set();rows=[]
    for f in features:
        p=f['attributes'];id=p['Site_ID'];y,x=xy(p['Latitude'],p['Longitude']);v=p['AreaMar']
        if id in seen:raise ValueError('Duplicate MPA site ID')
        seen.add(id)
        if v is not None:
            v=float(v)
            if not math.isfinite(v) or v<0:raise ValueError('Invalid marine area')
        rows.append(dict(id=id,name=p['Site_Name'],state=p['State'],category=p.get('IUCNcat'),lat=y,lon=x,value=v))
    return dict(kind='NOAA MPA Inventory 2023 service: US publicly designated administrative sites, source reference coordinates; not site extents',rows=rows,unit='km² marine area',valid_through='2023 inventory',sources=sources,license='Public domain; not for navigation')
def parse_ca(raw,count_raw,sources):
    from shapely.geometry import shape,mapping,MultiPolygon
    from shapely import make_valid
    o=json.loads(raw);g=o['features'];n=integer(json.loads(count_raw)['count'])
    if o.get('type')!='FeatureCollection' or len(g)!=n:raise ValueError('California polygons incomplete')
    def pieces(s):
        if s.geom_type=='Polygon':return [s]
        if s.geom_type in ('MultiPolygon','GeometryCollection'):return [p for part in s.geoms for p in pieces(part)]
        return []
    rows=[];seen=set();repaired=0
    for f in g:
        p=f['properties'];id=p['Site_ID']
        if id in seen or p['State']!='CA':raise ValueError('Duplicate or wrong state boundary')
        seen.add(id);s=shape(f['geometry'])
        if not s.is_valid:s=make_valid(s);repaired+=1
        s=s.simplify(.005,preserve_topology=True);polys=pieces(s)
        if not polys:raise ValueError('Empty polygon after visualization simplification')
        q=MultiPolygon(polys) if len(polys)>1 else polys[0]
        x,y,X,Y=q.bounds
        if not -180<=x<=X<=180 or not -90<=y<=Y<=90:raise ValueError('Boundary coordinates out of range')
        v=p['AreaMar']
        if v is not None and (not math.isfinite(float(v)) or float(v)<0):raise ValueError('Invalid area')
        rows.append(dict(id=id,name=p['Site_Name'],category=p.get('IUCNcat'),value=v,geometry=mapping(q)))
    return dict(kind='NOAA MPA Inventory 2023 California administrative polygons, generalized for visualization at 0.005°; source area not recomputed',rows=rows,unit='km² marine area',valid_through='2023 inventory',repaired_geometries=repaired,sources=sources,license='Public domain; not for navigation or regulatory boundary determination')
def parse_contributors(raw,expected_records):
    d=json.loads(raw);rows=[];seen=set();total=0
    for r in d['results']:
        ident=r['id'];n=integer(r['records'])
        if ident in seen or not re.fullmatch(r'[0-9a-f-]{36}',ident):raise ValueError('Duplicate or invalid contributor ID')
        seen.add(ident);total+=n
        # Only attribution and licensing fields; never contact details or dataset bounding boxes.
        rows.append(dict(id=ident,title=r.get('title') or ident,citation=r.get('citation'),rights=r.get('intellectualrights'),url='https://obis.org/dataset/'+ident,records=n))
    if not rows or total!=expected_records:raise ValueError('Contributor record counts do not reconcile')
    return dict(declared_dataset_total=integer(d['total']),returned_dataset_count=len(rows),records=total,missing_rights=sum(not r['rights'] for r in rows),rows=sorted(rows,key=lambda r:r['id']))
def attach_credits(o,raw):
    o['contributors']=parse_contributors(raw,o['grid_record_total'])
    o['sources'].append(source(o['contributor_query'],raw));return o
def refresh_grid(key):
    u=obis_url(key);raw=download(u);sources=[source(u,raw)];stats=None
    if key in ('global','india','karnataka'):
        v=obis_url(key,'stats');b=download(v);stats=json.loads(b);sources.append(source(v,b))
    o=parse_grid(raw,key,sources,stats)
    # Exact same aggregated counts and statistics: retain reconciled archived attribution.
    try:old,_=load('obis_'+key)
    except FileNotFoundError:old=None
    if old and old.get('contributors') and old['rows']==o['rows'] and old['grid_record_total']==o['grid_record_total'] and old['statistics']==o['statistics']:
        o['contributors']=old['contributors'];o['sources'].extend(q for q in old['sources'] if q['url']==o['contributor_query'])
    else:
        credit_raw=download(o['contributor_query'],80_000_000,100);attach_credits(o,credit_raw)
    retain('obis_'+key,o);return o
def refresh_mpa():
    u=mpa_url();b=download(u);c=download(WB_COUNTRIES);o=parse_wb(b,c,[source(u,b),source(WB_COUNTRIES,c)]);retain('mpa_coverage',o);return o
def refresh_turtle_years():
    u=obis_url('turtle','years');b=download(u);o=parse_years(b,[source(u,b)])
    q,_=load('obis_turtle')
    if q['grid_record_total']==o['record_total'] and q.get('contributors'):
        o['contributors']=q['contributors'];o['sources'].extend(s for s in q['sources'] if s['url']==q['contributor_query'])
    else:
        c=download(o['contributor_query'],80_000_000,100);o['contributors']=parse_contributors(c,o['record_total']);o['sources'].append(source(o['contributor_query'],c))
    retain('turtle_decades',o);return o

REEF='https://www.coralreefwatch.noaa.gov/product/vs/data.php';STATIONS='https://coralreefwatch.noaa.gov/product/vs/CRW_RVS_Name_and_Marker_Location.xlsx'
STRESS={'No Stress':0,'Bleaching Watch':1,'Bleaching Warning':2,**{f'Bleaching Alert Level {i}':i+2 for i in range(1,6)}}
class ReefHTML(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True);self.rows=[];self.stack=[];self.text=[]
    def handle_starttag(self,tag,attrs):
        if tag=='tr':self.stack.append({'cells':[],'links':[],'cell':None})
        elif self.stack:
            r=self.stack[-1]
            if tag=='td':r['cell']=[]
            elif tag=='a':
                u=dict(attrs).get('href','')
                if u.endswith('.txt'):r['links'].append(u)
    def handle_data(self,s):
        self.text.append(s)
        if self.stack and self.stack[-1]['cell'] is not None:self.stack[-1]['cell'].append(s)
    def handle_endtag(self,tag):
        if self.stack:
            r=self.stack[-1]
            if tag=='td' and r['cell'] is not None:r['cells'].append(' '.join(''.join(r['cell']).split()));r['cell']=None
            elif tag=='tr':self.rows.append(self.stack.pop())
def parse_stations(raw_xlsx,raw_html,sources=None):
    sheet=xlsx(io.BytesIO(raw_xlsx))['Sheet1'];markers={}
    for row in sheet[2:]:
        y,x=xy(row['C'],row['B']);name=str(row['A']).strip()
        if name in markers:raise ValueError('Duplicate station name in workbook')
        markers[name]=dict(name=name,lat=y,lon=x)
    h=ReefHTML();h.feed(raw_html.decode('utf-8',errors='replace'))
    m=re.search(r'Latest Data Date:\s*([A-Za-z.]+\s+\d{1,2},\s*\d{4})',' '.join(h.text))
    if not m:raise ValueError('No provider date')
    day=datetime.strptime(m.group(1).replace('.',''),'%b %d, %Y').date().isoformat()
    res={}
    for row in h.rows:
        c=row['cells']
        if len(c)!=5 or len(row['links'])!=1 or c[1] not in STRESS:continue
        name=c[0].rstrip('*').strip()
        if name not in markers:raise ValueError('Unexpected station '+name)
        link=row['links'][0]
        if not re.fullmatch(r'data/[a-z0-9_]+\.txt',link):raise ValueError('Unexpected station file path')
        val=dict(**markers[name],stress=c[1],stress_code=STRESS[c[1]],date=day,data_url=urljoin(REEF,link))
        if name in res and res[name]!=val:raise ValueError('Conflicting overlapping station')
        res[name]=val
    if set(res)!=set(markers) or len(res)<200:raise ValueError('Incomplete station match')
    return dict(kind='NOAA CRW Regional Virtual Stations (regional satellite heat-stress summaries; not reef polygons)',rows=sorted(res.values(),key=lambda r:r['name']),valid_through=day,sources=sources or [])
def refresh_reef():
    b=download(STATIONS,1_000_000);c=download(REEF,5_000_000)
    o=parse_stations(b,c,[source(STATIONS,b),source(REEF,c)])
    if datetime.fromisoformat(o['valid_through']).date()>utcnow().date():raise ValueError('Future reef data date')
    retain('reef_stations',o);return o
