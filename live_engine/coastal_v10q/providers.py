"""Validated provider parsers; no invented grid values."""
from pathlib import Path
from datetime import datetime,timezone,date,timedelta
from urllib.request import Request,urlopen
import io,hashlib,json,math,os,re,tempfile,zipfile,sqlite3
import numpy as np
import netCDF4 as nc
import shapefile
ROOT=Path(__file__).resolve().parents[2]; DATA=ROOT/'data/coastal_v10q'; ARCH=DATA/'archive'
CRW='https://www.star.nesdis.noaa.gov/pub/socd/mecb/crw/data/marine_heatwave/v1.0.1'
SST='https://www.ncei.noaa.gov/data/sea-surface-temperature-optimum-interpolation/v2.1/access/avhrr/'
SNOW='https://downloads.psl.noaa.gov/Datasets/ncep.reanalysis2/gaussian_grid/weasd.sfc.gauss.'
PF='https://store.pangaea.de/Publications/Chadburn-etal_2017/estimated_permafrost_maps_NetCDF.zip'
WGMS='https://wgms.ch/downloads/wgms-amce-2026-02-10.zip'
LAKES='https://zenodo.org/api/records/17948783/files/Glacial_Lake_2022.dbf/content'
GLO='https://zenodo.org/api/records/19370146/files/'
OCEANS={'Indian Ocean':(20,120,-50,30),'Bay of Bengal':(78,100,5,24),'Arabian Sea':(45,78,5,30)}
MOUNTAINS={'Himalayan window':(73,98,26,36),'Karakoram window':(73,80,34,38),'Tibetan Plateau window':(77,105,28,40),'Indian Himalayan geographic window':(73,98,27,37),'High Mountain Asia window':(60,110,20,50)}
CIT={
'ocean':'NOAA NCEI OISST v2.1 doi:10.25921/RE9P-PT57; Huang et al. 2021 doi:10.1175/JCLI-D-20-0166.1. NOAA Coral Reef Watch marine heatwave watch v1.0.1; Hobday et al. 2016 doi:10.1016/j.pocean.2015.12.014.',
'snow':'NOAA PSL NCEP-DOE Reanalysis 2, 6-hourly modeled snow water equivalent at surface (Kanamitsu et al. 2002, doi:10.1175/BAMS-83-11-1631). Historical model archive.',
'permafrost':'Chadburn et al. 2017, estimated permafrost maps, doi:10.1594/PANGAEA.873192, CC BY 3.0; historical 1960–1990 model and stabilized warming scenarios, not satellite observations.',
'glaciers':'WGMS annual mass-change estimates, doi:10.5904/wgms-amce-2026-02-10; Dussaillant et al. 2025 doi:10.5194/essd-17-1977-2025. CC BY 4.0.',
'lakes':'Kumar, R. and Vijay, S. (2025), Inventory of Glacial Lakes in High Mountain Asia for Periods 2016–17 and 2022–24, doi:10.5281/zenodo.17948783, CC BY 4.0.',
'glo':'Rawlins et al., Glacial Lake Observatory Nepal and transboundary catchments Sentinel-2 dataset 2017–2024 v1.02, Zenodo record 19370146, doi:10.5281/zenodo.19370146, CC BY 4.0.'
}
def now():return datetime.now(timezone.utc).isoformat()
def sha(b):return hashlib.sha256(b).hexdigest()
def canonical(o):return json.dumps(o,sort_keys=True,ensure_ascii=False,allow_nan=False,separators=(',',':')).encode()
def meta(u,b):return {'url':u,'sha256':sha(b),'retrieved_utc':now()}
def download(url,limit=70_000_000,timeout=60):
    with urlopen(Request(url,headers={'User-Agent':'GlobalEarthDigitalTwin/COASTAL-V1.0Q'}),timeout=timeout) as r:b=r.read(limit+1)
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
def daykey(d):return 'ocean_'+d.replace('-','')
def daily_urls(day,preliminary=True):
    d=date.fromisoformat(day);s=d.strftime('%Y%m%d')
    return {'category':f'{CRW}/category/nc/{d.year}/noaa-crw_mhw_v1.0.1_category_{s}.nc','duration':f'{CRW}/duration/cat01/gap02d/nc/{d.year}/noaa-crw_mhw_v1.0.1_duration-cat01-gap02d_{s}.nc','sst':f'{SST}{s[:6]}/oisst-avhrr-v02r01.{s}'+('_preliminary' if preliminary else '')+'.nc'}
