"""Bounded acquisition and validated snapshots. No synthetic data fallback."""
from pathlib import Path
from datetime import datetime,timezone,date,timedelta
from urllib.request import Request,urlopen
from urllib.parse import urlencode
from concurrent.futures import ThreadPoolExecutor
import hashlib, json, io, zipfile, math, os, tempfile, threading
import numpy as np
import pandas as pd
ROOT=Path(__file__).resolve().parents[2]
DATA=ROOT/'data/coastal_v10h'
STATIONS={'9414290':'San Francisco','8518750':'The Battery','1612340':'Honolulu','8724580':'Key West','8665530':'Charleston','9447130':'Seattle'}
NOAA='https://api.tidesandcurrents.noaa.gov/api/prod/datagetter'
PSMSL='https://psmsl.org/data/obtaining/rlr.monthly.data/rlr_monthly.zip'
SLA='https://coastwatch.noaa.gov/data/pub0015/coastwatch/rads/sla/rads_global_nrt_sla_latest.nc'
IOC='https://www.ioc-sealevelmonitoring.org/ssc/stationdetails.php?id=SSC-mang'
INCOIS='https://tsunami.incois.gov.in/TEWS/TGMap.jsp'
GLOBAL_REFERENCE_IDS={'1','10','12','65','78','150','155','157','196','638','1195','1222','1545'}
LOCK=threading.RLock();REFRESH=threading.Lock()
def utcnow(): return datetime.now(timezone.utc)
def sha(raw):return hashlib.sha256(raw).hexdigest()
def download(url,limit=45_000_000):
    with urlopen(Request(url,headers={'User-Agent':'GlobalEarthDigitalTwin/COASTAL-V1.0H'}),timeout=45) as r:b=r.read(limit+1)
    if not 0<len(b)<=limit:raise ValueError('Empty or oversized response')
    return b
def source(url,b,when=None):return {'url':url,'sha256':sha(b),'retrieved_utc':when or utcnow().isoformat()}
def noaa_url(code,product,start,end,interval='6'):
    if code not in STATIONS or product not in ('water_level','hourly_height','predictions'):raise ValueError('Unsupported station/product')
    a=dict(product=product,application='global_earth_coastal_twin',begin_date=start.strftime('%Y%m%d'),end_date=end.strftime('%Y%m%d'),datum='MSL',station=code,time_zone='gmt',units='metric',format='json')
    if product=='predictions':a['interval']=interval
    return NOAA+'?'+urlencode(a)
def coords(y,x):
    y,x=float(y),float(x)
    if not math.isfinite(y+x) or not -90<=y<=90 or not -180<=x<=180:raise ValueError('Invalid coordinates')
    return y,x
def parse_noaa(raw,code,product,start,end,interval='6'):
    p=json.loads(raw)
    if 'error' in p:raise ValueError('NOAA: '+str(p['error'].get('message','provider error')))
    pred=product=='predictions'; rows=[]; seen=set(); meta=p.get('metadata',{})
    if not pred:
        if meta.get('id')!=code:raise ValueError('Station mismatch')
        lat,lon=coords(meta['lat'],meta['lon'])
    step=60 if product=='hourly_height' or (pred and interval=='h') else 6
    for e in p['predictions' if pred else 'data']:
        t=datetime.strptime(e['t'],'%Y-%m-%d %H:%M').replace(tzinfo=timezone.utc)
        if not start<=t.date()<=end or t.minute%step or t in seen:raise ValueError('Invalid or duplicate NOAA time')
        seen.add(t)
        if not pred and t>utcnow():raise ValueError('Future observation')
        try:v=float(e['v'])
        except (TypeError,ValueError):continue
        if not np.isfinite(v) or not -20<=v<=20:continue
        flag=str(e.get('f',''));q='prediction' if pred else 'verified' if product=='hourly_height' or e.get('q')=='v' else 'preliminary' if e.get('q')=='p' else 'unknown'
        rows.append(dict(time=t.strftime('%Y-%m-%dT%H:%M:%SZ'),value_m=v,quality=q,flags=flag))
    if not rows:raise ValueError('No usable NOAA samples')
    rows.sort(key=lambda r:r['time'])
    return rows,({} if pred else dict(id=code,name=meta['name'],lat=lat,lon=lon,datum='NOAA station-local MSL'))
