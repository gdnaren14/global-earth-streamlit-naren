"""COASTAL-V1.0S public provider acquisition and validated scientific snapshots."""
from pathlib import Path
from datetime import datetime,timezone,date,timedelta
from urllib.request import Request,urlopen
from urllib.parse import urlencode
from concurrent.futures import ThreadPoolExecutor
import os,io,hashlib,json,math,re,tempfile,csv
import numpy as np
ROOT=Path(__file__).resolve().parents[2];DATA=ROOT/'data/coastal_v10s';ARCH=DATA/'archive'
BASE='https://noaa-gfs-bdp-pds.s3.amazonaws.com/'
IB='https://www.ncei.noaa.gov/data/international-best-track-archive-for-climate-stewardship-ibtracs/v04r01/access/csv/ibtracs.NI.list.v04r01.csv'
CURRENT='https://marine-api.open-meteo.com/v1/marine'
CLIM='https://downloads.psl.noaa.gov/Datasets/ncep.reanalysis.derived/pressure/'
from .regions import BOUNDS
SST='https://www.ncei.noaa.gov/data/sea-surface-temperature-optimum-interpolation/v2.1/access/avhrr/'
LEADS=(0,24,48)
CIT={'atmos':'NOAA NCEP GFS 0.25° GRIB2 (NOAA Open Data Dissemination); https://registry.opendata.aws/noaa-gfs-bdp-pds/',
'wave':'NOAA NCEP GFSwave global 0.25° model; https://www.nco.ncep.noaa.gov/pmb/products/wave/',
'currents':'Open-Meteo Marine API (CC BY 4.0), requested meteofrance_currents model: Copernicus Marine/Mercator Ocean surface merged ocean current (SMOC), https://open-meteo.com/en/docs/marine-weather-api',
'cyclones':'NOAA NCEI IBTrACS v04r01, North Indian Ocean (NI), Knapp et al. 2010 doi:10.1175/2009BAMS2755.1; https://www.ncei.noaa.gov/products/international-best-track-archive',
'sst':'NOAA NCEI OISST v2.1 daily blended analysis, doi:10.25921/RE9P-PT57; https://www.ncei.noaa.gov/products/optimum-interpolation-sst'}
def now():return datetime.now(timezone.utc).isoformat()
def sha(b):return hashlib.sha256(b).hexdigest()
def canonical(o):return json.dumps(o,sort_keys=True,ensure_ascii=False,allow_nan=False,separators=(',',':')).encode()
def meta(u,b):return {'url':u,'sha256':sha(b),'retrieved_utc':now()}
def download(url,limit=70_000_000,timeout=60):
    with urlopen(Request(url,headers={'User-Agent':'GlobalEarthDigitalTwin/COASTAL-V1.0S'}),timeout=timeout) as r:b=r.read(limit+1)
    if not 0<len(b)<=limit:raise ValueError('Unexpected download size')
    return b
def pack(key,valid,sources,**fields):return dict(dataset=key,valid_through=valid,sources=sources,citation=CIT[key],**fields)
def save(path,o):
    path.parent.mkdir(parents=True,exist_ok=True);b=canonical({'payload':o,'sha256':sha(canonical(o))})
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:f.write(b);name=f.name
    os.replace(name,path)
def read(path):
    q=json.loads(path.read_bytes());o=q['payload']
    if q['sha256']!=sha(canonical(o)):raise ValueError('Snapshot checksum mismatch')
    return o
def load(key):
    if not re.fullmatch(r'[a-z0-9_]+',key):raise ValueError('Unknown dataset key')
    for folder,label in [(DATA/'latest','Refreshed provider snapshot'),(ARCH,'Bundled provider archive')]:
        try:return read(folder/(key+'.json')),label
        except (OSError,ValueError,KeyError,TypeError):continue
    raise FileNotFoundError(key)
def retain(key,o):
    try:old,_=load(key)
    except FileNotFoundError:old=None
    if old and old['valid_through']>o['valid_through']:raise ValueError('Provider date rollback')
    save(DATA/'latest'/(key+'.json'),o)