def verify_time(d,day):
    t=d['time']; x=nc.num2date(t[0],t.units,calendar=getattr(t,'calendar','standard'))
    if x.strftime('%Y-%m-%d')!=day:raise ValueError('Provider date mismatch')
def axes(d,step,ny,nx):
    y=np.asarray(d['lat'][:],float);x=np.asarray(d['lon'][:],float)
    if len(y)!=ny or len(x)!=nx or not np.allclose(np.diff(y),step,atol=3e-5) or not np.allclose(np.diff(x),step,atol=3e-5):raise ValueError('Unexpected native grid')
    return y,x
def ocean(raws,urls,day):
    dated(day);fields={}
    with nc.Dataset('sst',memory=raws['sst']) as d:
        verify_time(d,day);y,x=axes(d,.25,720,1440)
        order=np.argsort((x+180)%360-180);x=((x+180)%360-180)[order]
        if 'Optimum Interpolation Sea Surface Temperature' not in d.title or '1971-2000' not in d.references:raise ValueError('Unexpected SST metadata')
        for k,n,b in [('sst','sst',(-3,45)),('anomaly','anom',(-12,12))]:
            fields[k]=boundcheck(arr(d[n][0,0])[:,order],*b)
        status='preliminary' if 'preliminary' in d.id.lower() else 'final'
    for key,items in [('category',[('category','heatwave_category',0,5)]),('duration',[('duration','heatwave_duration',0,32767),('uncertainty','heatwave_uncertainty_period',0,6)])]:
        with nc.Dataset(key,memory=raws[key]) as d:
            verify_time(d,day);yy,xx=axes(d,.05,3600,7200)
            if not np.allclose(yy[2::5],y,atol=3e-5) or not np.allclose(xx[2::5],x,atol=3e-5):raise ValueError('CRW center mismatch')
            mask=np.ma.asarray(d['mask'][0,2::5,2::5]).filled(255)
            for k,n,lo,hi in items:
                v=arr(d[n][0,2::5,2::5]);v[mask!=0]=np.nan;fields[k]=boundcheck(v,lo,hi)
    regions={}
    for r,(w,e,s,n) in OCEANS.items():
        step=4 if r=='Indian Ocean' else 2
        iy=np.flatnonzero((y>=s)&(y<=n))[::step];ix=np.flatnonzero((x>=w)&(x<=e))[::step]
        regions[r]={'lat':np.round(y[iy],3).tolist(),'lon':np.round(x[ix],3).tolist(),'spacing':step*.25,'fields':{k:gridlist(v[np.ix_(iy,ix)]) for k,v in fields.items()}}
        if any(not np.isfinite(np.asarray(v,float)).any() for v in regions[r]['fields'].values()):raise ValueError('Empty ocean selection')
    return pack('ocean',day,{k:meta(urls[k],raws[k]) for k in raws},status=status,regions=regions,definition='Rectangular geographic windows, not official basin boundaries; masked ocean/land values retained. CRW 0.05° and OISST 0.25° co-located samples, not interpolated. SST anomaly baseline 1971–2000.')
def ocean_dates():
    days=set()
    for f in (ARCH,DATA/'latest'):
        for path in f.glob('ocean_????????.json'):
            try:days.add(dated(read(path)['valid_through']))
            except (ValueError,KeyError,OSError,TypeError):continue
    return sorted(days)
