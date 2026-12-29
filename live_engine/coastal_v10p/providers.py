"""Public HTTPS providers; validated independent immutable archive snapshots."""
from pathlib import Path
from datetime import datetime,timezone,date,timedelta
from urllib.request import Request,urlopen
import csv,io,gzip,hashlib,json,math,os,re,tempfile,zipfile
import numpy as np
import netCDF4 as nc
ROOT=Path(__file__).resolve().parents[2]; DATA=ROOT/'data/coastal_v10p'; ARCH=DATA/'archive'
EXT={k:f'https://noaadata.apps.nsidc.org/NOAA/G02135/{v}/daily/data/{p}_seaice_extent_daily_v4.0.csv' for k,v,p in [('Arctic','north','N'),('Antarctic','south','S')]}
OISST='https://www.ncei.noaa.gov/data/sea-surface-temperature-optimum-interpolation/v2.1/access/avhrr/'
PIOMAS='https://psc.apl.uw.edu/wordpress/wp-content/uploads/schweiger/ice_volume/'
PFILES={k:PIOMAS+f'PIOMAS.{q}.daily.1979.2026.Current.v2.1.dat.gz' for k,q in [('thickness','thick'),('volume','vol')]}
AGE='https://19january2017snapshot.epa.gov/sites/production/files/2016-08/arctic-sea-ice_fig-2.csv'
WGMS='https://wgms.ch/downloads/wgms-amce-2026-02-10.zip'
NASA='https://www.nasa.gov/wp-content/uploads/2023/06/greenland-and-antarctica-ice-sheet-mass-copy.xlsx'
CIT={
'extent':'NSIDC Sea Ice Index v4, G02135, https://nsidc.org/data/g02135/versions/4',
'polar':'NOAA NCEI OISST v2.1, Huang et al. (2021), doi:10.1175/JCLI-D-20-0166.1; doi:10.25921/RE9P-PT57.',
'piomas':'PIOMAS v2.1, Polar Science Center, University of Washington; Zhang and Rothrock (2003), doi:10.1175/1520-0493(2003)131<0845:MGSAIC>2.0.CO;2.',
'age':'EPA Climate Change Indicators, Arctic Sea Ice, Figure 2; NSIDC 2015 Arctic sea ice age at minimum September week, archived 2016.',
'glaciers':'WGMS (2026), Annual mass-change estimates for the world\'s glaciers, doi:10.5904/wgms-amce-2026-02-10; Dussaillant et al. 2025 doi:10.5194/essd-17-1977-2025. CC BY 4.0.',
'sheets':'NASA classroom data workbook (GRACE and GRACE-FO JPL RL06.1Mv3 Mascon solution), April 2002–September 2022; Watkins et al. 2015 doi:10.1002/2014JB011547 and Wiese et al. 2022 doi:10.5067/TEMSC-3MJ62.'
}
def now():return datetime.now(timezone.utc).isoformat()
def sha(b):return hashlib.sha256(b).hexdigest()
def canonical(o):return json.dumps(o,sort_keys=True,ensure_ascii=False,allow_nan=False,separators=(',',':')).encode()
def meta(u,b):return {'url':u,'sha256':sha(b),'retrieved_utc':now()}
def download(url,limit=70_000_000,timeout=60):
    with urlopen(Request(url,headers={'User-Agent':'GlobalEarthDigitalTwin/COASTAL-V1.0P'}),timeout=timeout) as r:b=r.read(limit+1)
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
def extent_rows(raw):
    rows=[]
    for r in csv.reader(io.StringIO(raw.decode('utf-8-sig')),skipinitialspace=True):
        if not r or not r[0].strip().isdigit():continue
        d=dated(date(int(r[0]),int(r[1]),int(r[2])).isoformat())
        e,m=float(r[3]),float(r[4])
        if e<0 or m<0:continue # provider missing sentinel
        rows.append([d,finite(e,0,30),finite(m,0,30)])
    dates=[x[0] for x in rows]
    if len(rows)<100 or dates!=sorted(set(dates)):raise ValueError('Invalid extent series')
    return rows
def build_extent(raws):
    rows={k:extent_rows(raws[k]) for k in EXT}
    dates={k:v[-1][0] for k,v in rows.items()}
    return pack('extent',min(dates.values()),{k:meta(EXT[k],raws[k]) for k in EXT},latest=dates,rows=rows,units='million km²',version='4.0')
def sst_url(day):
    d=date.fromisoformat(day);v=d.strftime('%Y%m%d')
    return OISST+d.strftime('%Y%m')+f'/oisst-avhrr-v02r01.{v}_preliminary.nc'
def polar_key(day):return 'polar_'+day.replace('-','')
def polar_dates():
    dates=set()
    for f in (ARCH,DATA/'latest'):
        for p in f.glob('polar_????????.json'):
            try:
                d=read(p)['valid_through'];dated(d);dates.add(d)
            except (OSError,ValueError,KeyError,TypeError):continue
    return sorted(dates)