def noaa_bundle(code,raw_o,raw_p,start,obs_end,pred_end,product='water_level',interval='6',sources=None):
    obs,meta=parse_noaa(raw_o,code,product,start,obs_end,interval)
    pred,_=parse_noaa(raw_p,code,'predictions',start,pred_end,interval)
    return dict(kind='NOAA CO-OPS tide gauge observations and astronomical predictions',station=meta,observation_product=product,interval_minutes=60 if interval=='h' else 6,obs=obs,pred=pred,sources=sources or [],datum=meta['datum'],first_obs=obs[0]['time'],last_obs=obs[-1]['time'],last_prediction=pred[-1]['time'])
def fetch_station(code,end=None):
    end=end or utcnow().date();start=end-timedelta(days=2);pred_end=end+timedelta(days=3)
    u=noaa_url(code,'water_level',start,end);v=noaa_url(code,'predictions',start,pred_end)
    a,b=download(u,2_000_000),download(v,2_000_000)
    o=noaa_bundle(code,a,b,start,end,pred_end,sources=[source(u,a),source(v,b)])
    if len(o['obs'])<240 or not set(r['time'] for r in o['obs']).issubset(r['time'] for r in o['pred']):raise ValueError('Insufficient observations or prediction overlap')
    return o
def parse_catalog(raw):
    out=[];seen=set()
    for line in raw.decode('utf-8',errors='replace').splitlines():
        if not line.strip():continue
        f=[x.strip() for x in line.split(';')]
        if len(f)!=7:raise ValueError('Bad PSMSL catalogue format')
        code,y,x,name,country,station,flag=f;lat,lon=coords(y,x)
        if code in seen or not code.isdigit() or flag not in ('Y','N'):raise ValueError('Invalid catalogue row')
        seen.add(code);out.append(dict(id=code,name=name,lat=lat,lon=lon,country_code=country,station_code=station,attention=flag,india=country in ('500','540')))
    if len(out)<100:raise ValueError('Catalogue incomplete')
    return out
def parse_rlr(raw):
    rows=[];seen=set()
    for line in raw.decode('ascii').splitlines():
        if not line.strip():continue
        f=[x.strip() for x in line.split(';')]
        if len(f)!=4:raise ValueError('Bad PSMSL record')
        dy,v,missing,flag=f;dy=float(dy);year=int(dy);month=int(round((dy-year)*12+.5))
        if not 1<=month<=12 or not 1700<=year<=utcnow().year:raise ValueError('Invalid PSMSL month')
        key=f'{year:04}-{month:02}'
        if key in seen:raise ValueError('Duplicate PSMSL month')
        seen.add(key);v=int(v)
        if v==-99999:continue
        if not -20000<=v<=40000:raise ValueError('PSMSL value out of range')
        rows.append(dict(month=key,rlr_mm=v,missing_days=missing,flag=flag))
    return sorted(rows,key=lambda r:r['month'])
def parse_psmsl(raw,url=PSMSL,retrieved=None):
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        if len(z.infolist())>20000:raise ValueError('Large catalogue archive')
        cat=parse_catalog(z.read('rlr_monthly/filelist.txt'))
        selected=[s for s in cat if s['india'] or s['id'] in GLOBAL_REFERENCE_IDS]
        series={}
        for s in selected:
            p='rlr_monthly/data/'+s['id']+'.rlrdata'
            if z.getinfo(p).file_size>2_000_000:raise ValueError('Large station record')
            vals=parse_rlr(z.read(p))
            if vals:series[s['id']]=vals
        if '1423' not in series:raise ValueError('Mangaluru missing')
    return dict(kind='PSMSL RLR monthly means; historical station-local datum; not realtime',catalog=cat,series=series,sources=[source(url,raw,retrieved)],last_month=max(r['month'] for rs in series.values() for r in rs))