def build_snow(files):
    dates=[];grids=[];sources={}
    for year,raw in sorted(files.items()):
        with nc.Dataset('snow',memory=raw) as d:
            v=d['weasd'];t=d['time']
            if v.units!='kg/m^2' or v.shape[1:]!=(94,192):raise ValueError('Unexpected R2 SWE')
            y=np.asarray(d['lat'][:],float);x=np.asarray(d['lon'][:],float);order=np.argsort((x+180)%360-180);x=((x+180)%360-180)[order]
            times=nc.num2date(t[:],t.units);groups={}
            for i,tt in enumerate(times):
                if tt.year!=year:raise ValueError('Snow year mismatch')
                groups.setdefault(tt.strftime('%Y-%m'),[]).append(i)
            for month,idx in groups.items():
                # Last available 6-hour analysis of each calendar month, not monthly mean.
                at=idx[-1];when=times[at].strftime('%Y-%m-%dT%H:%M:%SZ')
                dates.append(when);g=boundcheck(arr(v[at])[:,order],0,100000)
                grids.append(gridlist(g))
        sources[str(year)]=meta(SNOW+str(year)+'.nc',raw)
    return pack('snow',dates[-1][:10],sources,dates=dates,lat=y.tolist(),lon=x.tolist(),swe=grids,definition='Last available 6-hour analysis per month. NCEP R2 Gaussian grid (~1.9°); 1 kg/m² = 1 mm SWE. Permanent snow/ice model values may be very large. SWE thresholds are proxies, not measured snow cover fraction.')
def build_permafrost(raw):
    z=zipfile.ZipFile(io.BytesIO(raw));fields={}
    for label,suffix in [('Historical mean','map_historical_mean.nc'),('+2°C stabilized warming mean','map_2mean.nc')]:
        name=next(x for x in z.namelist() if x.endswith(suffix))
        with nc.Dataset('pf',memory=z.read(name)) as d:
            y=np.asarray(d['latitude'][::2],float);x=np.asarray(d['longitude'][::2],float)
            fields[label]=gridlist(boundcheck(arr(d['Permafrost_frac'][::2,::2]),0,1))
    return pack('permafrost','2017',{ 'NetCDF ZIP':meta(PF,raw)},lat=y.tolist(),lon=x.tolist(),fields=fields,definition='0.5° native grid sampled every 1°; estimated fractional permafrost extent. Historical mean 1960–1990; +2°C stabilized global warming scenario, not current conditions or a dated prediction.')
def build_glaciers(raw):
    z=zipfile.ZipFile(io.BytesIO(raw))
    with nc.Dataset('wgms',memory=z.read('global_grid.nc4')) as d:
        y=np.asarray(d['lat'][:],float);x=np.asarray(d['lon'][:],float)
        iy=np.flatnonzero((y>=20)&(y<=50));ix=np.flatnonzero((x>=60)&(x<=110))
        yy=y[iy];xx=x[ix];years=[int(t.year) for t in nc.num2date(d['time'][:],d['time'].units)]
        if len(set(years))!=len(years):raise ValueError('WGMS years not unique')
        data={}
        for k in ('mwe','gt','mwe_sigma','gt_sigma','area_km2'):
            data[k]=arr(d[k][:,iy,ix])
        rows={}
        X,Y=np.meshgrid(xx,yy)
        for i,year in enumerate(years):
            good=np.isfinite(data['mwe'][i]+data['gt'][i]+data['area_km2'][i])&(data['area_km2'][i]>0)
            rr=[]
            for a,b in np.argwhere(good):
                rr.append([float(Y[a,b]),float(X[a,b])]+[round(float(data[k][i,a,b]),6) if np.isfinite(data[k][i,a,b]) else None for k in ('mwe','gt','mwe_sigma','gt_sigma','area_km2')])
            rows[str(year)]=rr
    return pack('glaciers',str(years[-1]),{'WGMS':meta(WGMS,raw)},rows=rows,years=years,columns=['latitude','longitude','mwe','gt','mwe_sigma','gt_sigma','area_km2'],definition='WGMS modeled annual hydrological-end-year estimates, native 0.5° cells. Geographic windows overlap and are not administrative or official mountain boundaries.')
