"""Validated public-source snapshots. Failed acquisition never replaces good data."""
from pathlib import Path
from datetime import datetime, timezone, timedelta
from urllib.request import Request, urlopen
from urllib.parse import urlencode, urljoin
from html.parser import HTMLParser
import hashlib,json,math,os,re,tempfile,csv,io
import numpy as np
ROOT=Path(__file__).resolve().parents[2]; DATA=ROOT/'data/coastal_v10o'; ARCH=DATA/'archive'
WB='https://api.worldbank.org/v2/'
def utcnow(): return datetime.now(timezone.utc)
def sha(b):return hashlib.sha256(b).hexdigest()
def canonical(o):return json.dumps(o,sort_keys=True,ensure_ascii=False,allow_nan=False,separators=(',',':')).encode()
def source(url,raw):return {'url':url,'sha256':sha(raw),'retrieved_utc':utcnow().isoformat()}
def download(url,limit=12_000_000,timeout=35):
    with urlopen(Request(url,headers={'User-Agent':'GlobalEarthDigitalTwin/COASTAL-V1.0O'}),timeout=timeout) as r:b=r.read(limit+1)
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
from datetime import date
import calendar
from concurrent.futures import ThreadPoolExecutor

CRW='https://www.star.nesdis.noaa.gov/pub/socd/mecb/crw/data/marine_heatwave/v1.0.1'
SST='https://www.ncei.noaa.gov/data/sea-surface-temperature-optimum-interpolation/v2.1/access/avhrr/'
INDEX_URLS={'roni':'https://www.cpc.ncep.noaa.gov/data/indices/RONI.ascii.txt','oni':'https://www.cpc.ncep.noaa.gov/data/indices/oni.ascii.txt','dmi':'https://psl.noaa.gov/data/timeseries/month/data/dmi.had.long.data'}
REGIONS={'Global':(-180,180,-90,90),'Arabian Sea':(45,78,5,30),'Bay of Bengal':(78,100,5,24)}
SEASONS=('DJF','JFM','FMA','MAM','AMJ','MJJ','JJA','JAS','ASO','SON','OND','NDJ')
FIELDS={'category':('CRW daily thermal anomaly category','category',(0,5)),'duration':('CRW standard ongoing event duration','days',(0,32767)),'uncertainty':('CRW period of uncertainty','days',(0,6)),'sst':('OISST sea surface temperature','°C',(-3,45)),'anomaly':('OISST daily SST anomaly','°C',(-12,12))}
CRW_CIT='NOAA Coral Reef Watch Daily Global 5km Satellite Marine Heatwave Watch v1.0.1; Hobday et al. 2016, doi:10.1016/j.pocean.2015.12.014; Hobday et al. 2018, doi:10.5670/oceanog.2018.205'
SST_CIT='NOAA NCEI OISST v2.1, doi:10.25921/RE9P-PT57; Huang et al. 2021, doi:10.1175/JCLI-D-20-0166.1'
def daily_urls(day,preliminary=True):
    d=date.fromisoformat(day);s=d.strftime('%Y%m%d')
    return {'category':f'{CRW}/category/nc/{d.year}/noaa-crw_mhw_v1.0.1_category_{s}.nc','duration':f'{CRW}/duration/cat01/gap02d/nc/{d.year}/noaa-crw_mhw_v1.0.1_duration-cat01-gap02d_{s}.nc','sst':f'{SST}{s[:6]}/oisst-avhrr-v02r01.{s}'+('_preliminary' if preliminary else '')+'.nc'}
def checked_date(d,day):
    t=nc.num2date(d['time'][0],d['time'].units,calendar=getattr(d['time'],'calendar','standard'))
    if t.strftime('%Y-%m-%d')!=day:raise ValueError('NetCDF time does not match requested day')
def grid_axes(d,dy,nlat,nlon):
    y=np.asarray(d['lat'][:],float);x=np.asarray(d['lon'][:],float)
    if len(y)!=nlat or len(x)!=nlon or not np.allclose(np.diff(y),dy,atol=.00003) or not np.allclose(np.diff(x),dy,atol=.00003):raise ValueError('Unexpected native source grid')
    return y,x