def finite(v,lo,hi):
    x=float(v)
    if not math.isfinite(x) or not lo<=x<=hi:raise ValueError('Out-of-range scientific value')
    return x
def dated(s):
    d=date.fromisoformat(s)
    if d>datetime.now(timezone.utc).date():raise ValueError('Future provider date')
    return d.isoformat()
def arr(v):return np.ma.asarray(v,dtype=float).filled(np.nan)
def gridlist(v):
    return [[round(float(x),3) if math.isfinite(x) else None for x in row] for row in v]
def boundcheck(v,lo,hi):
    mask=np.isfinite(v)
    if not mask.any() or np.any((v[mask]<lo)|(v[mask]>hi)):raise ValueError('Invalid scientific grid range')
    return v
# Native 0.25° regional model crop.
def url(day,kind,lead):
    d=date.fromisoformat(day).strftime('%Y%m%d')
    return BASE+f'gfs.{d}/00/'+(f'atmos/gfs.t00z.pgrb2.0p25.f{lead:03}' if kind=='atmos' else f'wave/gridded/gfswave.t00z.global.0p25.f{lead:03}.grib2')
def selectors(kind,lead):
    q={'u10':('UGRD','10 m above ground'),'v10':('VGRD','10 m above ground'),'t2m':('TMP','2 m above ground'),'mslp':('PRMSL','mean sea level')} if kind=='atmos' else {'hs':('HTSGW','surface'),'swell':('SWELL','1 in sequence'),'period':('PERPW','surface')}
    if kind=='atmos' and lead:q['rain']=('APCP','surface')
    return q
def ranges(index,kind,lead,day=None):
    lines=index.decode().strip().splitlines();q={}
    for key,(code,level) in selectors(kind,lead).items():
        ids=[i for i,s in enumerate(lines[:-1]) if s.split(':')[3:5]==[code,level] and (key!='rain' or s.split(':')[5]==f'0-{lead//24} day acc fcst')]
        if len(ids)!=1:raise ValueError('Missing/ambiguous indexed field '+key)
        i=ids[0];f=lines[i].split(':')
        if day and f[2]!='d='+day.replace('-','')+'00':raise ValueError('Index initialization time mismatch')
        a,b=int(f[1]),int(lines[i+1].split(':')[1])-1
        if not 0<b-a<5_000_000:raise ValueError('Invalid range')
        q[key]=(a,b)
    return q
def get_range(u,a,b):
    with urlopen(Request(u,headers={'Range':f'bytes={a}-{b}','User-Agent':'GlobalEarthDigitalTwin/COASTAL-V1.0S'}),timeout=50) as r:
        if r.status!=206 or not r.headers.get('Content-Range','').startswith(f'bytes {a}-{b}/'):raise ValueError('Range not honored')
        raw=r.read(b-a+2)
    if len(raw)!=b-a+1 or not raw.startswith(b'GRIB') or not raw.endswith(b'7777'):raise ValueError('Incomplete GRIB2')
    return raw
def fetch_model(day,kind):
    raw={}
    for lead in LEADS:
        u=url(day,kind,lead);rr=ranges(download(u+'.idx',1_000_000),kind,lead,day)
        with ThreadPoolExecutor(4) as pool:
            vals=list(pool.map(lambda ab:get_range(u,*ab),rr.values()))
        raw[lead]=dict(zip(rr,vals))
    return build_model(day,kind,raw)
