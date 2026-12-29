"""NGL position solution parser and robust pre/post window contrasts."""
from datetime import datetime,date,timedelta,timezone
import csv,io,json,re,math,hashlib,os,tempfile
from pathlib import Path
import numpy as np
from . import DATA
BASE='https://geodesy.unr.edu/gps_timeseries/IGS20/tenv3/IGS20/'
STATIONS={
 'IISC':{'name':'Bengaluru, Karnataka, India','lat':13.021,'lon':77.570,'region':'Karnataka'},
 'AREQ':{'name':'Arequipa, Peru','lat':-16.466,'lon':-71.493,'region':'Peru'},
}
FIELDS=['station','date','east_m','north_m','up_m','sigma_e_m','sigma_n_m','sigma_u_m']
def utc():return datetime.now(timezone.utc).isoformat()
def sha(raw):return hashlib.sha256(raw).hexdigest()
def check_rows(rows):
    if not rows or len(rows)>20000:raise ValueError('No rows or too many rows')
    keys=set()
    for r in rows:
        if not re.fullmatch('[A-Z0-9]{4}',r['station']):raise ValueError('Invalid station ID')
        d=date.fromisoformat(r['date'])
        if d>date.today()+timedelta(days=1) or d.year<1980:raise ValueError('Invalid solution date')
        key=(r['station'],r['date'])
        if key in keys:raise ValueError('Duplicate daily station record')
        keys.add(key)
        for k in FIELDS[2:]:
            n=float(r[k])
            if not math.isfinite(n) or abs(n)>1e7 or k.startswith('sigma') and not 0<n<=100:raise ValueError('Invalid position/uncertainty')
    return sorted(rows,key=lambda r:(r['station'],r['date']))

def parse_tenv3(raw,station):
    # Header-based parsing; integer offsets are included, not discarded.
    # Do not guess column positions if the provider changes its format.
    lines=raw.decode('ascii').splitlines()
    if len(lines)<2:raise ValueError('Empty tenv3')
    header=[re.sub('[^a-z0-9]','',x.lower()) for x in lines[0].split()]
    def col(*names):
        for n in names:
            if n in header:return header.index(n)
        raise ValueError('Unexpected tenv3 column: '+names[0])
    ix=[col('site','station'),col('yymmmdd'),col('e0m','e0'),col('eastm','east'),col('n0m','n0'),col('northm','north'),col('u0m','u0'),col('upm','up'),col('sigem','sige'),col('signm','sign'),col('sigum','sigu')]
    rows=[]
    for line in lines[1:]:
        if not line.strip():continue
        a=line.split()
        if len(a)!=len(header):raise ValueError('Malformed tenv3 row')
        s,dt,e0,e,n0,n,u0,u,se,sn,su=[a[i] for i in ix]
        if s!=station:raise ValueError('Wrong station')
        day=datetime.strptime(dt,'%y%b%d').date().isoformat()
        rows.append(dict(zip(FIELDS,(s,day,float(e0)+float(e),float(n0)+float(n),float(u0)+float(u),float(se),float(sn),float(su)))))
    return check_rows(rows)

def parse_csv(raw):
    reader=csv.DictReader(io.StringIO(raw.decode('utf-8-sig')))
    if reader.fieldnames!=FIELDS:raise ValueError('Exact CSV columns required: '+','.join(FIELDS))
    rows=[]
    for r in reader:
        if None in r or any(v is None for v in r.values()):raise ValueError('Invalid CSV row')
        rows.append({k:float(v) if k in FIELDS[2:] else v for k,v in r.items()})
        if len(rows)>20000:raise ValueError('Too many rows')
    return check_rows(rows)

def csv_bytes(rows):
    b=io.StringIO();w=csv.DictWriter(b,fieldnames=FIELDS,lineterminator='\n');w.writeheader();w.writerows(check_rows(rows));return b.getvalue().encode()

