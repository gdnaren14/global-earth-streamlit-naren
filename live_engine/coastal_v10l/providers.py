"""Validated public-source snapshots. Failed acquisition never replaces good data."""
from pathlib import Path
from datetime import datetime, timezone, timedelta
from urllib.request import Request, urlopen
from urllib.parse import quote
import hashlib,json,math,os,re,tempfile,csv,io
import numpy as np
ROOT=Path(__file__).resolve().parents[2]; DATA=ROOT/'data/coastal_v10l'; ARCH=DATA/'archive'
WB='https://api.worldbank.org/v2/'
INDICATORS={'capture':'ER.FSH.CAPT.MT','aquaculture':'ER.FSH.AQUA.MT'}
COUNTRIES=WB+'country?format=json&per_page=400'
SST='https://www.ncei.noaa.gov/data/sea-surface-temperature-optimum-interpolation/v2.1/access/avhrr/'
WOA='https://www.ncei.noaa.gov/data/oceans/woa/WOA23/DATA/oxygen/netcdf/all/1.00/woa23_all_o00_01.nc'
CHL='https://coastwatch.noaa.gov/erddap/'
INFO=CHL+'info/noaacwN20VIIRSchlaDaily/index.json'
def utcnow(): return datetime.now(timezone.utc)
def sha(b):return hashlib.sha256(b).hexdigest()
def canonical(o):return json.dumps(o,sort_keys=True,ensure_ascii=False,allow_nan=False,separators=(',',':')).encode()
def source(url,raw):return {'url':url,'sha256':sha(raw),'retrieved_utc':utcnow().isoformat()}
def download(url,limit=12_000_000):
    with urlopen(Request(url,headers={'User-Agent':'GlobalEarthDigitalTwin/COASTAL-V1.0L'}),timeout=35) as r:b=r.read(limit+1)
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
def wb_url(kind):return WB+'country/all/indicator/'+INDICATORS[kind]+'?format=json&date=1960:'+str(utcnow().year)+'&per_page=20000'
def api_rows(raw):
    a=json.loads(raw)
    if not isinstance(a,list) or len(a)!=2 or int(a[0]['pages'])!=1 or int(a[0]['total'])!=len(a[1]):raise ValueError('Incomplete World Bank API page')
    return a[0],a[1]
def parse_wb(raw,countries,kind,sources):
    h,rows=api_rows(raw);_,cs=api_rows(countries);cn={}
    for c in cs:
        if c['region']['value']=='Aggregates':continue
        if not re.fullmatch('[A-Z0-9]{3}',c['id']):continue
        try:y,x=xy(c['latitude'],c['longitude'])
        except (ValueError,TypeError):y=x=None
        cn[c['id']]={'country':c['name'],'lat':y,'lon':x}
    out=[];seen=set()
    for r in rows:
        if r['indicator']['id']!=INDICATORS[kind]:raise ValueError('Unexpected indicator')
        code=r['countryiso3code']
        if code not in cn and code!='WLD':continue
        if r['value'] is None:continue
        year=int(r['date']);v=float(r['value'])
        if not 1960<=year<=utcnow().year or not math.isfinite(v) or v<0:raise ValueError('Invalid annual value')
        if (code,year) in seen:raise ValueError('Duplicate annual record')
        seen.add((code,year));out.append({'code':code,'year':year,'value':v})
    if len(out)<3000 or not any(r['code']=='WLD' for r in out):raise ValueError('Incomplete fisheries data')
    cn['WLD']={'country':'World (provider aggregate)','lat':None,'lon':None}
    return dict(kind='FAO via World Bank annual '+kind+' production (marine AND inland; not marine only)',unit='metric tonnes',rows=out,countries=cn,valid_through=str(max(r['year'] for r in out)),provider_revision=h.get('lastupdated'),sources=sources)
def parse_sst(raw,day,url):
    from netCDF4 import Dataset
    with Dataset('memory.nc',memory=raw) as d:
        if d.time_coverage_start[:10]!=day or d['sst'].units.lower()!='celsius':raise ValueError('SST metadata mismatch')
        lat=np.asarray(d['lat'][:]); lon=(np.asarray(d['lon'][:])+180)%360-180
        v=np.ma.filled(d['sst'][0,0],np.nan)
        if v.shape!=(720,1440):raise ValueError('SST grid shape')
        # Sample native 0.25° in Karnataka-region; 2° elsewhere. Missing not interpolated.
        regions={}
        for region in ('global','india','karnataka'):
            if region=='global':yi=np.arange(0,len(lat),8);xi=np.arange(0,len(lon),8)
            elif region=='india':yi=np.where((lat>=5)&(lat<=26))[0][::2];xi=np.where((lon>=65)&(lon<=98))[0][::2]
            else:yi=np.where((lat>=11)&(lat<=17))[0];xi=np.where((lon>=69)&(lon<=76))[0]
            rows=[]
            for i in yi:
                for j in xi:
                    z=float(v[i,j])
                    if not math.isfinite(z):continue
                    if not -3<=z<=45:raise ValueError('SST physical range')
                    rows.append(dict(lat=float(lat[i]),lon=float(lon[j]),value=round(z,3)))
            if not rows:raise ValueError('Empty SST region')
            regions[region]={'rows':rows,'requested_cells':int(len(yi)*len(xi)),'missing_cells':int(len(yi)*len(xi)-len(rows))}
        status='preliminary' if 'preliminary' in d.id else 'final'
    return dict(kind='NOAA OISST v2.1 blended Level-4 daily SST analysis ('+status+')',unit='°C',valid_through=day,regions=regions,sources=[source(url,raw)])