def build_lakes(raw):
    r=shapefile.Reader(dbf=io.BytesIO(raw));rows=[]
    for a in r.records():
        i,y,x,img,el,area=a[:6]
        if not -90<=y<=90 or not -180<=x<=180 or not area>0:raise ValueError('Invalid lake record')
        rows.append([i,round(float(y),6),round(float(x),6),str(img),float(el),round(float(area)/1e6,6)])
    return pack('lakes','2022–24',{'DBF':meta(LAKES,raw)},rows=rows,columns=['lake_id','latitude','longitude','image_id','elevation_m','area_km2'],definition='2022–24 inventory layer Glacial_Lake_2022.dbf; point locations and polygon-derived area, image acquisition dates may vary. Inventory not current flood status.')
def build_glo(centroid,annual):
    rows=[];series=[]
    for raw,fields,dst in [(centroid,'GLO_ID,LATITUDE,LONGITUDE,COUNTRY,BASIN,CONNECTIVITY,ELEVATION_MEAN,EXPANSION_RATE,EXPANSION_UNCERTAINTY,EXPANSION_RATE_SIG',rows),(annual,'GLO_ID,AREA_YEAR,AREA,AREA_UNCERTAINTY,TS_OUTLIER,START_DATE,END_DATE',series)]:
        with tempfile.NamedTemporaryFile(suffix='.gpkg') as f:
            f.write(raw);f.flush()
            with sqlite3.connect(f.name) as c:
                tables=c.execute('select table_name from gpkg_contents').fetchall()
                if len(tables)!=1:raise ValueError('Unexpected GPKG layers')
                t=tables[0][0].replace('"','""')
                for values in c.execute(f'SELECT {fields} FROM "{t}"'):
                    dst.append([round(x,8) if isinstance(x,float) else x for x in values])
    return pack('glo','2024',{'centroid':meta(GLO+'S2_20172024_NTB_GLOID_UniqueLakes_centroid_v1.02.gpkg/content',centroid),'annual':meta(GLO+'S2_20172024_NTB_GLOID_v1.02.gpkg/content',annual)},rows=rows,series=series,columns=['lake_id','latitude','longitude','country','basin','connectivity','elevation_m','expansion_km2_y','uncertainty_km2_y','significant'],series_columns=['lake_id','year','area_km2','uncertainty_km2','outlier','start_date','end_date'],definition='Independent GLO Sentinel-2 inventory; not linked by ID to Kumar–Vijay. Provider classification and area uncertainties retained; expansion is not a hazard prediction.')
GFS='https://noaa-gfs-bdp-pds.s3.amazonaws.com/'
CIT['gfs_snow']='NOAA NCEP operational GFS 0.25° analysis (f000, 00 UTC), NOAA Open Data Dissemination AWS archive: https://registry.opendata.aws/noaa-gfs-bdp-pds/. Model-derived snow depth and SWE, not station measurements.'
def gfs_url(day):
    s=day.replace('-','');return f'{GFS}gfs.{s}/00/atmos/gfs.t00z.pgrb2.0p25.f000'
def gfs_key(day):return 'gfs_snow_'+day.replace('-','')
def gfs_dates():
    days=set()
    for f in (ARCH,DATA/'latest'):
        for path in f.glob('gfs_snow_????????.json'):
            try:days.add(dated(read(path)['valid_through']))
            except (ValueError,KeyError,OSError,TypeError):continue
    return sorted(days)