def contrast(rows,event,days=14):
    """Difference between component medians, excluding event day; not a causal estimate."""
    rows=check_rows(rows)
    if len({r['station'] for r in rows})!=1 or not 3<=days<=90:raise ValueError('One station, 3–90-day windows required')
    d=date.fromisoformat(str(event));pre=[r for r in rows if d-timedelta(days=days)<=date.fromisoformat(r['date'])<d]
    post=[r for r in rows if d<date.fromisoformat(r['date'])<=d+timedelta(days=days)]
    if min(len(pre),len(post))<3:raise ValueError('At least 3 daily solutions on each side of event are required')
    a=np.array([[r[k] for k in FIELDS[2:5]] for r in pre]);b=np.array([[r[k] for k in FIELDS[2:5]] for r in post])
    ma=np.median(a,axis=0);mb=np.median(b,axis=0)
    # Robust scatter estimate, not a formal confidence interval (serial correlation).
    mad=lambda v,m:1.4826*np.median(abs(v-m),axis=0)*1000
    dmm=(mb-ma)*1000
    return dict(station=rows[0]['station'],event_date=str(d),window_days=days,n_pre=len(pre),n_post=len(post),east_mm=float(dmm[0]),north_mm=float(dmm[1]),up_mm=float(dmm[2]),horizontal_mm=float(np.hypot(*dmm[:2])),pre_scatter_mm=mad(a,ma).tolist(),post_scatter_mm=mad(b,mb).tolist(),classification='Window median contrast; no causal attribution or formal significance')

def fetch(station,session=None):
    import requests
    if station not in STATIONS:raise ValueError('Station not registered')
    u=BASE+station+'.tenv3'
    ss=session or requests.Session()
    with ss.get(u,timeout=(10,45),stream=True,headers={'User-Agent':'Global Earth Digital Twin research dashboard'}) as resp:
        resp.raise_for_status();raw=bytearray()
        for b in resp.iter_content(65536):
            raw.extend(b)
            if len(raw)>12_000_000:raise ValueError('Provider file too large')
    rows=parse_tenv3(bytes(raw),station)
    # Latest 400 days for publication, exact source date range retained.
    cutoff=date.fromisoformat(rows[-1]['date'])-timedelta(days=399)
    retained=[r for r in rows if date.fromisoformat(r['date'])>=cutoff]
    return {'schema':'eqsat-gnss-1','station':station,'frame':'IGS20','source_url':u,'retrieved_utc':utc(),'source_sha256':sha(raw),'first_source_date':rows[0]['date'],'last_source_date':rows[-1]['date'],'rows':retained}

def load_packet(path,station):
    d=json.loads(Path(path).read_text())
    if d.get('schema')!='eqsat-gnss-1' or d.get('station')!=station or d.get('frame')!='IGS20' or d.get('source_url')!=BASE+station+'.tenv3':raise ValueError('Wrong GNSS provenance')
    if not re.fullmatch('[0-9a-f]{64}',d.get('source_sha256','')):raise ValueError('Invalid provenance hash')
    d['rows']=check_rows(d['rows'])
    if any(r['station']!=station for r in d['rows']) or d['rows'][-1]['date']!=d['last_source_date']:raise ValueError('Packet station/date mismatch')
    return d

def atomic(path,raw):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:f.write(raw);p=f.name
    try:os.replace(p,path)
    finally:
        if os.path.exists(p):os.unlink(p)

def publish():
    output=DATA/'gnss';statuses=[]
    for station in STATIONS:
        p=output/(station+'.json')
        old=None
        try:old=load_packet(p,station)
        except (OSError,ValueError,KeyError):pass
        try:
            new=fetch(station)
            if old and new['last_source_date']<old['last_source_date']:raise ValueError('Provider epoch rollback')
            atomic(p,json.dumps(new,allow_nan=False,indent=1).encode());statuses.append({'station':station,'status':'fetched','last_solution':new['last_source_date'],'retrieved_utc':new['retrieved_utc']})
        except Exception as e:
            # No credentials or raw server body in status.
            statuses.append({'station':station,'status':'retained' if old else 'unavailable','error_type':type(e).__name__,'http_status':getattr(getattr(e,'response',None),'status_code',None),'last_solution':old['last_source_date'] if old else None})
    atomic(output/'status.json',json.dumps({'checked_utc':utc(),'stations':statuses},indent=2).encode())
    return statuses