def decode(raw,day,lead,kind,key):
    from rasterio.io import MemoryFile
    ref=int(datetime.fromisoformat(day).replace(tzinfo=timezone.utc).timestamp());expected=ref+lead*3600
    code=selectors(kind,lead)[key][0]
    units={'u10':'[m/s]','v10':'[m/s]','t2m':'[C]','mslp':'[Pa]','rain':'[kg/(m^2)]','hs':'[m]','swell':'[m]','period':'[s]'}
    with MemoryFile(raw) as m:
        with m.open() as d:
            t=d.tags(1)
            if d.count!=1 or d.shape!=(721,1440) or int(t['GRIB_REF_TIME'].split()[0])!=ref or int(t['GRIB_VALID_TIME'].split()[0])!=expected:raise ValueError('GRIB valid/reference timestamp mismatch')
            if t['GRIB_UNIT']!=units[key] or t['GRIB_ELEMENT']!=(f'APCP{lead}' if key=='rain' else code):raise ValueError('GRIB parameter/units mismatch')
            if key!='rain' and int(t['GRIB_FORECAST_SECONDS'].split()[0])!=lead*3600:raise ValueError('Forecast lead mismatch')
            if key=='rain' and f'{lead} hr Total precipitation' not in t['GRIB_COMMENT']:raise ValueError('Accumulation metadata mismatch')
            if key=='t2m' and t['GRIB_SHORT_NAME']!='2-HTGL':raise ValueError('2m temperature metadata mismatch')
            if key.endswith('10') and t['GRIB_SHORT_NAME']!='10-HTGL':raise ValueError('10m metadata mismatch')
            if key=='swell' and not t['GRIB_SHORT_NAME'].startswith('1-'):raise ValueError('Not first swell partition')
            y=np.array([d.xy(i,0)[1] for i in range(d.height)])
            x=np.array([d.xy(0,i)[0] for i in range(d.width)])
            if not np.allclose(y,np.arange(90,-90.1,-.25),atol=1e-4) or not np.allclose(x,np.arange(-180,180,.25),atol=1e-4):raise ValueError('Unexpected GRIB grid')
            w,e,s,n=BOUNDS;iy=np.flatnonzero((y>=s-.001)&(y<=n+.001))[::-1];ix=np.flatnonzero((x>=w-.001)&(x<=e+.001))
            v=arr(d.read(1,masked=True))[np.ix_(iy,ix)]
            if key=='mslp':v/=100
            limits={'u10':(-130,130),'v10':(-130,130),'t2m':(-90,65),'mslp':(800,1100),'rain':(0,3000),'hs':(0,35),'swell':(0,35),'period':(0,60)}
            return np.round(y[iy],3).tolist(),np.round(x[ix],3).tolist(),boundcheck(v,*limits[key])
def build_model(day,kind,raw):
    dated(day);frames={};sources={};axes=None
    for lead in LEADS:
        if set(raw[lead])!=set(selectors(kind,lead)):raise ValueError('Incomplete model packet')
        fields={}
        for key,b in raw[lead].items():
            y,x,v=decode(b,day,lead,kind,key)
            if axes is not None and axes!=(y,x):raise ValueError('Grid coordinates differ')
            axes=y,x;fields[key]=gridlist(v);sources[f'f{lead:03}_{key}']=dict(meta(url(day,kind,lead),b),message=key,sha_scope='range-retrieved single GRIB2')
        frames[str(lead)]={'valid':(datetime.fromisoformat(day).replace(tzinfo=timezone.utc)+timedelta(hours=lead)).isoformat(),'fields':fields}
    return pack(kind,day,sources,init_utc=day+'T00:00:00Z',lat=axes[0],lon=axes[1],frames=frames,definition='GFS model forecast cycle 00 UTC; f000 analysis/initial field, f024/f048 forecasts. Native 0.25° cells. Rain = accumulated water equivalent since initialization; no rain f000.' if kind=='atmos' else 'GFSwave model combined significant wave height, first swell partition and primary wave mean period. Native 0.25° cells. Masked land/invalid cells blank.')
def current_points():
    from shapely.geometry import shape,Point
    from shapely.ops import unary_union
    from shapely.prepared import prep
    geo=unary_union([shape(f['geometry']) for f in json.loads((ARCH/'land_50m.geojson').read_text())['features']]);land=prep(geo)
    return [(y,x) for y in range(5,25) for x in range(67,98) if not land.covers(Point(x,y)) and (geo.distance(Point(x,y))<=2 or (8<=y<=13 and 70<=x<=74) or (5<=y<=14 and 91<=x<=95))]
def current_url(pts):
    return CURRENT+'?'+urlencode({'latitude':','.join(str(y) for y,x in pts),'longitude':','.join(str(x) for y,x in pts),'hourly':'ocean_current_velocity,ocean_current_direction','models':'meteofrance_currents','timezone':'GMT','forecast_days':2,'cell_selection':'sea','wind_speed_unit':'ms'})