def masked_array(v,lo,hi):
    a=np.ma.asarray(v,dtype=float).filled(np.nan)
    if np.any(np.isfinite(a)&((a<lo)|(a>hi))):raise ValueError('Grid values outside documented range')
    return a
def pack(values,key):
    lo,hi=FIELDS[key][2];a=masked_array(values,lo,hi)
    if a.ndim!=2:raise ValueError('Grid not two dimensional')
    cast=int if key in ('category','duration','uncertainty') else lambda x:round(float(x),2)
    if key in ('category','duration','uncertainty') and np.any(np.isfinite(a)&(a!=np.floor(a))):raise ValueError('Noninteger categorical/duration field')
    return [[cast(v) if math.isfinite(v) else None for v in row] for row in a]
def parse_daily(day,raws,urls):
    """Co-located sampled center coordinates. CRW is not averaged; OISST and CRW are distinct products."""
    d0=date.fromisoformat(day)
    if d0>utcnow().date():raise ValueError('Future date')
    arrays={}
    with nc.Dataset('cat.nc',memory=raws['category']) as d:
        checked_date(d,day);y,x=grid_axes(d,.05,3600,7200)
        if 'Marine Heatwave Category' not in d.title:raise ValueError('Wrong CRW category product')
        yc,xc=y[2::5],x[2::5]
        v=d['heatwave_category']
        if v.dimensions!=('time','lat','lon'):raise ValueError('Category dimensions')
        cat=masked_array(v[0,2::5,2::5],0,5)
        mask=np.ma.asarray(d['mask'][0,2::5,2::5]).filled(255)
        cat[mask!=0]=np.nan;arrays['category']=cat
    with nc.Dataset('dur.nc',memory=raws['duration']) as d:
        checked_date(d,day);y,x=grid_axes(d,.05,3600,7200)
        if not np.allclose(y[2::5],yc) or not np.allclose(x[2::5],xc):raise ValueError('CRW coordinate mismatch')
        if 'Maximum 2 Consecutive Days In Gap Allowed' not in d.title:raise ValueError('Wrong standard duration product')
        mask=np.ma.asarray(d['mask'][0,2::5,2::5]).filled(255)
        for k,vn in [('duration','heatwave_duration'),('uncertainty','heatwave_uncertainty_period')]:
            v=d[vn]
            if v.dimensions!=('time','lat','lon'):raise ValueError('Duration field dimensions')
            a=masked_array(v[0,2::5,2::5],*FIELDS[k][2]);a[mask!=0]=np.nan;arrays[k]=a
    with nc.Dataset('sst.nc',memory=raws['sst']) as d:
        checked_date(d,day);y,x=grid_axes(d,.25,720,1440)
        order=np.argsort((x+180)%360-180);x=((x+180)%360-180)[order]
        if not np.allclose(y,yc,atol=.00003) or not np.allclose(x,xc,atol=.00003):raise ValueError('CRW/OISST coordinates are not co-located')
        if 'Optimum Interpolation Sea Surface Temperature' not in d.title:raise ValueError('Wrong SST product')
        status='Preliminary' if 'preliminary' in d.id.lower() else 'Final'
        if '1971-2000' not in d.references:raise ValueError('Unknown SST anomaly baseline')
        for k,vn in [('sst','sst'),('anomaly','anom')]:
            v=d[vn]
            if v.dimensions!=('time','zlev','lat','lon') or v.units!='Celsius':raise ValueError('SST schema or units changed')
            arrays[k]=masked_array(v[0,0],*FIELDS[k][2])[:,order]
    grids={}
    for r,(w,e,s,n) in REGIONS.items():
        if r=='Global':iy=np.arange(4,len(y),8);ix=np.arange(4,len(x),8)
        else:iy=np.flatnonzero((y>=s)&(y<=n));ix=np.flatnonzero((x>=w)&(x<=e))
        gr={k:pack(a[np.ix_(iy,ix)],k) for k,a in arrays.items()}
        if not all(any(v is not None for row in a for v in row) for a in gr.values()):raise ValueError('Empty region field')
        grids[r]=dict(lat=np.round(y[iy],3).tolist(),lon=np.round(x[ix],3).tolist(),values=gr,display_spacing_deg=2. if r=='Global' else .25)
    return dict(kind='Daily provider analyses, not forecasts',valid_through=day,sst_status=status,sst_anomaly_baseline='1971–2000 OISST',crw_method='CRW standard duration: minimum 5 consecutive nonzero category days; up to 2 gap days if followed by another qualifying event; uncertainty explicit',grids=grids,sources={k:source(urls[k],raws[k]) for k in raws},citations=[CRW_CIT,SST_CIT])
