"""Validated dated scientific archives and a bounded marine forecast refresh."""
from pathlib import Path
from datetime import datetime,timezone
from urllib.parse import urlencode
from urllib.request import Request,urlopen
import csv,io,hashlib,json,math,os,tempfile
import numpy as np
ROOT=Path(__file__).resolve().parents[2]
DATA=ROOT/'data/coastal_v10i'
ARCH=DATA/'archive'
LOCATIONS=[('Mangaluru offshore',12.8,74.46),('Udupi offshore',13.33,74.3),('Honnavar offshore',14.45,74.05),('Karwar offshore',14.84,73.8),('Goa offshore',15.39,73.5),('Kochi offshore',9.9,75.7),('Mumbai offshore',19.1,72.3),('Chennai offshore',13.0,80.7)]
FIELDS={'wave_height':'m','wave_direction':'°','wave_period':'s','swell_wave_height':'m','swell_wave_direction':'°'}
HERITAGE='https://zenodo.org/records/3751980'
BATHY='https://oceanwatch.pifsc.noaa.gov/erddap/griddap/ETOPO_2022_v1_15s.csv?z%5B(12.5):4:(15)%5D%5B(73):4:(75)%5D'
def now():return datetime.now(timezone.utc).isoformat()
def sha(b):return hashlib.sha256(b).hexdigest()
def canonical(o):return json.dumps(o,sort_keys=True,ensure_ascii=False,allow_nan=False,separators=(',',':')).encode()
def source(url,b,when=None):return dict(url=url,sha256=sha(b),retrieved_utc=when or now())
def download(url,limit=20_000_000):
    with urlopen(Request(url,headers={'User-Agent':'GlobalEarthDigitalTwin/COASTAL-V1.0I'}),timeout=40) as r:b=r.read(limit+1)
    if not 0<len(b)<=limit:raise ValueError('Empty or oversized response')
    return b
def save(path,obj):
    path.parent.mkdir(parents=True,exist_ok=True);body=canonical(obj);wrapped=canonical(dict(sha256=sha(body),payload=obj))
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:f.write(wrapped);tmp=f.name
    os.replace(tmp,path)
def loadfile(path):
    env=json.loads(path.read_bytes());obj=env['payload']
    if sha(canonical(obj))!=env['sha256']:raise ValueError('Archive checksum mismatch')
    return obj
def load(name):
    if name not in ('heritage','bathy','wave','catalogue'):raise ValueError('Unknown dataset')
    for folder,label in ((DATA/'latest','Local refreshed snapshot'),(ARCH,'Bundled dated provider archive')):
        path=folder/(name+'.json')
        if path.exists():
            try:return loadfile(path),label
            except (OSError,ValueError,KeyError):continue
    raise FileNotFoundError(name+' has no verified snapshot')
def paircoords(lat,lon):
    y,x=float(lat),float(lon)
    if not math.isfinite(y+x) or not -90<=y<=90 or not -180<=x<=180:raise ValueError('Invalid coordinate')
    return y,x
def parse_heritage(raw,sources=None):
    rows=[]
    for r in csv.DictReader(io.StringIO(raw.decode('latin-1'))):
        y,x=paircoords(r['Intercept_lat'],r['Intercept_lon'])
        rate=float(r['coeflm']);cl=r['cor_classes_1'];a,b=int(r['dt_min']),int(r['dt_max'])
        if not math.isfinite(rate) or cl not in ('StrongLin','WeakLin','NonLin') or not 1984<=a<b<=2016:raise ValueError('Invalid transect')
        rows.append(dict(id=r['transect_id'],name=r['NAME'],country=r['country_name'],continent=r['continent'],lat=y,lon=x,first_year=a,last_year=b,shorelines=int(r['nb_shorelines']),rate_m_year=rate,linearity=cl))
    if not rows:raise ValueError('No transects')
    return dict(kind='Historical satellite-derived transect study (selected coastal Natural World Heritage sites)',rows=rows,valid_through='2016 (site-specific years)',sources=sources or [],license='CC BY 4.0; Sabour et al. (2020), DOI: 10.1088/1748-9326/ab968f')