def current_build(batches):
    y=list(range(5,25));x=list(range(67,98));frames={};src={};actual={};dates=None;seen=set()
    for batch,(u,pts,raw) in enumerate(batches):
        data=json.loads(raw)
        if len(data)!=len(pts) or not isinstance(data,list):raise ValueError('Current response count mismatch')
        src[str(batch)]=meta(u,raw)
        for (lat,lon),r in zip(pts,data):
            if (lat,lon) in seen or lat not in y or lon not in x:raise ValueError('Nonunique/invalid current grid point')
            seen.add((lat,lon))
            if r['utc_offset_seconds']!=0 or r['hourly_units']['ocean_current_velocity']!='m/s' or r['hourly_units']['ocean_current_direction']!='°':raise ValueError('Current time/units')
            t=r['hourly']['time'];chosen=[i for i,s in enumerate(t) if s.endswith(('T00:00','T12:00'))]
            these=[t[i]+'Z' for i in chosen]
            if dates is None:
                dates=these
                if len(dates)!=4 or any(datetime.fromisoformat(b.replace('Z','+00:00'))-datetime.fromisoformat(a.replace('Z','+00:00'))!=timedelta(hours=12) for a,b in zip(dates,dates[1:])):raise ValueError('Current forecast time axis')
                dated(dates[0][:10]);frames={s:{'u':np.full((len(y),len(x)),np.nan),'v':np.full((len(y),len(x)),np.nan)} for s in dates}
            if dates!=these:raise ValueError('Current valid times differ')
            # Sea-cell selection must not move sampled coordinate substantially.
            ay,ax=float(r['latitude']),float(r['longitude'])
            if abs(ay-lat)>.5 or abs(ax-lon)>.5:continue
            i,j=y.index(lat),x.index(lon);actual[f'{lat},{lon}']=[round(ay,5),round(ax,5)]
            for k,s in zip(chosen,dates):
                speed=r['hourly']['ocean_current_velocity'][k];direction=r['hourly']['ocean_current_direction'][k]
                if speed is None or direction is None:continue
                speed=finite(speed,0,20);radians=math.radians(finite(direction,0,360))
                frames[s]['u'][i,j]=speed*math.sin(radians);frames[s]['v'][i,j]=speed*math.cos(radians)
    if dates is None or not all(np.isfinite(frames[s]['u']).sum()>=100 for s in dates):raise ValueError('Sparse/missing current grid')
    return pack('currents',dates[0][:10],src,lat=y,lon=x,actual_provider_centers=actual,frames={s:{k:gridlist(v) for k,v in f.items()} for s,f in frames.items()},definition='Surface merged ocean model current (includes waves/tides), not buoy observations. Requested nominal 1° coastal-context grid, sea mask from Natural Earth and provider snap <=0.5°. Valid UTC only: model initialization not supplied by API. Direction toward, components derived from speed/bearing. CC BY 4.0; free endpoint non-commercial use only.')
def fetch_currents():
    pts=current_points();batches=[]
    for i in range(0,len(pts),40):
        ps=pts[i:i+40];u=current_url(ps);batches.append((u,ps,download(u,5_000_000)))
    return current_build(batches)
def optional_float(s,lo,hi):
    if not s.strip():return None
    try:return finite(s,lo,hi)
    except ValueError:return None
