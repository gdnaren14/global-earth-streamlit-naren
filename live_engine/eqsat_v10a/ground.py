"""Bounded live public catalogue retrieval. Distinct agency solutions, no inferred events."""
from pathlib import Path
from datetime import datetime,timedelta,timezone
from html.parser import HTMLParser
from urllib.parse import urlencode,urlsplit
from urllib.request import Request,urlopen
from urllib.error import HTTPError
from threading import RLock
import json,math,time,hashlib,os,tempfile
ROOT=Path(__file__).resolve().parents[2];DATA=ROOT/'data/eqsat_v10a/ground';ARCH=DATA/'archive';LATEST=DATA/'latest'
WEEK='https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/all_week.geojson'
USGS_QUERY='https://earthquake.usgs.gov/fdsnws/event/1/query'
NCS='https://riseq.seismo.gov.in/riseq/earthquake/recent_earthquake'
CENTER=(13.32,75.77) # approximate Chikkamagaluru city
TTL={'global':60,'local_usgs':300,'ncs':300}
IST=timezone(timedelta(hours=5,minutes=30))
def now():return datetime.now(timezone.utc)
def iso(t):return t.astimezone(timezone.utc).isoformat().replace('+00:00','Z')
def parse_time(t):
 d=datetime.fromisoformat(t.replace('Z','+00:00'))
 if d.tzinfo is None:raise ValueError('Naive timestamp')
 return d.astimezone(timezone.utc)
def numeric(v,lo,hi):
 if isinstance(v,bool):raise ValueError('Invalid number')
 v=float(v)
 if not math.isfinite(v) or not lo<=v<=hi:raise ValueError('Invalid numeric range')
 return v
