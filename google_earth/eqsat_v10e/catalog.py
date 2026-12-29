"""Bounded ASF/CMR/USGS metadata retrieval with per-query provenance and retained snapshots."""
import hashlib,json,math,os,re,tempfile
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timedelta,timezone
from urllib.parse import urlsplit
from pathlib import Path
import requests
from . import DATA
ASF='https://api.daac.asf.alaska.edu/services/search/param'
CMR='https://cmr.earthdata.nasa.gov/search/collections.json'
USGS='https://earthquake.usgs.gov/fdsnws/event/1/query'
SOURCES={
'sentinel1_slc':{'platform':'Sentinel-1','processingLevel':'SLC'},
'nisar_gslc':{'shortName':'NISAR_L2_GSLC_V1'},
'nisar_gunw':{'shortName':'NISAR_L2_GUNW_V1'},
'nisar_gunw_provisional':{'shortName':'NISAR_L2_GUNW_PROVISIONAL_V1'},
'nisar_gunw_beta':{'shortName':'NISAR_L2_GUNW_BETA_V1'},
'nisar_gslc_provisional':{'shortName':'NISAR_L2_GSLC_PROVISIONAL_V1'},
'nisar_gslc_beta':{'shortName':'NISAR_L2_GSLC_BETA_V1'}}
DEFAULT_SOURCES=['sentinel1_slc','nisar_gslc','nisar_gunw','nisar_gunw_provisional']
REGIONS={
'karnataka':{'id':'karnataka','label':'Karnataka / Western Ghats research window','box':[73.97,11.52,77.57,15.12]},
'himalaya_west':{'id':'himalaya_west','label':'Western Himalaya research window','box':[73,30,78,35]},
'himalaya_central':{'id':'himalaya_central','label':'Central Himalaya research window','box':[80,26,88,31]},
'himalaya_east':{'id':'himalaya_east','label':'Eastern Himalaya research window','box':[88,26,95,30]},
}
HOSTS={'datapool.asf.alaska.edu','nisar.asf.earthdatacloud.nasa.gov','aria.asf.alaska.edu','asf.earthdatacloud.nasa.gov'}
def now():return datetime.now(timezone.utc)
def iso(t):return t.astimezone(timezone.utc).isoformat().replace('+00:00','Z')
def date(t):
    x=datetime.fromisoformat(str(t).replace('Z','+00:00'))
    if x.tzinfo is None:raise ValueError('UTC offset required')
    return x.astimezone(timezone.utc)
def bbox(b):
    if len(b)!=4:raise ValueError('Four bounding coordinates required')
    w,s,e,n=map(float,b)
    if not -180<=w<e<=180 or not -90<=s<n<=90 or e-w>30 or n-s>30:raise ValueError('Bounded non-antimeridian research window required')
    return [w,s,e,n]
def sha(b):return hashlib.sha256(b).hexdigest()
def canonical(x):return json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def write(path,d):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:tmp=f.name;f.write(canonical(d))
    os.replace(tmp,path)
def get_json(url,params,max_bytes=8_000_000):
    if url not in (ASF,CMR,USGS):raise ValueError('Only fixed public metadata endpoints allowed')
    chunks=[];size=0
    with requests.get(url,params=params,timeout=(8,30),stream=True,headers={'Accept':'application/json','User-Agent':'GlobalEarthDigitalTwin/EQSAT-V1.0E research dashboard'}) as r:
        r.raise_for_status()
        for c in r.iter_content(65536):
            chunks.append(c);size+=len(c)
            if size>max_bytes:raise ValueError('Oversized provider response')
    raw=b''.join(chunks);return json.loads(raw),sha(raw)
def clean_url(url):
    if not isinstance(url,str):return ''
    try:
        p=urlsplit(url)
        if p.scheme=='https' and p.hostname in HOSTS and p.port in (None,443) and not(p.username or p.password or p.query or p.fragment) and re.fullmatch(r'[A-Za-z0-9_.-]+\.(zip|h5|nc)',p.path.rsplit('/',1)[-1]):return url
    except ValueError:pass
    return ''
def polygons(geom):
    if not isinstance(geom,dict):raise ValueError('Invalid geometry')
    c=geom.get('coordinates');p=[c] if geom.get('type')=='Polygon' else c if geom.get('type')=='MultiPolygon' else None
    if not p or not isinstance(p,list):raise ValueError('Unsupported footprint')
    n=0;out=[]
    for poly in p:
        if not poly:raise ValueError('Empty polygon')
        rings=[]
        for ring in poly:
            n+=len(ring)
            if n>10000 or len(ring)<4:raise ValueError('Oversized/invalid polygon')
            q=[]
            for pt in ring:
                x,y=map(float,pt[:2])
                if not -180<=x<=180 or not -90<=y<=90:raise ValueError('Invalid coordinate')
                q.append([x,y])
            if q[0]!=q[-1]:raise ValueError('Open polygon ring')
            rings.append(q)
        out.append(rings)
    return out