def cyclone_build(raw):
    r=csv.DictReader(io.StringIO(raw.decode('utf-8-sig')));next(r);rows=[]
    for a in r:
        if not a['SEASON'].isdigit() or int(a['SEASON'])<1980 or a['BASIN']!='NI':continue
        if not a['LAT'].strip() or not a['LON'].strip():continue
        lat=finite(a['LAT'],-90,90);lon=finite(a['LON'],-180,360);lon=(lon+180)%360-180
        dt=datetime.strptime(a['ISO_TIME'],'%Y-%m-%d %H:%M:%S').replace(tzinfo=timezone.utc)
        if dt>datetime.now(timezone.utc):continue
        rows.append([a['SID'],int(a['SEASON']),a['NAME'],dt.isoformat(),lat,lon,a['SUBBASIN'],a['NATURE'],a['TRACK_TYPE'],optional_float(a['WMO_WIND'],0,250),optional_float(a['WMO_PRES'],800,1100),a['WMO_AGENCY'],optional_float(a['USA_WIND'],0,250),optional_float(a['USA_PRES'],800,1100)])
    if len(rows)<10000:raise ValueError('Insufficient IBTrACS rows')
    valid=max(r[3] for r in rows)[:10]
    return pack('cyclones',valid,{'IBTrACS NI csv':meta(IB,raw)},rows=rows,columns=['sid','season','name','utc','latitude','longitude','subbasin','nature','track_type','wmo_wind_kt','wmo_pressure_hpa','wmo_agency','usa_wind_kt','usa_pressure_hpa'],definition='Historical and provisional IBTrACS track archive (1980 onward), North Indian Ocean records. Geographic window selects all track points inside rectangle; not an operational cyclone detection forecast or alert. Agency winds have different averaging periods; WMO and USA kept separate.')
def sst_url(day,preliminary=True):
    d=day.replace('-','')
    return f'{SST}{d[:6]}/oisst-avhrr-v02r01.{d}'+('_preliminary' if preliminary else '')+'.nc'
def sst_build(raw,day,url):
    import netCDF4 as nc
    dated(day)
    with nc.Dataset('sst',memory=raw) as d:
        y=np.asarray(d['lat'][:],float);x=np.asarray(d['lon'][:],float)
        t=d['time'];actual=nc.num2date(t[0],t.units,calendar=getattr(t,'calendar','standard'))
        if actual.strftime('%Y-%m-%d')!=day or len(y)!=720 or len(x)!=1440 or not np.allclose(np.diff(y),.25) or not np.allclose(np.diff(x),.25) or 'Optimum Interpolation Sea Surface Temperature' not in d.title:raise ValueError('SST metadata mismatch')
        w,e,s,n=BOUNDS;iy=np.flatnonzero((y>=s)&(y<=n));ix=np.flatnonzero((x>=w)&(x<=e))
        f={k:gridlist(boundcheck(arr(d[v][0,0])[np.ix_(iy,ix)],*b)) for k,v,b in [('sst','sst',(-3,45)),('anom','anom',(-12,12))]}
        status='preliminary' if 'preliminary' in d.id.lower() else 'final'
    return pack('sst',day,{'OISST NetCDF':meta(url,raw)},lat=y[iy].tolist(),lon=x[ix].tolist(),fields=f,product_status=status,definition='Daily 0.25° OISST blended analysis; missing cells masked. Anomaly relative to 1971–2000 climatology. Not an in-situ station reading.')
def refresh(enable_current=False):
    status={};today=datetime.now(timezone.utc).date()
    for kind in ('atmos','wave','sst'):
        old,_=load(kind);err=[]
        for lag in range(4):
            day=(today-timedelta(days=lag)).isoformat()
            if day<=old['valid_through']:break
            try:
                if kind=='sst':
                    try:u=sst_url(day,False);b=download(u)
                    except Exception:u=sst_url(day);b=download(u)
                    d=sst_build(b,day,u)
                else:d=fetch_model(day,kind)
                retain(kind,d);status[kind]={'status':'refreshed','provider_date':day};break
            except Exception as e:err.append(f'{day}: {type(e).__name__}: {str(e)[:130]}')
        if kind not in status:status[kind]={'status':'retained','provider_date':old['valid_through'],'errors':err}
    try:
        d=cyclone_build(download(IB,80_000_000));retain('cyclones',d);status['cyclones']={'status':'refreshed','latest_track_date':d['valid_through']}
    except Exception as e:status['cyclones']={'status':'retained','error':str(e)[:160]}
    if enable_current:
        try:
            d=fetch_currents();retain('currents',d);status['currents']={'status':'refreshed','first_valid_day':d['valid_through']}
        except Exception as e:status['currents']={'status':'retained','error':str(e)[:160]}
    else:status['currents']={'status':'not requested; set OPEN_METEO_ENABLED=true only for eligible non-commercial use'}
    return status
