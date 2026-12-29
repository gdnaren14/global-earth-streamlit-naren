"""Validated public-source snapshots. Failed acquisition never replaces good data."""
from pathlib import Path
from datetime import datetime, timezone, timedelta
from urllib.request import Request, urlopen
from urllib.parse import urlencode, urljoin
from html.parser import HTMLParser
import hashlib,json,math,os,re,tempfile,csv,io
import numpy as np
ROOT=Path(__file__).resolve().parents[2]; DATA=ROOT/'data/coastal_v10n'; ARCH=DATA/'archive'
WB='https://api.worldbank.org/v2/'
def utcnow(): return datetime.now(timezone.utc)
def sha(b):return hashlib.sha256(b).hexdigest()
def canonical(o):return json.dumps(o,sort_keys=True,ensure_ascii=False,allow_nan=False,separators=(',',':')).encode()
def source(url,raw):return {'url':url,'sha256':sha(raw),'retrieved_utc':utcnow().isoformat()}
def download(url,limit=12_000_000,timeout=35):
    with urlopen(Request(url,headers={'User-Agent':'GlobalEarthDigitalTwin/COASTAL-V1.0N'}),timeout=timeout) as r:b=r.read(limit+1)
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
import netCDF4 as nc
from pathlib import Path
from datetime import date
from tempfile import TemporaryDirectory
WOA='https://www.ncei.noaa.gov/data/oceans/woa/WOA23/DATA'
WOA_KEYS={'nitrate':'n','phosphate':'p','silicate':'i','oxygen':'o'}
GLODAP='https://erddap.emodnet-physics.eu/erddap/griddap/GLODAPv2_2016b_MappedClimatologies.nc?'+','.join(v+'%5B0%5D%5B0:2:179%5D%5B0:2:359%5D' for v in ('pHts25p0','TAlk','TCO2'))
MOOR='https://data.pmel.noaa.gov/pmel/erddap/tabledap/all_pmel_co2_moorings.csv?station_id,longitude,latitude,time,SST,SSS,pCO2_sw,pCO2_air,pH_sw&time%3E=2024-01-01T00:00:00Z'
CARB={'ph':('pHts25p0','pH (total scale, 25 °C, 0 dbar)',(6.5,9.5)),'alkalinity':('TAlk','µmol/kg', (0,4000)),'dic':('TCO2','µmol/kg',(0,4000))}
RANGES={'nitrate':(0,100),'phosphate':(0,10),'silicate':(0,400),'oxygen':(0,600)}
DEPTHS=(0,50,100,200,500,1000)
REGION=(45,80,0,30)
CITATION_WOA='Reagan et al. (2024), World Ocean Atlas 2023, NOAA NCEI Accession 0270533'
CITATION_GLODAP='Lauvset et al. (2016), GLODAPv2 mapped climatology, doi:10.5194/essd-8-325-2016, EMODnet Physics ERDDAP mirror'
CITATION_MOOR='Sutton et al. (2019), NOAA PMEL Carbon Program, doi:10.5194/essd-11-421-2019'
def woa_url(key):
    c=WOA_KEYS[key]
    return f'{WOA}/{key}/netcdf/all/1.00/woa23_all_{c}00_01.nc'
def file_source(url,path):
    return dict(url=url,sha256=sha(Path(path).read_bytes()),retrieved_utc=utcnow().isoformat())
def masked_grid(a,bounds,decimals=3):
    a=np.ma.asarray(a,dtype=float).filled(np.nan)
    lo,hi=bounds
    valid=np.isfinite(a)
    # A provider fill value is already masked by netCDF4. Reject remaining invalid values.
    if np.any(valid & ((a<lo)|(a>hi))):raise ValueError(f'Values outside plausible range {bounds}')
    return [[round(float(v),decimals) if math.isfinite(v) else None for v in row] for row in a]
def grid_data(lat,lon,depths,values):
    lat=np.asarray(lat,dtype=float);lon=np.asarray(lon,dtype=float)
    if not len(lat) or not len(lon) or not np.all(np.isfinite(lat)) or not np.all(np.isfinite(lon)):
        raise ValueError('Invalid axes')
    if not np.all(np.diff(lat)>0) or not np.all(np.diff(lon)>0):raise ValueError('Unordered axes')
    if lat[0]<-90 or lat[-1]>90 or lon[0]<-180 or lon[-1]>180:raise ValueError('Coordinate range')
    if set(map(str,depths))!=set(values):raise ValueError('Depth mismatch')
    if any(len(a)!=len(lat) or any(len(r)!=len(lon) for r in a) for a in values.values()):raise ValueError('Grid shape mismatch')
    if not any(v is not None for a in values.values() for r in a for v in r):raise ValueError('Empty grid')
    return dict(lat=lat.tolist(),lon=lon.tolist(),depths=list(depths),values=values)