def txt(x):return '' if x is None else str(x)[:500]
def normalize(source,f):
    p=f['properties'];spec=SOURCES[source];level='SLC' if source=='sentinel1_slc' else 'GSLC' if 'gslc' in source else 'GUNW'
    if p.get('processingLevel')!=level:raise ValueError('Unexpected processing level')
    if source!='sentinel1_slc' and p.get('collectionName')!=spec['shortName']:raise ValueError('Collection edition mismatch')
    if source=='sentinel1_slc' and not txt(p.get('platform')).upper().startswith('SENTINEL-1'):raise ValueError('Unexpected platform')
    i=txt(p['fileID']);a,b=date(p['startTime']),date(p['stopTime'])
    if not i or b<a:raise ValueError('Invalid product interval')
    return {'id':i,'source':source,'platform':txt(p.get('platform')),'product':level,'collection':txt(p.get('collectionName')),'start_utc':iso(a),'end_utc':iso(b),'path':txt(p.get('pathNumber')),'frame':txt(p.get('frameNumber')),'direction':txt(p.get('flightDirection')).upper(),'beam':txt(p.get('beamModeType')),'polarization':txt(p.get('polarization') or p.get('mainBandPolarization')),'maturity':txt(p.get('productionConfiguration')),'url':clean_url(p.get('url')),'polygons':polygons(f['geometry'])}
def query(source,region,start,end,limit=16,getter=get_json):
    b=bbox(region['box']);t0,t1=date(start),date(end)
    if source not in SOURCES or t1<=t0 or t1-t0>timedelta(days=366) or not 1<=limit<=50:raise ValueError('Invalid query bounds')
    x,y,X,Y=b;params={**SOURCES[source],'intersectsWith':f'POLYGON(({x} {y},{X} {y},{X} {Y},{x} {Y},{x} {y}))','start':iso(t0),'end':iso(t1),'maxResults':limit,'output':'geojson'}
    d,h=getter(ASF,params)
    if d.get('type')!='FeatureCollection' or not isinstance(d.get('features'),list) or len(d['features'])>limit:raise ValueError('Invalid ASF collection')
    rows={}
    for f in d['features']:
        r=normalize(source,f);rows[r['id']]=r
    t=iso(now())
    return {'region_id':region['id'],'source':source,'query_box':b,'query_start_utc':iso(t0),'query_end_utc':iso(t1),'checked_utc':t,'retrieved_utc':t,'status':'fetched','raw_sha256':h,'limited':len(d['features'])>=limit,'rows':sorted(rows.values(),key=lambda a:a['start_utc'],reverse=True)}
def collection_editions(getter=get_json):
    out=[];hashes=[]
    for p in ('GUNW','GSLC'):
        d,h=getter(CMR,{'short_name':'NISAR_L2_'+p+'*','options[short_name][pattern]':'true','page_size':50});hashes.append(h)
        for c in d['feed']['entry']:
            n=txt(c.get('short_name') or c.get('entry_id'))
            if n in [v.get('shortName') for v in SOURCES.values()]:out.append({'short_name':n,'title':txt(c.get('dataset_id')),'version':txt(c.get('version_id')),'cloud_hosted':bool(c.get('cloud_hosted'))})
    return {'status':'fetched','retrieved_utc':iso(now()),'rows':sorted(out,key=lambda x:x['short_name']),'raw_sha256':hashes}
def recent_events(at,getter=get_json):
    d,h=getter(USGS,{'format':'geojson','starttime':iso(at-timedelta(days=7)),'endtime':iso(at),'minmagnitude':5.5,'orderby':'time','limit':3})
    if d.get('type')!='FeatureCollection' or len(d['features'])>3:raise ValueError('Invalid USGS event collection')
    events=[]
    for f in d['features']:
        x,y,depth=map(float,f['geometry']['coordinates'][:3]);p=f['properties'];mag=float(p['mag'])
        if not -180<=x<=180 or not -90<=y<=90 or not math.isfinite(depth) or not math.isfinite(mag):raise ValueError('Invalid event')
        t=datetime.fromtimestamp(p['time']/1000,timezone.utc)
        i=txt(f['id'])
        if not re.fullmatch(r'[A-Za-z0-9_-]{1,80}',i):raise ValueError('Invalid event id')
        events.append({'id':i,'source':'USGS','lat':y,'lon':x,'depth_km':depth,'mag':mag,'time_utc':iso(t),'place':txt(p.get('place')),'status':txt(p.get('status'))})
    return {'status':'fetched','retrieved_utc':iso(now()),'raw_sha256':h,'rows':events}
