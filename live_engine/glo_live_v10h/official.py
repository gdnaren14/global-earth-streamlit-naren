"""Bounded official SACHET CAP feed review; no synthesized warnings."""
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
import re
from defusedxml import ElementTree as ET
from .io import raw,sha,now
BASE='https://sachet.ndma.gov.in/cap_public_website/rss/rss_india.xml'
LINK=re.compile(r'https://sachet\.ndma\.gov\.in/cap_public_website/FetchXMLFile\?identifier=\d+')
AGENCIES={'India CWC flood forecasting':'https://ffs.india-water.gov.in/','India NDMA SACHET':'https://sachet.ndma.gov.in/','Nepal DHM':'https://www.dhm.gov.np/','Bangladesh Flood Forecasting and Warning Centre':'https://www.ffwc.gov.bd/','Pakistan Meteorological Department':'https://ffd.pmd.gov.pk/','Bhutan NCHM':'https://www.nchm.gov.bt/'}
def name(el):return el.tag.split('}')[-1]
def children(el,k):return [x for x in el if name(x)==k]
def one(el,k):return next(((x.text or '').strip() for x in el if name(x)==k),'')
class Index(HTMLParser):
 def __init__(self):super().__init__();self.links=[]
 def handle_starttag(self,tag,attrs):
  h=dict(attrs).get('href','')
  if tag=='a' and LINK.fullmatch(h):self.links.append(h)
def links(b):
 try:
  r=ET.fromstring(b)
  if name(r) not in ('rss','RDF','feed'):raise ValueError('unexpected index')
  a=[(x.text or '').strip() for x in r.iter() if name(x) in ('link','cap')]
  a += [x.get('href','') for x in r.iter() if name(x)=='link']
 except (ET.ParseError,ValueError):
  p=Index();t=b.decode('utf8',errors='replace');p.feed(t)
  if not p.links and 'CAP Disaster Alert Feeds' not in t:raise ValueError('unrecognized index')
  a=p.links
 return list(dict.fromkeys(x for x in a if LINK.fullmatch(x)))
def parse(b,u):
 if not LINK.fullmatch(u):raise ValueError('untrusted CAP URL')
 r=ET.fromstring(b)
 if name(r)!='alert' or not one(r,'identifier') or not one(r,'sent') or not one(r,'sender'):raise ValueError('invalid CAP identity')
 out=[]
 for i in children(r,'info'):
  event=one(i,'event');head=one(i,'headline')
  if not re.search(r'\bflood|\bflooding|\binundation|\bGLOF',event+' '+head,re.I):continue
  out.append({'id':one(r,'identifier'),'sender':one(r,'sender'),'sent':one(r,'sent'),'status':one(r,'status'),'scope':one(r,'scope'),'msg_type':one(r,'msgType'),'event':event,'headline':head,'expires':one(i,'expires'),'severity':one(i,'severity'),'area':'; '.join(one(a,'areaDesc') for a in children(i,'area')),'source_url':u,'language':one(i,'language')})
 return out
def fetch():
 b=raw(BASE,limit=3_000_000);items=links(b);out=[];errors=[];hashes=[]
 def work(u):
  try:
   x=raw(u,limit=1_000_000,timeout=20);return parse(x,u),sha(x),None
  except Exception as e:return [],None,type(e).__name__
 with ThreadPoolExecutor(max_workers=4) as pool:
  for u,(rows,h,error) in zip(items[:20],pool.map(work,items[:20])):
   out+=rows
   if h:hashes.append(h)
   if error:errors.append({'source_url':u,'error':error})
 return {'source':BASE,'retrieved_utc':now(),'index_sha256':sha(b),'document_sha256':hashes,'index_entries':len(items),'attempted':min(20,len(items)),'retrieved_documents':len(hashes),'errors':errors,'rows':out,'definition':'Bounded Indian official CAP feed sample, flood-related English text match, not all alerts. Zero matches does not mean all-clear.'}