def build_polar(raw,url,day):
    with nc.Dataset('memory',memory=raw) as d:
        if str(d.time_coverage_start)[:10]!=day:raise ValueError('OISST date mismatch')
        y=np.asarray(d['lat'][:]);x=np.asarray(d['lon'][:])
        if len(y)!=720 or len(x)!=1440 or not np.allclose(np.diff(y),.25) or not np.allclose(np.diff(x),.25):raise ValueError('Unexpected OISST grid')
        ix=np.arange(0,len(x),4); xx=(x[ix]+180)%360-180;order=np.argsort(xx);ix=ix[order];xx=xx[order]
        iy=np.arange(0,len(y),4);iy=iy[np.abs(y[iy])>=50]
        yy=y[iy]; result={}
        for field,key,bounds in [('ice','ice_fraction',(0,1)),('sst','sst_c',(-3,45)),('anom','anomaly_c',(-12,12))]:
            v=np.ma.asarray(d[field][0,0,:,:])[np.ix_(iy,ix)].astype(float).filled(np.nan)
            good=np.isfinite(v)
            if not good.any() or np.any(v[good]<bounds[0]-1e-6) or np.any(v[good]>bounds[1]+1e-6):raise ValueError(f'Unexpected {field} values')
            result[key]=[[round(float(z),3) if np.isfinite(z) else None for z in row] for row in v]
        return pack('polar',day,{'OISST':meta(url,raw)},lat=yy.tolist(),lon=xx.tolist(),fields=result,resolution_deg=1.0,native_resolution_deg=.25,source_status='preliminary' if 'preliminary' in url else 'final',ice_note='CF packed ice scale 0.01 -> fraction; masked values are not zero.')
def piomas_rows(raw,maximum):
    rows=[]
    for r in gzip.decompress(raw).decode().splitlines()[1:]:
        if not r.strip():continue
        y,i,v=r.split();y=int(y);i=int(i)
        d=date(y,1,1)+timedelta(days=i-1)
        if d.year!=y or i<1:raise ValueError('Invalid day of year')
        rows.append([dated(d.isoformat()),finite(v,0,maximum)])
    if len(rows)<100 or [r[0] for r in rows]!=sorted(set(r[0] for r in rows)):raise ValueError('Invalid PIOMAS series')
    return rows
def build_piomas(raws,urls=None):
    urls=urls or PFILES
    rows={k:piomas_rows(raws[k],10 if k=='thickness' else 100) for k in PFILES};dates={k:v[-1][0] for k,v in rows.items()}
    return pack('piomas',min(dates.values()),{k:meta(urls[k],raws[k]) for k in rows},series=rows,latest=dates,units={'thickness':'m','volume':'thousand km³'},definition='Thickness mean over ice thicker than 0.15 m; Arctic model estimates, not measured point thickness.')
def age_rows(raw):
    result=[]
    for r in csv.reader(io.StringIO(raw.decode('utf-8-sig'))):
        if r and r[0].strip().isdigit() and len(r)==6:
            y=int(r[0]);vals=[finite(v,0,10_000_000) for v in r[1:]]
            if not 1980<=y<=date.today().year or sum(vals)<=0:raise ValueError('Invalid age row')
            result.append([y,*vals])
    if len(result)<2 or [r[0] for r in result]!=sorted(set(r[0] for r in result)):raise ValueError('Invalid age series')
    return result
def build_age(raw):
    rows=age_rows(raw);return pack('age',str(rows[-1][0]),{'EPA archived figure':meta(AGE,raw)},rows=rows,units='square miles',classes=['1 year','2 years','3 years','4 years','5+ years'],definition='Minimum September week, EPA historical area by age class; no gridded age values or current weekly retrieval.')
def table(raw):
    rows=[]
    for r in csv.DictReader(io.StringIO(raw.decode())):
        q={k:(int(v) if k=='year' else float(v)) for k,v in r.items()}
        if any(not math.isfinite(v) for v in q.values()) or q['area_km2']<=0 or q['gt_sigma']<0 or q['mwe_sigma']<0:raise ValueError('Invalid WGMS series')
        rows.append(q)
    if not rows or [r['year'] for r in rows]!=sorted(set(r['year'] for r in rows)):raise ValueError('Unordered glacier series')
    return rows
