"""Read checksum-verified archived data and refresh provider snapshots atomically."""
from pathlib import Path
from datetime import datetime,timezone
from urllib.request import Request,urlopen
from urllib.parse import quote,urljoin
from html.parser import HTMLParser
import csv,io,hashlib,json,math,os,tempfile,re
import numpy as np
from .xlsx_reader import xlsx
ROOT=Path(__file__).resolve().parents[2];DATA=ROOT/'data/coastal_v10j';ARCH=DATA/'archive'
BASE='https://coastwatch.noaa.gov/erddap/griddap/'
REEF='https://www.coralreefwatch.noaa.gov/product/vs/data.php';STATIONS='https://coralreefwatch.noaa.gov/product/vs/CRW_RVS_Name_and_Marker_Location.xlsx'
OLD={'chlorophyll':('noaacwNPPN20S3ASCIDINEOFDaily','chlor_a','mg m^-3'),'kd490':('noaacwNPPN20S3AkdSCIDINEOFDaily','kd_490','m^-1'),'spm':('noaacwNPPN20S3AspmSCIDINEOFDaily','spm','mg l-1')}
REGIONS={'india':[(25,1,5),(65,1,98)],'karnataka':[(15.5,1,12),(72,1,75.5)],'global':[(70,36,-70),(-179,36,179)]}
STRESS={'No Stress':0,'Bleaching Watch':1,'Bleaching Warning':2,**{f'Bleaching Alert Level {i}':i+2 for i in range(1,6)}}
def utcnow():return datetime.now(timezone.utc)
def sha(b):return hashlib.sha256(b).hexdigest()
def canonical(o):return json.dumps(o,sort_keys=True,ensure_ascii=False,allow_nan=False,separators=(',',':')).encode()
def source(url,b,when=None):return dict(url=url,sha256=sha(b),retrieved_utc=when or utcnow().isoformat())
def download(url,limit=8_000_000):
    with urlopen(Request(url,headers={'User-Agent':'GlobalEarthDigitalTwin/COASTAL-V1.0J'}),timeout=45) as r:b=r.read(limit+1)
    if not 0<len(b)<=limit:raise ValueError('Empty or oversized provider response')
    return b
def save(path,obj):
    path.parent.mkdir(parents=True,exist_ok=True);body=canonical(obj);wrapped=canonical(dict(sha256=sha(body),payload=obj))
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:f.write(wrapped);tmp=f.name
    os.replace(tmp,path)
def loadfile(path):
    e=json.loads(path.read_bytes());o=e['payload']
    if sha(canonical(o))!=e['sha256']:raise ValueError('Archive checksum mismatch')
    return o
def load(name):
    if not re.fullmatch('[a-z0-9_]+',name):raise ValueError('Invalid dataset name')
    for folder,label in ((DATA/'latest','Locally refreshed provider snapshot'),(ARCH,'Bundled dated archive')):
        path=folder/(name+'.json')
        if path.exists():
            try:return loadfile(path),label
            except (OSError,ValueError,KeyError):continue
    raise FileNotFoundError('No verified snapshot: '+name)
def coords(lat,lon):
    y,x=float(lat),float(lon)
    if not math.isfinite(y+x) or not -90<=y<=90 or not -180<=x<=180:raise ValueError('Bad coordinates')
    return y,x
def utc(t):
    d=datetime.fromisoformat(t.replace('Z','+00:00'))
    if d.tzinfo is None:raise ValueError('Missing timezone')
    return d.astimezone(timezone.utc)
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
        y,x=coords(row['C'],row['B']);name=str(row['A']).strip()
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
def parse_rvs(raw,expected,sources=None):
    lines=raw.decode().splitlines();name=lines[1].strip()
    if name!=expected:raise ValueError('Unexpected RVS name')
    y,x=coords(float(lines[7]),float(lines[4]))
    header=next(i for i,l in enumerate(lines) if l.startswith('YYYY MM DD'))
    out=[]
    for l in lines[header+1:]:
        a=l.split()
        if len(a)!=10:continue
        try:day=datetime(int(a[0]),int(a[1]),int(a[2])).date().isoformat()
        except ValueError:raise ValueError('Invalid RVS date')
        # Preserve real missing/fill through null, not substituted with zeros.
        vals=[float(v) for v in a[3:]]
        if not all(math.isfinite(v) for v in vals):raise ValueError('Non-finite RVS field')
        if not -2<=vals[2]<=45 or vals[5]<0 or not 0<=vals[6]<=7:continue
        # early products have no valid DHW/alert prior to provider first-valid dates.
        if day<'1985-03-31':continue
        out.append(dict(date=day,sst90_c=vals[2],ssta_c=vals[3],hotspot_c=vals[4],dhw_c_weeks=vals[5],alert_code=int(vals[6])))
    if len(out)<365 or len({r['date'] for r in out})!=len(out) or sorted(out,key=lambda r:r['date'])!=out:raise ValueError('Insufficient or unordered timeline')
    return dict(kind='NOAA CRW regional virtual station daily time series; hotspot percentile regional method',name=name,lat=y,lon=x,rows=out,valid_through=out[-1]['date'],sources=sources or [])