def event_region(e):
    x,y=e['lon'],e['lat'];w,s,E,N=x-1.4,max(-90,y-1.4),x+1.4,min(90,y+1.4)
    # Do not create a misleading single window across antimeridian; skip such anchors.
    if w< -180 or E>180 or s>=N:return None
    return {'id':'event-'+e['id'],'label':e['place'],'box':[w,s,E,N],'event':e}
def refresh(at=None,previous=None,regions=None,sources=None,days=30,queryer=query,events_getter=recent_events,editions_getter=collection_editions,include_events=True):
    at=at or now();regions=list(regions or REGIONS.values());sources=list(sources or DEFAULT_SOURCES)
    if not 1<=days<=90 or not 1<=len(regions)<=8 or len(sources)!=len(set(sources)) or any(s not in SOURCES for s in sources):raise ValueError('Invalid schedule')
    try:ev=events_getter(at) if include_events else {'status':'not_requested','retrieved_utc':None,'rows':[]}
    except Exception:ev=dict((previous or {}).get('events',{'retrieved_utc':None,'rows':[]}),status='retained' if (previous or {}).get('events',{}).get('retrieved_utc') else 'unavailable')
    try:ed=editions_getter()
    except Exception:ed=dict((previous or {}).get('editions',{'retrieved_utc':None,'rows':[]}),status='retained' if (previous or {}).get('editions',{}).get('retrieved_utc') else 'unavailable')
    for e in ev['rows']:
        r=event_region(e)
        if r and r['id'] not in [a['id'] for a in regions]:regions.append(r)
    old={(p['region_id'],p['source']):p for p in (previous or {}).get('packets',[])}
    def work(j):
        r,s=j;t0=iso(at-timedelta(days=days));t1=iso(at)
        try:return queryer(s,r,t0,t1)
        except Exception as ex:
            prior=old.get((r['id'],s));msg=type(ex).__name__
            if prior and prior.get('retrieved_utc') and bbox(r['box'])==prior.get('query_box'):return dict(prior,status='retained',checked_utc=iso(now()),error=msg,requested_start_utc=t0,requested_end_utc=t1)
            return {'region_id':r['id'],'source':s,'query_box':bbox(r['box']),'query_start_utc':t0,'query_end_utc':t1,'checked_utc':iso(now()),'retrieved_utc':None,'status':'unavailable','error':msg,'limited':False,'rows':[]}
    with ThreadPoolExecutor(max_workers=5) as pool:packets=list(pool.map(work,[(r,s) for r in regions for s in sources]))
    return {'schema':'eqsat-v1.0e','checked_utc':iso(now()),'regions':regions,'packets':packets,'events':ev,'editions':ed,'warning':'Bounded provider metadata only; no imagery or detected deformation. Query results may be truncated. Research windows are not jurisdiction boundaries.'}
def save(d,path):
    validate(d);write(path,{'payload':d,'sha256':sha(canonical(d))})
def validate(d):
    if d.get('schema')!='eqsat-v1.0e':raise ValueError('Schema mismatch')
    date(d['checked_utc']);ids=[r['id'] for r in d['regions']]
    if not 1<=len(ids)<=11 or len(ids)!=len(set(ids)):raise ValueError('Invalid regions')
    for r in d['regions']:bbox(r['box'])
    boxes={r['id']:bbox(r['box']) for r in d['regions']}
    seen=set()
    for p in d['packets']:
        k=(p['region_id'],p['source'])
        if k in seen or k[0] not in ids or k[1] not in SOURCES or p['status'] not in ('fetched','retained','unavailable'):raise ValueError('Invalid packet')
        seen.add(k);date(p['checked_utc']);date(p['query_start_utc']);date(p['query_end_utc']);
        if bbox(p['query_box'])!=boxes[k[0]]:raise ValueError('Packet box mismatch')
        if p['retrieved_utc']:date(p['retrieved_utc'])
        if p['status']=='unavailable' and (p['rows'] or p['retrieved_utc']):raise ValueError('Invalid unavailable packet')
        if p['status']!='unavailable' and not p['retrieved_utc']:raise ValueError('Missing retrieval provenance')
        if len(p['rows'])>50 or len({r['id'] for r in p['rows']})!=len(p['rows']):raise ValueError('Too many or duplicate rows')
        for r in p['rows']:
            if r['source']!=k[1] or date(r['end_utc'])<date(r['start_utc']) or r['url']!=clean_url(r['url']):raise ValueError('Invalid row')
            polygons({'type':'MultiPolygon','coordinates':r['polygons']})
    return d
def load(path):
    q=json.loads(Path(path).read_text());d=q['payload']
    if q['sha256']!=sha(canonical(d)):raise ValueError('Snapshot hash mismatch')
    return validate(d)
def local():
    found=[]
    for p in (DATA/'latest/catalogue.json',DATA/'archive/catalogue.json'):
        try:found.append(load(p))
        except (ValueError,KeyError,TypeError,OSError):pass
    return max(found,key=lambda d:date(d['checked_utc'])) if found else None