def parse_sla(raw,url=SLA):
    from netCDF4 import Dataset,num2date
    with Dataset('memory.nc',memory=raw) as ds:
        t=ds['time'];dt=num2date(t[:],t.units,getattr(t,'calendar','standard'))
        if len(dt)!=1:raise ValueError('Expected one SLA date')
        tm=dt[0].strftime('%Y-%m-%dT%H:%M:%SZ')
        if not date(2017,1,1)<=date.fromisoformat(tm[:10])<=utcnow().date():raise ValueError('Invalid SLA date')
        lat=np.array(ds['latitude'][:],float);lon=(np.array(ds['longitude'][:],float)+180)%360-180
        yi,xi=np.argsort(lat),np.argsort(lon);lat,lon=lat[yi],lon[xi]
        v=ds['sla']
        if v.units!='m':raise ValueError('Unexpected SLA units')
        z=np.ma.asarray(v[:],dtype=float).squeeze().filled(np.nan)[np.ix_(yi,xi)]
        if z.shape!=(len(lat),len(lon)) or not np.isfinite(lat).all() or not np.isfinite(lon).all() or np.any(np.diff(lat)<=0) or np.any(np.diff(lon)<=0):raise ValueError('Invalid SLA grid')
        rows=[]
        for grid,ys,xs in [('global',np.flatnonzero((lat>=-78)&(lat<=78))[::16],np.arange(len(lon))[::16]),('regional',np.flatnonzero((lat>=-20)&(lat<=30))[::2],np.flatnonzero((lon>=40)&(lon<=105))[::2])]:
            for i in ys:
                for j in xs:
                    if np.isfinite(z[i,j]) and abs(z[i,j])<=4:rows.append(dict(grid=grid,lat=float(lat[i]),lon=float(lon[j]),sla_m=round(float(z[i,j]),6),time=tm))
        if len(rows)<500:raise ValueError('SLA too sparse')
    return dict(kind='NOAA RADS gridded multi-mission altimetry SLA; sampled grid, not local tide-gauge datum',rows=rows,last_time=tm,sources=[source(url,raw)],native_deg=.25)
def atomic(path,raw):
    path.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd,'wb') as f:f.write(raw)
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)
def allowed(name):return name in ('psmsl','historical','altimetry','refresh_status') or name in {'tide_'+s for s in STATIONS}
def save(name,obj,folder):
    if not allowed(name):raise ValueError('Unknown dataset')
    payload=json.dumps(obj,allow_nan=False,separators=(',',':'),ensure_ascii=False).encode()
    # Single atomic envelope with canonical payload bytes and checksum: no two-file race.
    env={'sha256':sha(payload),'payload':payload.decode()}
    with LOCK:atomic(folder/(name+'.json'),json.dumps(env,ensure_ascii=False,separators=(',',':')).encode())
def load(name,archive_only=False):
    if not allowed(name):raise ValueError('Unknown dataset')
    with LOCK:
        for folder in (('archive',) if archive_only else ('latest','archive')):
            f=DATA/folder/(name+'.json')
            if f.exists():
                env=json.loads(f.read_text(encoding='utf-8'));raw=env['payload'].encode()
                if sha(raw)!=env['sha256']:raise ValueError('Checksum mismatch '+name)
                return json.loads(raw),folder
    raise FileNotFoundError(name)
def jobs(reference=False):
    j={'tide_'+s:(lambda s=s:fetch_station(s)) for s in STATIONS}
    j['altimetry']=lambda:parse_sla(download(SLA))
    if reference:j['psmsl']=lambda:parse_psmsl(download(PSMSL,45_000_000))
    return j
def freshness(obj):
    for k in ('last_obs','last_time','last_month'):
        if k in obj:return obj[k]
    return ''
def refresh(reference=False,names=None):
    if not REFRESH.acquire(blocking=False):return {'refresh':{'state':'busy'}}
    try:
        j=jobs(reference);names=list(j) if names is None else list(names)
        if set(names)-set(j):raise ValueError('Unsupported refresh dataset')
        result={}
        def run(n):
            try:
                o=j[n]()
                try:old,_=load(n)
                except FileNotFoundError:old=None
                if old and freshness(o)<freshness(old):raise ValueError('Rollback rejected')
                save(n,o,DATA/'latest')
                return n,{'state':'success','valid_through':freshness(o)}
            except Exception as e:return n,{'state':'failed; prior preserved if present','error':str(e)}
        # NOAA requests modest concurrent batches; no polling faster than schedule.
        with ThreadPoolExecutor(max_workers=3) as ex:result=dict(ex.map(run,names))
        save('refresh_status',dict(utc=utcnow().isoformat(),providers=result),DATA/'latest')
        return result
    finally:REFRESH.release()