def parse_woa(path,key,src):
    c=WOA_KEYS[key]
    with nc.Dataset(path) as d:
        lat=np.asarray(d['lat'][:]);lon=np.asarray(d['lon'][:]);dep=np.asarray(d['depth'][:])
        v=d[c+'_an']
        if v.dimensions!=('time','depth','lat','lon') or v.units!='micromoles_per_kilogram':raise ValueError('Unexpected WOA structure or units')
        if not len(lat)==180 or not len(lon)==360 or not np.allclose(np.diff(lat),1) or not np.allclose(np.diff(lon),1):raise ValueError('Unexpected WOA grid')
        if '1965-2022' not in d.title:raise ValueError('Unexpected climatology period')
        def read_layer(z,yy,xx):
            ii=np.flatnonzero(dep==z)
            if len(ii)!=1:raise ValueError('Missing depth')
            return masked_grid(v[0,int(ii[0]),yy,xx],RANGES[key],3)
        g=grid_data(lat[::2],lon[::2],DEPTHS,{str(z):read_layer(z,slice(None,None,2),slice(None,None,2)) for z in DEPTHS})
        yy=np.flatnonzero((lat>=REGION[2])&(lat<=REGION[3]));xx=np.flatnonzero((lon>=REGION[0])&(lon<=REGION[1]))
        rd=[int(z) for z in dep if z<=1500] if key=='oxygen' else list(DEPTHS)
        region=grid_data(lat[yy],lon[xx],rd,{str(z):read_layer(z,yy,xx) for z in rd})
        title=d.title
    return dict(key=key,kind='Objectively analyzed annual climatology; not real-time observations',unit='µmol/kg',valid_through='2022-12-31',period='1965–2022',citation=CITATION_WOA,provider_title=title,sources=[src],global_grid=g,arabian_grid=region,resolution='Global display: 2° sampling of 1° provider grid. Arabian region: native 1°.')
def parse_carbonate(path,src):
    out={}
    with nc.Dataset(path) as d:
        lat=np.asarray(d['latitude'][:]);lon=np.asarray(d['longitude'][:]);dep=np.asarray(d['depth'][:])
        if list(dep)!=[0] or len(lat)!=90 or len(lon)!=180 or not np.allclose(np.diff(lat),2) or not np.allclose(np.diff(lon),2):raise ValueError('Unexpected GLODAP surface subset')
        for key,(var,unit,range_) in CARB.items():
            v=d[var]
            if v.dimensions!=('depth','latitude','longitude') or '1972-2013' not in v.time_period:raise ValueError('Unexpected GLODAP metadata')
            if key!='ph' and v.units!='micro-mol kg-1':raise ValueError('Unexpected GLODAP units')
            g=grid_data(lat,lon,[0],{'0':masked_grid(v[0],range_,4 if key=='ph' else 2)})
            out[key]=dict(key=key,unit=unit,kind='Historical mapped climatology, gap-filled provider analysis; not live',period='1972–2013 input; pH and DIC normalized to 2002' if key!='alkalinity' else '1972–2013 input',valid_through='2013-12-31',citation=CITATION_GLODAP,provider_title=v.long_name,sources=[src],global_grid=g,resolution='2° sampling of 1° GLODAPv2.2016b surface map; no depth interpolation.')
    return out
def nullable(s,lo,hi):
    if s in ('','NaN','nan','NULL',None):return None
    a=float(s)
    if not math.isfinite(a) or not lo<=a<=hi:raise ValueError('Invalid observation')
    return a
def parse_mooring(raw,src):
    reader=csv.DictReader(io.StringIO(raw.decode('utf-8-sig')))
    fields=['station_id','longitude','latitude','time','SST','SSS','pCO2_sw','pCO2_air','pH_sw']
    if reader.fieldnames!=fields:raise ValueError('Unexpected mooring CSV schema')
    units=next(reader)
    if units['time']!='UTC' or units['pCO2_sw']!='uatm' or units['pCO2_air']!='uatm':raise ValueError('Unexpected station units')
    accepted={};blocked=set();empty=0;duplicates=0
    for row in reader:
        sid=row['station_id']
        if not re.fullmatch(r'[A-Za-z0-9 _.\-/]{1,80}',sid):raise ValueError('Invalid station ID')
        lat,lon=xy(row['latitude'],row['longitude'])
        t=datetime.strptime(row['time'],'%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=timezone.utc)
        if t<datetime(2024,1,1,tzinfo=timezone.utc) or t>utcnow()+timedelta(days=1):raise ValueError('Invalid time')
        ident=(sid,row['time'],lat,lon)
        r=[sid,lon,lat,row['time'],nullable(row['SST'],-3,45),nullable(row['SSS'],0,45),nullable(row['pCO2_sw'],0,2500),nullable(row['pCO2_air'],0,2000),nullable(row['pH_sw'],6,10)]
        if not any(v is not None for v in r[6:]):
            empty+=1;continue
        if ident in blocked:continue
        if ident in accepted:
            duplicates+=1
            if accepted[ident]!=r:
                blocked.add(ident);del accepted[ident]
            continue
        accepted[ident]=r
    rows=list(accepted.values())
    if not rows:raise ValueError('No valid chemistry observations')
    rows.sort(key=lambda a:(a[0],a[3],a[1],a[2]))
    return dict(key='mooring',kind='Time-stamped NOAA PMEL mooring observations; provider archive may lag',unit='pCO₂ µatm; pH as reported by provider',valid_through=max(r[3] for r in rows),period=f'{min(r[3] for r in rows)} to {max(r[3] for r in rows)}',citation=CITATION_MOOR,sources=[src],columns=fields,rows=rows,empty_rows_excluded=empty,duplicate_rows=duplicates,conflicting_keys_excluded=len(blocked))
def refresh_mooring():
    raw=download(MOOR,limit=20_000_000,timeout=90)
    payload=parse_mooring(raw,source(MOOR,raw));retain('mooring',payload);return payload
def rebuild_climatologies():
    with TemporaryDirectory() as tmp:
        for k in WOA_KEYS:
            u=woa_url(k);b=download(u,limit=110_000_000,timeout=180);f=Path(tmp)/k;f.write_bytes(b)
            o=parse_woa(f,k,source(u,b));retain(k,o)
        b=download(GLODAP,limit=10_000_000,timeout=120);f=Path(tmp)/'carbonate.nc';f.write_bytes(b)
        for k,o in parse_carbonate(f,source(GLODAP,b)).items():retain(k,o)