def sst_url(day,preliminary=True):
    s=day.replace('-','');return SST+s[:6]+'/oisst-avhrr-v02r01.'+s+('_preliminary' if preliminary else '')+'.nc'
def parse_oxygen(raw):
    from netCDF4 import Dataset
    with Dataset('memory.nc',memory=raw) as d:
        if '1965-2022' not in d.title or d['o_an'].units!='micromoles_per_kilogram':raise ValueError('WOA metadata mismatch')
        lat=np.asarray(d['lat'][:]);lon=np.asarray(d['lon'][:]);depth=np.asarray(d['depth'][:])
        layers={}
        for dep in (0,50,100,200,500,1000):
            k=int(np.where(depth==dep)[0][0]); vals=np.ma.filled(d['o_an'][0,k],np.nan)
            for region in ('global','india','karnataka'):
                if region=='global':yi=np.arange(0,len(lat),2);xi=np.arange(0,len(lon),2)
                elif region=='india':yi=np.where((lat>=4)&(lat<=26))[0];xi=np.where((lon>=65)&(lon<=98))[0]
                else:yi=np.where((lat>=11)&(lat<=17))[0];xi=np.where((lon>=69)&(lon<=76))[0]
                rows=[]
                for i in yi:
                    for j in xi:
                        z=float(vals[i,j])
                        if not math.isfinite(z):continue
                        if not 0<=z<=650:raise ValueError('Oxygen outside valid range')
                        rows.append(dict(lat=float(lat[i]),lon=float(lon[j]),value=round(z,3)))
                layers[f'{region}_{dep}']={'rows':rows,'requested_cells':int(len(yi)*len(xi)),'missing_cells':int(len(yi)*len(xi)-len(rows))}
    return dict(kind='NOAA World Ocean Atlas 2023 objectively analyzed annual climatological dissolved oxygen (1965–2022; not live)',unit='µmol/kg',valid_through='2022',depths=[0,50,100,200,500,1000],layers=layers,sources=[source(WOA,raw)])
def chl_url(region,stamp):
    (y,sy,y2),(x,sx,x2)={'global':((70,80,-70),(-179,80,179)),'karnataka':((15.5,2,12),(72,2,75.5))}[region]
    return CHL+'griddap/noaacwN20VIIRSchlaDaily.csv?'+quote(f'chlor_a[({stamp})][(0)][({y}):{sy}:({y2})][({x}):{sx}:({x2})]',safe='[]():,')
def parse_chl(raw,region,stamp,sources):
    r=csv.DictReader(io.StringIO(raw.decode()));units=next(r)
    if units['chlor_a'].strip()!='mg m^-3':raise ValueError('Chlorophyll unit mismatch')
    rows=[];seen=set()
    for q in r:
        if q['time']!=stamp:raise ValueError('Date mismatch')
        y,x=xy(q['latitude'],q['longitude']);k=(y,x)
        if k in seen:raise ValueError('Duplicate cell')
        seen.add(k)
        try:v=float(q['chlor_a'])
        except ValueError:
            if q['chlor_a'].strip() not in ('','NaN','nan','null'):raise
            continue
        if not math.isfinite(v):continue
        if not 0<=v<=100000:raise ValueError('Invalid chlorophyll')
        rows.append(dict(lat=y,lon=x,value=v,time=stamp))
    if len(rows)<10:raise ValueError('No valid chlorophyll map')
    # Provider coordinates must stay in the requested window.
    box={'global':(-71,71,-180,180),'karnataka':(11.9,15.6,71.9,75.6)}[region]
    if any(not(box[0]<=r['lat']<=box[1] and box[2]<=r['lon']<=box[3]) for r in rows):raise ValueError('Chlorophyll coordinates out of requested window')
    return dict(kind='NOAA-20 VIIRS Level-3 daily chlorophyll satellite retrieval; unfilled gaps',unit='mg m^-3',rows=rows,valid_through=stamp,requested_cells=len(seen),missing_cells=len(seen)-len(rows),region=region,sources=sources)
def refresh_wb(kind):
    u=wb_url(kind);r=download(u);c=download(COUNTRIES);o=parse_wb(r,c,kind,[source(u,r),source(COUNTRIES,c)]);retain(kind,o);return o
def refresh_sst():
    for delta in range(1,9):
        day=(utcnow()-timedelta(days=delta)).date().isoformat()
        for pre in (True,False):
            u=sst_url(day,pre)
            try:b=download(u,8_000_000);o=parse_sst(b,day,u);retain('sst',o);return o
            except Exception as e:last=e
    raise RuntimeError('No recent validated OISST: '+str(last))
def refresh_chl(region):
    raw=download(INFO);meta=json.loads(raw)['table']['rows']
    stamp=next(r[-1] for r in meta if r[1]=='NC_GLOBAL' and r[2]=='time_coverage_end')
    stamp=datetime.fromisoformat(stamp.replace('Z','+00:00')).strftime('%Y-%m-%dT%H:%M:%SZ')
    if stamp[:10]>utcnow().date().isoformat():raise ValueError('Future chlorophyll')
    u=chl_url(region,stamp);b=download(u);o=parse_chl(b,region,stamp,[source(INFO,raw),source(u,b)]);retain('chl_'+region,o);return o