def day_key(day):
    return 'daily_'+date.fromisoformat(day).strftime('%Y%m%d')
def dates():
    days=set()
    for base in (ARCH,DATA/'latest'):
        for q in base.glob('daily_????????.json'):
            try:days.add(datetime.strptime(q.stem[6:],'%Y%m%d').date().isoformat())
            except ValueError:continue
    return sorted(days)
def daily(day=None):
    d=day or dates()[-1]
    return load(day_key(d))
def get_day(day):
    urls=daily_urls(day)
    # CRW independent products, OISST final preferred if available.
    def fetch(k):
        if k=='sst':
            for u in (daily_urls(day,False)['sst'],urls[k]):
                try:return k,download(u,limit=12_000_000,timeout=60),u
                except (OSError,ValueError):continue
            raise ValueError('No OISST file available')
        return k,download(urls[k],limit=15_000_000,timeout=60),urls[k]
    with ThreadPoolExecutor(max_workers=3) as ex:
        out=list(ex.map(fetch,urls))
    return parse_daily(day,{k:b for k,b,u in out},{k:u for k,b,u in out})
def refresh_daily():
    old=max(dates(),default='0000-00-00');last=None
    for days_ago in range(1,7):
        day=(utcnow().date()-timedelta(days=days_ago)).isoformat()
        if day<old:break
        try:
            o=get_day(day);retain(day_key(day),o)
            return o
        except (OSError,ValueError,RuntimeError,KeyError) as exc:last=exc
    raise RuntimeError(f'No common validated CRW/OISST day at or after {old}: {last}')
def parse_cpc(raw,key):
    lines=raw.decode('ascii').splitlines()
    if not lines or lines[0].split()!=({'roni':['SEAS','YR','ANOM'],'oni':['SEAS','YR','TOTAL','ANOM']}[key]):raise ValueError('CPC table schema changed')
    rows=[];seen=set()
    for line in lines[1:]:
        if not line.strip():continue
        parts=line.split()
        if len(parts)!=(3 if key=='roni' else 4):raise ValueError('CPC row shape')
        season,yr=parts[:2];year=int(yr);month=SEASONS.index(season)+1;when=date(year,month,1)
        v=float(parts[-1])
        if when>utcnow().date() or not math.isfinite(v) or not -8<=v<=8:raise ValueError('Invalid index reading')
        if when in seen:raise ValueError('Duplicate CPC date')
        seen.add(when);rows.append([when.isoformat(),round(v,3),season])
    if len(rows)<700:raise ValueError('Unexpectedly short CPC history')
    if rows!=sorted(rows):raise ValueError('Unordered CPC series')
    return rows
def parse_dmi(raw):
    lines=raw.decode('ascii').splitlines();start,end=map(int,lines[0].split())
    if not 1800<=start<=1900 or not start<=end<=utcnow().year:raise ValueError('DMI year range')
    rows=[]
    for yr,line in zip(range(start,end+1),lines[1:]):
        parts=line.split()
        if len(parts)!=13 or int(parts[0])!=yr:raise ValueError('DMI row shape/year')
        for m,s in enumerate(parts[1:],1):
            v=float(s)
            if v<=-999:continue
            when=date(yr,m,1)
            if when>utcnow().date() or not math.isfinite(v) or not -8<=v<=8:raise ValueError('Invalid DMI')
            rows.append([when.isoformat(),round(v,3)])
    if len(rows)<1000:raise ValueError('DMI archive incomplete')
    return rows
def parse_indices(raws,urls=INDEX_URLS):
    records={k:parse_cpc(raws[k],k) if k in ('roni','oni') else parse_dmi(raws[k]) for k in INDEX_URLS}
    return dict(kind='Published climate indices; season centered month for ONI/RONI',valid_through=max(v[-1][0] for v in records.values()),series=records,sources={k:source(urls[k],raws[k]) for k in records},latest={k:v[-1][0] for k,v in records.items()},notes={'roni':'CPC relative Oceanic Niño Index, ERSSTv6; operational NOAA index; no event declared by app','oni':'CPC Oceanic Niño Index, ERSSTv6 centered base periods; historical 5 consecutive overlapping seasons ≥0.5 or ≤−0.5 °C','dmi':'NOAA PSL HadISST1.1 western minus southeastern tropical Indian Ocean SST anomaly (°C); preliminary'})