def ms(x):return iso(datetime.fromtimestamp(numeric(x,0,4102444800000)/1000,timezone.utc))
def canonical(data):return json.dumps(data,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def checksum(b):return hashlib.sha256(b).hexdigest()
def local_url(at):
 return USGS_QUERY+'?'+urlencode(dict(format='geojson',starttime=(at-timedelta(days=30)).date().isoformat(),latitude=CENTER[0],longitude=CENTER[1],maxradiuskm=200,eventtype='earthquake',orderby='time',limit=5000))
def distance(lat,lon,y,x):
 a=math.radians(y-lat);b=math.radians(x-lon)
 h=math.sin(a/2)**2+math.cos(math.radians(lat))*math.cos(math.radians(y))*math.sin(b/2)**2
 return 6371.0088*2*math.asin(math.sqrt(max(0,min(1,h))))
def row(provider,eid,t,lat,lon,dep,mag,mt,place,status,url,updated=None):
 if not isinstance(eid,str) or not eid.strip():raise ValueError('Missing ID')
 lat=numeric(lat,-90,90);lon=numeric(lon,-180,180)
 if not isinstance(place,str):place=''
 return dict(id=eid,source=provider,time_utc=iso(parse_time(t)),lat=lat,lon=lon,depth_km=None if dep is None else numeric(dep,-30,800),mag=None if mag is None else numeric(mag,-5,10),mag_type=mt or 'unspecified',place=place,status=status or 'unspecified',url=url,updated_utc=updated)
def parse_usgs(raw):
 d=json.loads(raw)
 if d.get('type')!='FeatureCollection' or not isinstance(d.get('features'),list):raise ValueError('Not a USGS catalogue')
 m=d['metadata'];fs=d['features']
 if m.get('status',200)!=200 or ('count' in m and m['count']!=len(fs)) or len(fs)>20000:raise ValueError('Invalid metadata/count')
 gen=ms(m['generated']);rows={};skipped=0
 for f in fs:
  p=f['properties']
  if p.get('type')!='earthquake':skipped+=1;continue
  if f.get('type')!='Feature' or f['geometry']['type']!='Point' or len(f['geometry']['coordinates'])!=3:raise ValueError('Invalid event feature')
  x,y,z=f['geometry']['coordinates'];u=p.get('url') or ''
  if urlsplit(u).hostname!='earthquake.usgs.gov':u='https://earthquake.usgs.gov/earthquakes/eventpage/'+str(f['id'])
  au=ms(p.get('updated',p['time']));r=row('USGS',f['id'],ms(p['time']),y,x,z,p.get('mag'),p.get('magType'),p.get('place'),p.get('status'),u,au)
  if r['id'] not in rows or rows[r['id']]['updated_utc']<au:rows[r['id']]=r
 return list(rows.values()),gen,skipped
class NCSTable(HTMLParser):
 def __init__(self):
  super().__init__(convert_charrefs=True);self.active=False;self.complete=False;self.rows=[];self.cells=None;self.cell=None;self.href=None
 def handle_starttag(self,tag,attrs):
  a=dict(attrs)
  if tag=='table' and a.get('id')=='archive_eqs':self.active=True
  if not self.active:return
  if tag=='tr':self.cells=[];self.href=None
  elif tag in ('td','th') and self.cells is not None:self.cell=[]
  elif tag=='a' and self.cell is not None and '/earthquake/event/' in a.get('href',''):self.href=a['href']
 def handle_data(self,data):
  if self.active and self.cell is not None:self.cell.append(data)
 def handle_endtag(self,tag):
  if not self.active:return
  if tag in ('td','th') and self.cell is not None:self.cells.append(' '.join(''.join(self.cell).split()));self.cell=None
  elif tag=='tr' and self.cells:self.rows.append((self.cells,self.href));self.cells=None;self.cell=None
  elif tag=='table':self.active=False;self.complete=True
def parse_ncs(raw):
 t=NCSTable();t.feed(raw.decode('utf-8-sig',errors='strict'))
 if not t.complete or not t.rows or t.rows[0][0]!=['Origin Time','Lat','Long','Depth','Magnitude','Region','Location','Details']:raise ValueError('NCS table changed or incomplete')
 records={}
 for fields,url in t.rows[1:]:
  if len(fields)!=8 or not url:raise ValueError('Malformed NCS row')
  u=urlsplit(url);parts=u.path.split('/')
  if u.scheme!='https' or u.hostname!='riseq.seismo.gov.in' or not u.path.startswith('/riseq/earthquake/event/') or len(parts)!=6:raise ValueError('Invalid NCS event URL')
  dt=datetime.strptime(fields[0],'%Y-%m-%d %H:%M:%S IST').replace(tzinfo=IST)
  r=row('NCS',parts[4],iso(dt),fields[1],fields[2],fields[3],fields[4],'unspecified',fields[5]+' — '+fields[6],parts[5],url)
  if r['id'] in records and records[r['id']]!=r:raise ValueError('Conflicting NCS ID')
  records[r['id']]=r
 if not records:raise ValueError('Empty NCS table; coverage unknown')
 return list(records.values())
def packet(key,raw,url,retrieved,code=200):
 if key not in TTL or retrieved.tzinfo is None:raise ValueError('Invalid source/time')
 if key=='ncs':
  if code!=200 or url!=NCS:raise ValueError('Wrong NCS source')
  events=parse_ncs(raw);gen=None;skip=0
  coverage='NCS public HTML table, schema checked; current default query/pagination completeness unknown. Not a documented streaming API.'
 else:
  if key=='global' and url!=WEEK or key=='local_usgs' and not url.startswith(USGS_QUERY+'?'):raise ValueError('Wrong USGS source')
  if code==204 and key=='local_usgs' and not raw:events=[];gen=None;skip=0
  elif code==200:events,gen,skip=parse_usgs(raw)
  else:raise ValueError('Unexpected HTTP status')
  if key=='local_usgs' and any(distance(*CENTER,r['lat'],r['lon'])>200.05 for r in events):raise ValueError('Local query out-of-radius result')
  coverage='USGS all earthquakes past week summary' if key=='global' else 'USGS FDSN approximately 30-day radius 200 km around Chikkamagaluru; max 5000; not complete at small magnitudes.'
 # reject impossible future timestamps, tolerate small clock differences
 if any(parse_time(r['time_utc'])>retrieved+timedelta(minutes=10) for r in events) or gen and parse_time(gen)>retrieved+timedelta(minutes=10):raise ValueError('Future provider data')
 return dict(schema='eqg-v10a-1',key=key,source='NCS' if key=='ncs' else 'USGS',url=url,http_status=code,retrieved_utc=iso(retrieved),provider_generated_utc=gen,coverage=coverage,skipped_non_earthquake=skip,raw_sha256=checksum(raw),events=sorted(events,key=lambda r:r['time_utc'],reverse=True))
def validate(obj,key):
 if obj.get('schema')!='eqg-v10a-1' or obj.get('key')!=key or not isinstance(obj.get('events'),list) or len(obj['events'])>20000:raise ValueError('Invalid stored packet')
 expected_source='NCS' if key=='ncs' else 'USGS'
 if obj.get('source')!=expected_source or not isinstance(obj.get('raw_sha256'),str) or len(obj['raw_sha256'])!=64:raise ValueError('Invalid stored provenance')
 parse_time(obj['retrieved_utc']);ids=set()
 for r in obj['events']:
  rr=row(r['source'],r['id'],r['time_utc'],r['lat'],r['lon'],r['depth_km'],r['mag'],r['mag_type'],r['place'],r['status'],r['url'],r['updated_utc'])
  if rr!=r or r['id'] in ids or r['source']!=obj['source']:raise ValueError('Invalid stored row')
  ids.add(r['id'])
 return obj
def atomic(path,b):
 path.parent.mkdir(parents=True,exist_ok=True)
 with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:f.write(b);name=f.name
 try:os.replace(name,path)
 finally:
  if os.path.exists(name):os.unlink(name)
def save(key,o,path=None):
 validate(o,key);atomic(path or LATEST/(key+'.json'),canonical({'payload':o,'sha256':checksum(canonical(o))}))
def read(path,key):
 q=json.loads(path.read_bytes());o=q['payload']
 if q['sha256']!=checksum(canonical(o)):raise ValueError('Packet checksum mismatch')
 return validate(o,key)
def load(key):
 candidates=[]
 for path,mode in [(LATEST/(key+'.json'),'scheduled repository snapshot'),(ARCH/(key+'.json'),'bundled provider archive')]:
  try:candidates.append((read(path,key),mode))
  except (OSError,KeyError,ValueError,TypeError):continue
 return max(candidates,key=lambda q:parse_time(q[0]['retrieved_utc'])) if candidates else (None,'unavailable')
def fetch(key,at=None):
 at=at or now();url={'global':WEEK,'local_usgs':local_url(at),'ncs':NCS}[key]
 maxbytes=8_000_000 if key=='ncs' else 5_000_000
 try:
  req=Request(url,headers={'User-Agent':'GlobalEarthDigitalTwin/eqsat-v10a research dashboard','Accept':'text/html' if key=='ncs' else 'application/json'})
  with urlopen(req,timeout=12) as r:code=r.status;raw=r.read(maxbytes+1)
 except HTTPError as e:
  if e.code==204 and key=='local_usgs':code=204;raw=b''
  else:raise
 if len(raw)>maxbytes:raise ValueError('Response exceeds cap')
 return packet(key,raw,url,now(),code)
class Store:
 """One per server process; TTL shared across Streamlit sessions. In-memory last good."""
 def __init__(self,fetcher=fetch,loader=load,clock=time.monotonic):
  self.fetcher=fetcher;self.loader=loader;self.clock=clock;self.lock=RLock();self.last={};self.attempt={};self.error={}
 def get(self,key,online=True):
  with self.lock:
   if key not in self.last:self.last[key]=self.loader(key)
   if online and (key not in self.attempt or self.clock()-self.attempt[key]>=TTL[key]):
    self.attempt[key]=self.clock()
    try:
     new=self.fetcher(key);validate(new,key)
     old,_=self.last[key]
     if old and parse_time(new['retrieved_utc'])<parse_time(old['retrieved_utc']):raise ValueError('Retrieval timestamp rollback')
     if old and new.get('provider_generated_utc') and old.get('provider_generated_utc') and parse_time(new['provider_generated_utc'])<parse_time(old['provider_generated_utc']):raise ValueError('Provider generated timestamp rollback')
     self.last[key]=(new,'live provider fetch');self.error.pop(key,None)
    except Exception as e:self.error[key]=type(e).__name__+': '+str(e)[:160]
   o,label=self.last[key]
   return o,label,self.error.get(key) if online else None
def filter_events(o,region='Global',hours=168,minmag=-5,radius=200,at=None):
 if o is None:return []
 # Filter by now, not retrieval time, so no stale report can masquerade as today's event.
 at=at or now();start=at-timedelta(hours=hours);out=[]
 for r in o['events']:
  t=parse_time(r['time_utc'])
  if not start<=t<=at or r['mag'] is None or r['mag']<minmag:continue
  if region=='Peru':
   if not (-20<=r['lat']<=2 and -84<=r['lon']<=-67):continue
  elif region=='Chikkamagaluru':
   if distance(*CENTER,r['lat'],r['lon'])>radius:continue
  elif region!='Global':raise ValueError('Unknown region')
  rr=dict(r)
  if region=='Chikkamagaluru':rr['distance_km']=round(distance(*CENTER,r['lat'],r['lon']),2)
  out.append(rr)
 return sorted(out,key=lambda r:r['time_utc'],reverse=True)
def freshness(o,at=None):
 if not o:return 'Unavailable'
 t=at or now();age=(t-parse_time(o['retrieved_utc'])).total_seconds()
 gen=o.get('provider_generated_utc')
 gage=(t-parse_time(gen)).total_seconds() if gen else age
 if age< -60 or gage< -60:return 'Clock discrepancy'
 if age>2*TTL[o['key']] or gage>2*TTL[o['key']]:return 'Stale snapshot'
 return 'Recently retrieved; provider reports may be delayed or revised'