def parse_bathy(raw,sources=None):
    lines=raw.decode().splitlines()
    if lines[0]!='latitude,longitude,z':raise ValueError('Unexpected ETOPO header')
    vals=[]
    for line in lines[2:]:
        y,x,z=map(float,line.split(','));paircoords(y,x)
        if not math.isfinite(z) or not -12000<=z<=9000:raise ValueError('Invalid topographic sample')
        vals.append((y,x,z))
    ys=sorted(set(v[0] for v in vals));xs=sorted(set(v[1] for v in vals))
    if len(ys)<2 or len(xs)<2 or len(vals)!=len(ys)*len(xs) or len({(y,x) for y,x,z in vals})!=len(vals):raise ValueError('Incomplete/duplicate grid')
    a={(y,x):z for y,x,z in vals}
    return dict(kind='NOAA ETOPO 2022 elevation model • 15 arcsecond grid, stride 4',lat=ys,lon=xs,z=[[a[y,x] for x in xs] for y in ys],valid_through='ETOPO 2022 edition',sources=sources or [],vertical='Elevation, metres positive up; not a navigational sounding or current water depth')
def wave_url():
    return 'https://marine-api.open-meteo.com/v1/marine?'+urlencode(dict(latitude=','.join(str(x[1]) for x in LOCATIONS),longitude=','.join(str(x[2]) for x in LOCATIONS),hourly=','.join(FIELDS),forecast_days=3,timezone='GMT',cell_selection='sea'))
def parse_wave(raw,sources=None,locations=LOCATIONS):
    d=json.loads(raw);rows=[]
    if not isinstance(d,list) or len(d)!=len(locations):raise ValueError('Unexpected location count')
    common=None
    for x,(name,y,z) in zip(d,locations):
        lat,lon=paircoords(x['latitude'],x['longitude'])
        if abs(lat-y)>.5 or abs(lon-z)>.5 or x['utc_offset_seconds']!=0:raise ValueError('Unexpected forecast coordinate/timezone')
        h=x['hourly'];times=[datetime.fromisoformat(t).replace(tzinfo=timezone.utc) for t in h['time']]
        if len(times)<24 or any((b-a).total_seconds()!=3600 for a,b in zip(times,times[1:])):raise ValueError('Invalid hourly time axis')
        if common is not None and common!=times:raise ValueError('Time axes differ')
        common=times
        for k,unit in FIELDS.items():
            if x['hourly_units'].get(k)!=unit or len(h[k])!=len(times):raise ValueError('Unexpected units or length')
        for i,t in enumerate(times):
            r=dict(name=name,lat=lat,lon=lon,requested_lat=y,requested_lon=z,time=t.strftime('%Y-%m-%dT%H:%M:%SZ'))
            for k in FIELDS:
                v=h[k][i]
                if v is not None:
                    v=float(v);limit=360 if 'direction' in k else 40
                    if not math.isfinite(v) or not 0<=v<=limit:raise ValueError('Out of range '+k)
                r[k]=v
            if r['wave_height'] is not None and r['wave_period'] is not None and r['wave_direction'] is not None:rows.append(r)
    if len(rows)<len(locations)*24 or len(set(r['name'] for r in rows))!=len(locations):raise ValueError('Insufficient usable forecast')
    return dict(kind='Open-Meteo Marine gridded wave model forecast (not observed wave height)',rows=rows,valid_through=max(r['time'] for r in rows),first_time=min(r['time'] for r in rows),sources=sources or [])
def refresh_wave():
    u=wave_url();raw=download(u,3_000_000);o=parse_wave(raw,[source(u,raw)])
    end=datetime.fromisoformat(o['valid_through'])
    if end<=datetime.now(timezone.utc):raise ValueError('Expired forecast')
    try:prior,_=load('wave')
    except FileNotFoundError:prior=None
    if prior and o['valid_through']<prior['valid_through']:raise ValueError('Forecast rollback rejected')
    save(DATA/'latest/wave.json',o)
    return o
def load_pair():
    q=ARCH/'mangaluru_pair.npz';m=json.loads((ARCH/'mangaluru_pair.json').read_text())
    raw=q.read_bytes()
    if sha(raw)!=m['sha256']:raise ValueError('Satellite crop checksum mismatch')
    with np.load(io.BytesIO(raw),allow_pickle=False) as z:arrays={k:z[k] for k in z.files}
    return arrays,m