def refresh_indices():
    with ThreadPoolExecutor(max_workers=3) as ex:
        raws=dict(zip(INDEX_URLS,ex.map(lambda u:download(u,limit=1_000_000,timeout=45),INDEX_URLS.values())))
    o=parse_indices(raws)
    try:
        old,_=load('indices')
        if any(o['latest'][k]<old['latest'][k] for k in o['latest']):raise ValueError('Component index date rollback')
    except FileNotFoundError:pass
    retain('indices',o);return o
RAIN_POINTS=((21,77),(21,83),(25,77),(25,83))
RAIN_CIT='NASA POWER Monthly API, corrected precipitation PRECTOTCORR derived from MERRA-2, https://power.larc.nasa.gov/docs/services/api/temporal/monthly/'
def power_urls(end_year=None):
    yr=end_year or utcnow().year-1
    return {f'point{i}':f'https://power.larc.nasa.gov/api/temporal/monthly/point?parameters=PRECTOTCORR&community=AG&longitude={x}&latitude={y}&start=1981&end={yr}&format=JSON' for i,(y,x) in enumerate(RAIN_POINTS)}
def parse_power(raws,urls):
    series={}
    for i,(lat,lon) in enumerate(RAIN_POINTS):
        k=f'point{i}';d=json.loads(raws[k])
        if d['type']!='Feature' or d['geometry']['type']!='Point':raise ValueError('Wrong POWER response')
        x,y,*_=d['geometry']['coordinates']
        if abs(x-lon)>1e-5 or abs(y-lat)>1e-5:raise ValueError('POWER coordinate mismatch')
        if d['parameters']['PRECTOTCORR']['units']!='mm/day' or 'MERRA2' not in d['header']['sources']:raise ValueError('Unexpected POWER precipitation units/source')
        missing=d['header']['fill_value'];q={}
        for key,v in d['properties']['parameter']['PRECTOTCORR'].items():
            if not re.fullmatch(r'\d{6}',key):raise ValueError('Unexpected month field')
            year,month=int(key[:4]),int(key[4:])
            if month==13 or v==missing:continue
            dt=date(year,month,1)
            if dt>utcnow().date() or year<1981 or not math.isfinite(v) or not 0<=v<=100:raise ValueError('Unexpected monthly rain rate')
            q[dt.isoformat()]=round(v*calendar.monthrange(year,month)[1],3)
        if len(q)<400:raise ValueError('Insufficient POWER history')
        series[k]=q
    common=sorted(set.intersection(*(set(v) for v in series.values())))
    if len(common)<400:raise ValueError('Incomplete common rainfall history')
    rows=[[m,round(sum(s[m] for s in series.values())/len(series),3)] for m in common]
    return dict(kind='NASA POWER corrected precipitation; unweighted mean of four central-India sampled coordinates (not all-India IMD)',valid_through=rows[-1][0],series=rows,unit='mm/month',points=[list(v) for v in RAIN_POINTS],point_series={k:[[m,v[m]] for m in sorted(v)] for k,v in series.items()},sources={k:source(urls[k],raws[k]) for k in series},citation=RAIN_CIT)
def refresh_rain():
    urls=power_urls()
    with ThreadPoolExecutor(max_workers=4) as ex:raws=dict(zip(urls,ex.map(lambda u:download(u,limit=1_000_000,timeout=60),urls.values())))
    o=parse_power(raws,urls);retain('rain',o);return o
def refresh_all():
    out={}
    for key,fn in [('Daily CRW/OISST',refresh_daily),('CPC/PSL climate indices',refresh_indices),('NASA POWER rainfall',refresh_rain)]:
        try:o=fn();out[key]={'ok':True,'detail':'Validated provider date '+o['valid_through']}
        except (OSError,ValueError,RuntimeError,KeyError,TypeError) as e:out[key]={'ok':False,'detail':str(e)}
    return out
