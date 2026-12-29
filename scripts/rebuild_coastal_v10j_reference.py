"""Normalize acquired scientific sources into validated, dated archives."""
from pathlib import Path
import sys,json,io,shutil,csv,re,hashlib
import numpy as np,pandas as pd
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from live_engine.coastal_v10j import providers as p
from live_engine.coastal_v10j.xlsx_reader import xlsx
RAW=Path(sys.argv[1] if len(sys.argv)>1 else 'raw_j')
meta={}
for f in sorted(RAW.glob('meta*.json')):
    meta.update({k:v for k,v in json.loads(f.read_text()).items() if 'sha256' in v})
def src(f,url=None):
    b=(RAW/f).read_bytes();m=meta.get(f,{})
    return p.source(m.get('url',url or ''),b,m.get('retrieved_utc'))
def put(name,o):p.save(p.ARCH/(name+'.json'),o);print(name,len(o.get('rows',[])),flush=True)
b=xlsx(RAW/'gmw3.xlsx');extent=b['Country Extent'];lower=b['Country Extent Lower CI'];upper=b['Country Extent Upper CI'];yrs={k:int(v) for k,v in extent[0].items() if k not in ('A','B')}
records=[]
for r,l,h in zip(extent[1:],lower[1:],upper[1:]):
    if r.get('B')=='Global (km2)':continue
    name=r['B'];code=r.get('A','GLOBAL')
    for k,year in yrs.items():
        v,lo,hi=[float(x[k])/100 for x in (r,l,h)]
        if not all(np.isfinite([v,lo,hi])) or min(v,lo,hi)<0 or lo>hi:raise ValueError('Invalid confidence interval bounds')
        records.append(dict(code=code,name='Global' if code=='GLOBAL' else name,year=year,area_km2=v,ci_low_km2=lo,ci_high_km2=hi,ci_contains_estimate=(lo<=v<=hi)))
put('gmw_history',dict(kind='Global Mangrove Watch v3.0, published extent estimates and confidence limits (11 mapped epochs)',rows=records,valid_through='2020',sources=[src('gmw3.xlsx')]))
rows=[]
for r in xlsx(RAW/'gmw2020.xlsx')['v4019_mng_extent'][1:]:
    if r.get('B')=='Total Area (km2)':continue
    rows.append(dict(code=r.get('A','GLOBAL'),name=r['B'] if 'A' in r else 'Global',area_km2=float(r['C'])/100,year=2020))
put('gmw_v4',dict(kind='Global Mangrove Watch v4.0.19 2020 remapped baseline (NOT comparable to v3 as change)',rows=rows,valid_through='2020',sources=[src('gmw2020.xlsx')]))
tiles=json.loads((RAW/'gmwtiles.geojson').read_text());rows=[]
for f in tiles['features']:
    v=np.asarray(f['geometry']['coordinates'][0]);x,y=v[:,0],v[:,1]
    rows.append(dict(name=f['properties']['tile'],lon=float((x.min()+x.max())/2),lat=float((y.min()+y.max())/2),west=float(x.min()),east=float(x.max()),south=float(y.min()),north=float(y.max())))
put('gmw_tiles',dict(kind='GMW v3.0 source tile footprints (tile coverage, not mangrove sites or mapped area)',rows=rows,valid_through='2020',sources=[src('gmwtiles.geojson')]))
for name,f,table in [('fsi_states','fsi_state_2023.csv','3.3'),('fsi_karnataka','fsi_karnataka_2023.csv','3.4')]:
    df=pd.read_csv(p.DATA/f);raw=(p.DATA/f).read_bytes();srcurl='https://fsi.nic.in/uploads/isfr2023/isfr_book_eng-vol-1_2023.pdf#page='+('130' if table=='3.3' else '131')
    put(name,dict(kind='Forest Survey of India ISFR 2023, Table '+table+' (transcribed official raster assessment)',rows=df.to_dict('records'),valid_through='2023 assessment',sources=[dict(url=srcurl,table=table,transcribed_csv_sha256=p.sha(raw),retrieved_utc='2026-12-25')]))
put('reef_stations',p.parse_stations((RAW/'stations.xlsx').read_bytes(),(RAW/'reef.html').read_bytes(),[src('stations.xlsx'),src('reef.html')]))
for name,k in [('Lakshadweep, India','lakshadweep'),('Maldives','maldives')]:
    put('reef_'+k,p.parse_rvs((RAW/(k+'.txt')).read_bytes(),name,[src(k+'.txt')]))
for key,(ident,var,unit) in p.OLD.items():
    for region in ('global','india','karnataka','history'):
        f=f'{key}_{region}.csv'
        if not (RAW/f).exists():continue
        o=p.parse_grid((RAW/f).read_bytes(),var,unit,'NOAA archived 9 km MSL12 DINEOF satellite-derived gap-filled analysis (S-NPP, NOAA-20, Sentinel-3A)',region,[src(f)])
        # Full-resolution India download is intentionally reduced in the packaged archive:
        # keep every fourth row/column outside west-Karnataka window, retain local actual cells.
        if region=='india':
            y=sorted(set(r['lat'] for r in o['rows']));x=sorted(set(r['lon'] for r in o['rows']))
            if len(y)>100:
                yy=set(y[::4]);xx=set(x[::4])
                local=[r for r in o['rows'] if 12<=r['lat']<=15.5 and 72<=r['lon']<=75.5]
                if local:put(key+'_karnataka',dict(**{k:v for k,v in o.items() if k not in ('rows','region','requested_cells','missing_cells','bounds')},rows=local,region='karnataka',requested_cells=None,missing_cells=None,bounds=[12,15.5,72,75.5],sampling='valid local subset from full India response'))
                o.update(rows=[r for r in o['rows'] if r['lat'] in yy and r['lon'] in xx],sampling='valid rows; stride 4 subset of India response',requested_cells=None,missing_cells=None)
        put(key+'_'+region,o)
for region in ('global','karnataka'):
    f=f'chl_recent_{region}.csv'
    if (RAW/f).exists():put('chl_recent_'+region,p.parse_grid((RAW/f).read_bytes(),'chlor_a','mg m^-3','NOAA-20 VIIRS Level-3 daily near-real-time chlorophyll retrieval (not gap-filled; missing/cloud/land omitted)',region,[src(f)]))
for f in ['gmw_pair.npz','gmw_pair.json']:
    if (RAW/f).exists():shutil.copyfile(RAW/f,p.ARCH/f)
