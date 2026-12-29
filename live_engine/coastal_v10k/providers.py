"""Dated provider snapshots, bounded downloads, strict normalization, atomic publication."""
from pathlib import Path
from datetime import datetime, timezone, timedelta
from urllib.request import Request, urlopen
from urllib.parse import urlencode
import json, math, hashlib, tempfile, os, re, concurrent.futures, csv, io

ROOT=Path(__file__).resolve().parents[2]
DATA=ROOT/'data/coastal_v10k'
ARCH=DATA/'archive'
MICRO='https://services2.arcgis.com/C8EMgrsFcRFL6LrL/ArcGIS/rest/services/Marine_Microplastics_WGS84/FeatureServer/0'
SAR='https://catalogue.dataspace.copernicus.eu/odata/v1/Products'
REGIONS={'Global':(-180,180,-90,90),'India-region window':(65,99,5,25),'Karnataka-region window':(72,75.6,12,16)}
FIELDS={'OBJECTID':'id','Latitude__degree_':'lat','Longitude_degree_':'lon','Location_Oceans':'ocean','Location_Regions':'region','Location_SubRegions':'subregion','Country':'country','State':'state','Beach_Location':'beach','Medium':'medium','Sampling_Method':'method','Mesh_size__mm_':'mesh_mm','Water_Sample_Depth__m_':'depth_m','Microplastics_measurement':'value','Unit':'unit','Short_Reference':'reference','DOI':'doi','NCEI_Accession_No':'accession','Date_m_d_yyyy':'date'}
UNITS={'pieces/m3','pieces/10 mins','pieces kg-1 d.w.'}
def now():return datetime.now(timezone.utc)
def sha(b):return hashlib.sha256(b).hexdigest()
def canonical(v):return json.dumps(v,sort_keys=True,ensure_ascii=False,allow_nan=False,separators=(',',':')).encode()
def utc(s):
    v=datetime.fromisoformat(s.replace('Z','+00:00'))
    if v.tzinfo is None:raise ValueError('Timezone required')
    return v.astimezone(timezone.utc)
def point(lat,lon):
    y,x=float(lat),float(lon)
    if not math.isfinite(y+x) or not -90<=y<=90 or not -180<=x<=180:raise ValueError('Invalid coordinate')
    return y,x
def download(u,limit=12_000_000):
    with urlopen(Request(u,headers={'User-Agent':'GlobalEarthDigitalTwin/1.0K'}),timeout=65) as r:b=r.read(limit+1)
    if not 0<len(b)<=limit:raise ValueError('Empty or oversized response')
    return b
def provenance(u,b):return {'url':u,'sha256':sha(b),'retrieved_utc':now().isoformat()}
def atomic(path,payload):
    path.parent.mkdir(parents=True,exist_ok=True);raw=canonical(payload);wrapped=canonical({'sha256':sha(raw),'payload':payload})
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:f.write(wrapped);name=f.name
    os.replace(name,path)
def checked(path):
    j=json.loads(path.read_bytes());d=j['payload']
    if sha(canonical(d))!=j['sha256']:raise ValueError('Checksum mismatch')
    return d
def load(key):
    if not re.fullmatch('[a-z0-9_]+',key):raise ValueError('Invalid key')
    for root,desc in ((DATA/'latest','Refreshed local provider snapshot'),(ARCH,'Bundled dated archive')):
        try:return checked(root/(key+'.json')),desc
        except (OSError,ValueError,KeyError):pass
    raise FileNotFoundError(key)
def retain(key,p):
    try:old,_=load(key)
    except FileNotFoundError:old=None
    # Empty catalogue is legitimate but must never replace useful archive. The
    # query can return older scenes due to window shift; reject last scene rollback.
    if not p.get('rows'):raise ValueError('Empty refreshed dataset; previous retained')
    if old and p['valid_through']<old['valid_through']:raise ValueError('Provider date rollback')
    atomic(DATA/'latest'/(key+'.json'),p)
def parse_count(raw):
    q=json.loads(raw)
    if 'error' in q or type(q.get('count')) is not int or not 1<=q['count']<=100000:raise ValueError('Invalid record count')
    return q['count']
def micro_url(offset,n=2000):
    return MICRO+'/query?'+urlencode(dict(where='1=1',outFields=','.join(FIELDS),returnGeometry='false',orderByFields='OBJECTID ASC',resultRecordCount=n,f='json',resultOffset=offset))