def parse_grid(raw,field,unit,kind,region,sources=None):
    lines=raw.decode().splitlines();r=csv.reader(lines);head=next(r);units=next(r)
    if not {'time','latitude','longitude',field}.issubset(head) or len(head)!=len(units):raise ValueError('Unexpected grid headers')
    if units[head.index(field)].strip()!=unit:raise ValueError('Unexpected scientific units: '+str(units))
    dates=set();seen=set();out=[];missing=0;bounds=[90,-90,180,-180]
    for row in r:
        if len(row)!=len(head):raise ValueError('Invalid grid row')
        x=dict(zip(head,row));t=utc(x['time']).strftime('%Y-%m-%dT%H:%M:%SZ');y,z=coords(x['latitude'],x['longitude']);key=(t,y,z)
        if key in seen:raise ValueError('Duplicate grid cell')
        seen.add(key);dates.add(t);bounds=[min(y,bounds[0]),max(y,bounds[1]),min(z,bounds[2]),max(z,bounds[3])]
        try:v=float(x[field])
        except ValueError:
            if x[field].strip() not in ('','NaN','nan','null'):raise
            v=float('nan')
        if not math.isfinite(v):missing+=1;continue
        if v<0 or v>100000:raise ValueError('Out of range grid value')
        out.append(dict(time=t,lat=y,lon=z,value=v))
    if not out or len(out)<10:raise ValueError('No usable grid values')
    return dict(kind=kind,field=field,unit=unit,region=region,rows=out,requested_cells=len(seen),missing_cells=missing,dates=sorted(dates),valid_through=max(dates),bounds=bounds,sources=sources or [])
def grid_url(key,region,day):
    ident,var,_=OLD[key];(y1,ys,y2),(x1,xs,x2)=REGIONS[region]
    return BASE+ident+'.csv?'+quote(f'{var}[({day})][(0)][({y1}):{ys}:({y2})][({x1}):{xs}:({x2})]',safe='[]():,')
def retain_latest(name,obj):
    try:prior,_=load(name)
    except FileNotFoundError:prior=None
    if prior and obj['valid_through']<prior['valid_through']:raise ValueError('Provider rollback rejected: '+name)
    save(DATA/'latest'/(name+'.json'),obj)
def refresh_reef():
    b=download(STATIONS,1_000_000);c=download(REEF,5_000_000)
    o=parse_stations(b,c,[source(STATIONS,b),source(REEF,c)])
    if datetime.fromisoformat(o['valid_through']).date()>utcnow().date():raise ValueError('Future reef data date')
    retain_latest('reef_stations',o);return o
def refresh_timeline(name,url):
    if name not in ('Lakshadweep, India','Maldives') or url not in ('https://www.coralreefwatch.noaa.gov/product/vs/data/lakshadweep.txt','https://www.coralreefwatch.noaa.gov/product/vs/data/maldives.txt','https://coralreefwatch.noaa.gov/product/vs/data/lakshadweep.txt','https://coralreefwatch.noaa.gov/product/vs/data/maldives.txt'):raise ValueError('Unsupported time series')
    b=download(url);o=parse_rvs(b,name,[source(url,b)])
    if datetime.fromisoformat(o['valid_through']).date()>utcnow().date():raise ValueError('Future station date')
    retain_latest('reef_lakshadweep' if 'Lakshadweep' in name else 'reef_maldives',o);return o
def load_pair():
    q=ARCH/'gmw_pair.npz';m=json.loads((ARCH/'gmw_pair.json').read_text())
    if sha(q.read_bytes())!=m['sha256']:raise ValueError('Mangrove raster checksum mismatch')
    with np.load(q,allow_pickle=False) as z:return {k:z[k] for k in z.files},m
RECENT_INFO='https://coastwatch.noaa.gov/erddap/info/noaacwN20VIIRSchlaDaily/index.json'
RECENT_ID='noaacwN20VIIRSchlaDaily'
def recent_url(region,day):
    ranges={'global':((70,80,-70),(-179,80,179)),'karnataka':((15.5,2,12),(72,2,75.5))}
    (y,sy,y2),(x,sx,x2)=ranges[region]
    return BASE+RECENT_ID+'.csv?'+quote(f'chlor_a[({day})][(0)][({y}):{sy}:({y2})][({x}):{sx}:({x2})]',safe='[]():,')
def recent_date(raw):
    info=json.loads(raw);rows=info['table']['rows']
    unit=next(r[-1] for r in rows if r[1]=='chlor_a' and r[2]=='units')
    if unit!='mg m^-3':raise ValueError('Unexpected NOAA chlorophyll metadata units')
    day=utc(next(r[-1] for r in rows if r[1]=='NC_GLOBAL' and r[2]=='time_coverage_end'))
    if day>utcnow():raise ValueError('Future product time')
    return day.strftime('%Y-%m-%dT%H:%M:%SZ')
def refresh_chl(region,metadata=None):
    raw=metadata if metadata is not None else download(RECENT_INFO,1_000_000);day=recent_date(raw)
    u=recent_url(region,day);b=download(u,3_000_000)
    o=parse_grid(b,'chlor_a','mg m^-3','NOAA-20 VIIRS Level-3 daily near-real-time chlorophyll retrieval (not gap-filled; missing/cloud/land omitted)',region,[source(RECENT_INFO,raw),source(u,b)])
    if o['dates']!=[day]:raise ValueError('Unexpected returned grid timestamp')
    y1,y2,x1,x2=o['bounds'];box={'global':(-71,71,-180,180),'karnataka':(11.9,15.6,71.9,75.6)}[region]
    if not box[0]<=y1<=y2<=box[1] or not box[2]<=x1<=x2<=box[3]:raise ValueError('Grid outside requested region')
    retain_latest('chl_recent_'+region,o);return o