def build_glaciers(raw):
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        rows=table(z.read('global.csv'));regions={Path(n).stem:table(z.read(n)) for n in z.namelist() if re.fullmatch('region/[A-Z0-9]+.csv',n)}
        if len(regions)<19:raise ValueError('Region coverage incomplete')
        with nc.Dataset('memory',memory=z.read('global_grid.nc4')) as d:
            y,x=np.asarray(d['lat'][:]),np.asarray(d['lon'][:]);t=nc.num2date(d['time'][-1],d['time'].units).year
            if t!=rows[-1]['year'] or len(y)!=360 or len(x)!=720:raise ValueError('Glacier grid mismatch')
            f=[np.ma.asarray(d[k][-1]).astype(float).filled(np.nan) for k in ('mwe','gt','mwe_sigma','gt_sigma','area_km2')]
            good=np.logical_and.reduce([np.isfinite(v) for v in f]) & (f[4]>0)
            if np.any(f[2][good]<0) or np.any(f[3][good]<0):raise ValueError('Negative uncertainty')
            pts=[]
            for i,j in zip(*np.where(good)):
                pts.append([float(y[i]),float((x[j]+180)%360-180),*[round(float(v[i,j]),7) for v in f]])
            if len(pts)<1000:raise ValueError('Insufficient glacier grids')
        return pack('glaciers',str(rows[-1]['year']),{'WGMS AMCE release':meta(WGMS,raw)},global_series=rows,regions=regions,grid_year=t,grid=pts,grid_columns=['latitude','longitude','mwe','gt','mwe_sigma','gt_sigma','area_km2'],native_resolution_deg=.5,license='CC BY 4.0',definition='Hydrological year labelled by end calendar year. Glacier estimates, distinct from ice sheets.')
def build_sheets(raw):
    import openpyxl
    with io.BytesIO(raw) as b:
        w=openpyxl.load_workbook(b,data_only=True,read_only=True)
        rows=[]
        for r in w['Greenland & Ant Derived Data'].iter_rows(min_row=2,values_only=True):
            if not isinstance(r[0],(int,float)):continue
            y=finite(r[0],2002,2026);g=finite(r[1],-30000,30000);gu=finite(r[2],0,5000);a=finite(r[3],-30000,30000);au=finite(r[4],0,5000)
            rows.append([y,g,gu,a,au])
        w.close()
    if len(rows)<100 or [r[0] for r in rows]!=sorted(set(r[0] for r in rows)):raise ValueError('Invalid sheet series')
    # Provider workbook states exact end month; keep decimal-year measurements unchanged.
    return pack('sheets','2022-09',{'NASA educational workbook':meta(NASA,raw)},rows=rows,units='Gt',baseline='April 2002',definition='Decimal-year observations, no interpolation across mission gap. Historical release, not current GRACE.')
def refresh_extent():return build_extent({k:download(u,limit=6_000_000) for k,u in EXT.items()})
def refresh_polar():
    for offset in range(1,9):
        day=(datetime.now(timezone.utc).date()-timedelta(days=offset)).isoformat()
        for url in (sst_url(day),sst_url(day).replace('_preliminary','')):
            try:return build_polar(download(url,limit=10_000_000,timeout=25),url,day)
            except (OSError,ValueError):continue
    raise ValueError('No recent OISST grid validated')
def refresh_piomas():
    year=datetime.now(timezone.utc).year
    urls={k:v.replace('1979.2026.','1979.'+str(year)+'.') for k,v in PFILES.items()}
    try:return build_piomas({k:download(u,limit=2_000_000) for k,u in urls.items()},urls)
    except (OSError,ValueError):
        return build_piomas({k:download(u,limit=2_000_000) for k,u in PFILES.items()})
def refresh_all(include_reference=False):
    groups={'extent':refresh_extent,'polar':refresh_polar,'piomas':refresh_piomas}
    if include_reference:groups.update(age=lambda:build_age(download(AGE,100_000)),glaciers=lambda:build_glaciers(download(WGMS)),sheets=lambda:build_sheets(download(NASA,2_000_000)))
    report={}
    for key,fn in groups.items():
        try:
            o=fn();retain(polar_key(o['valid_through']) if key=='polar' else key,o);report[key]={'ok':True,'detail':o['valid_through']}
        except Exception as e:report[key]={'ok':False,'detail':str(e)[:240]}
    return report

def age_grid_info(raw):
    """User-authorized NSIDC-0611 annual NetCDF, validated geometry and age codes."""
    if not 0<len(raw)<=100_000_000:raise ValueError('Expected NetCDF up to 100 MB')
    with nc.Dataset('memory',memory=raw) as d:
        candidates=[(k,v) for k,v in d.variables.items() if 'age' in k.lower() and len(v.shape)==3 and v.shape[-2:]==(722,722) and 1<=v.shape[0]<=53]
        if len(candidates)!=1:raise ValueError('Expected one 3-D sea-ice age variable, week × 722 × 722')
        name,v=candidates[0];return name,v.shape[0]
def age_grid_week(raw,index):
    name,n=age_grid_info(raw)
    if not 0<=index<n:raise ValueError('Week index out of range')
    with nc.Dataset('memory',memory=raw) as d:
        v=d[name];values=np.ma.asarray(v[index]).astype(float).filled(np.nan)
        good=np.isfinite(values);allowed=np.isin(values[good],[*range(17),20,21])
        if not allowed.all():raise ValueError('Unexpected NSIDC age class values')
        label='Week index '+str(index+1)
        t=d.variables.get(v.dimensions[0])
        if t is not None and hasattr(t,'units') and 'since' in t.units:
            try:label=nc.num2date(t[index],t.units,calendar=getattr(t,'calendar','standard')).strftime('%Y-%m-%d')+' (provider time coordinate)'
            except (ValueError,TypeError,OverflowError):pass
        return values,label