def count_url():return MICRO+'/query?'+urlencode(dict(where='1=1',returnCountOnly='true',f='json'))
def parse_micro(pages,count,sources,stamp):
    rows=[];seen=set()
    for raw in pages:
        q=json.loads(raw)
        if 'error' in q or not isinstance(q.get('features'),list):raise ValueError('ArcGIS response failed')
        for f in q['features']:
            a=f['attributes'];r={dst:a[src] for src,dst in FIELDS.items()}
            if type(r['id']) is not int or r['id'] in seen:raise ValueError('Duplicate/invalid provider ID')
            seen.add(r['id']);r['lat'],r['lon']=point(r['lat'],r['lon'])
            d=datetime.fromtimestamp(r['date']/1000,timezone.utc)
            if not datetime(1900,1,1,tzinfo=timezone.utc)<=d<=utc(stamp):raise ValueError('Invalid sample time')
            r['date']=d.date().isoformat()
            if r['unit'] not in UNITS:raise ValueError('Unrecognized unit; inspect metadata')
            if r['value'] is not None:
                v=float(r['value'])
                if not math.isfinite(v) or v<0:raise ValueError('Invalid concentration')
                r['value']=v
            # Nur dles records in the public layer use a separate standardised
            # categorical amount field; null numeric measurement stays null.
            for col in ('mesh_mm','depth_m'):
                if r[col] is not None:
                    v=float(r[col])
                    if not math.isfinite(v):raise ValueError('Invalid ancillary value')
                    r[col]=v
            rows.append(r)
    if len(rows)!=count or len(seen)!=count:raise ValueError('Incomplete archive pagination')
    rows.sort(key=lambda q:q['id'])
    return {'kind':'NOAA NCEI marine microplastics archive (heterogeneous sample methods and units; archive, not live concentration field)','rows':rows,'valid_through':max(q['date'] for q in rows),'first_sample':min(q['date'] for q in rows),'retrieved_utc':stamp,'source_count':count,'sources':sources}
def refresh_micro():
    u=count_url();b=download(u,1000000);c=parse_count(b);requests=[micro_url(i) for i in range(0,c,2000)]
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as ex:pages=list(ex.map(download,requests))
    b2=download(u,1000000)
    if parse_count(b2)!=c:raise ValueError('Source count changed during retrieval')
    stamp=now().isoformat();o=parse_micro(pages,c,[provenance(u,b)]+[provenance(x,z) for x,z in zip(requests,pages)]+[provenance(u,b2)],stamp)
    retain('microplastics',o);return o
def sar_url(start,end):
    a,b=utc(start),utc(end)
    if not (a<b and (b-a).days<=31):raise ValueError('Catalogue window must be 1–31 days')
    s="Collection/Name eq 'SENTINEL-1' and contains(Name,'_GRDH_') and ContentDate/Start ge "+a.strftime('%Y-%m-%dT%H:%M:%S.000Z')+" and ContentDate/Start lt "+b.strftime('%Y-%m-%dT%H:%M:%S.000Z')+" and OData.CSC.Intersects(area=geography'SRID=4326;POLYGON ((72 12, 75 12, 75 16, 72 16, 72 12))')"
    return SAR+'?'+urlencode({'$filter':s,'$top':100,'$orderby':'ContentDate/Start desc','$select':'Id,Name,ContentDate,GeoFootprint,Online'})
def parse_sar(raw,sources,stamp):
    q=json.loads(raw)
    if not isinstance(q.get('value'),list) or q.get('@odata.nextLink') or len(q['value'])>=100:raise ValueError('Invalid/truncated catalogue')
    rows=[];seen=set()
    for o in q['value']:
        n=o['Name'];i=o['Id'];d=utc(o['ContentDate']['Start']);e=utc(o['ContentDate']['End'])
        if i in seen or not re.fullmatch(r'[0-9a-fA-F-]{36}',i) or not n.startswith(('S1A_','S1B_','S1C_','S1D_')) or '_GRDH_' not in n or not d<=e<=utc(stamp):raise ValueError('Invalid scene')
        g=o['GeoFootprint']
        if not g or g['type'] not in ('Polygon','MultiPolygon'):raise ValueError('Missing polygon')
        poly=[g['coordinates']] if g['type']=='Polygon' else g['coordinates']
        for rings in poly:
            if not rings:raise ValueError('Empty polygon')
            for ring in rings:
                if len(ring)<4 or ring[0]!=ring[-1]:raise ValueError('Open polygon')
                for x,y in ring:point(y,x)
        seen.add(i)
        rows.append(dict(id=i,name=n,start=d.isoformat(),end=e.isoformat(),online=bool(o['Online']),geometry=g))
    rows.sort(key=lambda r:r['start'],reverse=True)
    return {'kind':'Copernicus Sentinel-1 GRD catalogue footprints only (metadata, NOT oil detections or SAR images)','rows':rows,'valid_through':rows[0]['start'] if rows else '', 'retrieved_utc':stamp,'sources':sources}
def refresh_sar():
    end=now();start=end-timedelta(days=24);u=sar_url(start.isoformat(),end.isoformat());b=download(u,3000000);o=parse_sar(b,[provenance(u,b)],now().isoformat());retain('sar_catalogue',o);return o