def download_gfs(day):
    u=gfs_url(day);lines=download(u+'.idx',1_000_000).decode().strip().splitlines();result={}
    for i,line in enumerate(lines[:-1]):
        parts=line.split(':')
        if len(parts)<6 or parts[3] not in ('WEASD','SNOD') or parts[4]!='surface' or parts[5]!='anl':continue
        start=int(parts[1]);end=int(lines[i+1].split(':')[1])-1
        if not 0<end-start<5_000_000:raise ValueError('Invalid GRIB range')
        with urlopen(Request(u,headers={'Range':f'bytes={start}-{end}','User-Agent':'GlobalEarthDigitalTwin/COASTAL-V1.0Q'}),timeout=50) as r:
            if r.status!=206 or not r.headers.get('Content-Range','').startswith(f'bytes {start}-{end}/'):raise ValueError('Provider did not honor range')
            raw=r.read(end-start+2)
        if len(raw)!=end-start+1 or not raw.startswith(b'GRIB') or not raw.endswith(b'7777'):raise ValueError('Incomplete GRIB')
        result[parts[3]]=raw
    if set(result)!={'WEASD','SNOD'}:raise ValueError('Missing GFS fields')
    return result
def build_gfs(day,raws):
    from rasterio.io import MemoryFile
    dated(day);fields={};sources={};t=int(datetime.fromisoformat(day).replace(tzinfo=timezone.utc).timestamp())
    for code,key,unit,limit in [('WEASD','swe','[kg/(m^2)]',100000),('SNOD','depth','[m]',1000)]:
        with MemoryFile(raws[code]) as m:
            with m.open() as d:
                tag=d.tags(1)
                if d.count!=1 or d.shape!=(721,1440) or tag['GRIB_ELEMENT']!=code or tag['GRIB_UNIT']!=unit or int(tag['GRIB_VALID_TIME'].split()[0])!=t or int(tag['GRIB_FORECAST_SECONDS'].split()[0])!=0:raise ValueError('Unexpected GRIB metadata')
                y=np.array([d.xy(i,0)[1] for i in range(0,d.height,4)]);x=np.array([d.xy(0,i)[0] for i in range(0,d.width,4)])
                if not np.allclose(y,np.arange(90,-91,-1)) or not np.allclose(x,np.arange(-180,180)):raise ValueError('Unexpected GRIB grid')
                fields[key]=gridlist(boundcheck(arr(d.read(1,masked=True))[::4,::4],0,limit))
        sources[code]=dict(meta(gfs_url(day),raws[code]),message=code,subset='Single GRIB2 message from indexed HTTP range')
    return pack('gfs_snow',day,sources,lat=y.tolist(),lon=x.tolist(),fields=fields,definition='GFS 00 UTC f000 native 0.25° sampled every 1°. SWE kg/m² = mm water. Snow presence via threshold, not fractional cover. Grid-cell model values, not field measurements.')
def refresh():
    """Refresh independent current feeds; retain last good on failure."""
    result={};today=datetime.now(timezone.utc).date()
    for key,kind,dates,offset in [('ocean','ocean',ocean_dates(),1),('gfs_snow','gfs',gfs_dates(),0)]:
        success=False;errors=[]
        for lag in range(offset,8):
            day=(today-timedelta(days=lag)).isoformat()
            if dates and day<=dates[-1]:break
            try:
                if kind=='ocean':
                    urls=daily_urls(day);raws={}
                    for k,u in urls.items():
                        try:raws[k]=download(u)
                        except Exception:
                            if k!='sst':raise
                            urls[k]=daily_urls(day,False)[k];raws[k]=download(urls[k])
                    data=ocean(raws,urls,day);name=daykey(day)
                else:data=build_gfs(day,download_gfs(day));name=gfs_key(day)
                retain(name,data);success=True;result[key]={'status':'refreshed','valid_through':day};break
            except Exception as exc:errors.append(f'{day}: {type(exc).__name__}: {str(exc)[:160]}')
        if not success:result[key]={'status':'retained previous archive or cache' if dates else 'unavailable','valid_through':dates[-1] if dates else None,'errors':errors}
    return result
