"""Integrity envelopes, bounded HTTPS and atomic cache operations."""
from pathlib import Path
from datetime import datetime,timezone
from urllib.parse import urlparse
import hashlib,json,tempfile,os,requests
from . import ARCH,LATEST
def now():return datetime.now(timezone.utc).isoformat()
def sha(b):return hashlib.sha256(b).hexdigest()
def canon(v):return json.dumps(v,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def load(p):
 d=json.loads(Path(p).read_text())
 if sha(canon(d['record']))!=d['sha256']:raise ValueError('Snapshot digest mismatch')
 return d['record']
def atomic(p,b):
 p=Path(p);p.parent.mkdir(parents=True,exist_ok=True)
 with tempfile.NamedTemporaryFile(dir=p.parent,delete=False) as f:f.write(b);tmp=Path(f.name)
 try:os.replace(tmp,p)
 finally:tmp.unlink(missing_ok=True)
def save(p,v):atomic(p,canon({'record':v,'sha256':sha(canon(v))}))
def get(n):
 try:return load(LATEST/f'{n}.json')
 except (ValueError,KeyError,OSError,TypeError):return None
def raw(url,params=None,limit=25_000_000,timeout=45):
 if urlparse(url).scheme!='https':raise ValueError('HTTPS required')
 with requests.get(url,params=params,timeout=(10,timeout),stream=True,allow_redirects=False,headers={'User-Agent':'GlobalEarthDigitalTwin-GLO-V1.0H'}) as r:
  if r.status_code!=200:r.raise_for_status();raise ValueError('Non-200 response')
  if int(r.headers.get('Content-Length') or 0)>limit:raise ValueError('Response exceeds cap')
  b=bytearray()
  for v in r.iter_content(65536):
   b.extend(v)
   if len(b)>limit:raise ValueError('Response exceeds cap')
 return bytes(b)
def req(url,p=None,limit=25_000_000):
 b=raw(url,p,limit);return json.loads(b),sha(b)
def verified(p):
 p=Path(p);h=json.loads((ARCH/'manifest.json').read_text())['sha256'][p.name]
 if sha(p.read_bytes())!=h:raise ValueError('Archive integrity mismatch')
 return p
def save_reference(name,record):
 # Reference rebuild is explicit maintenance, not scheduled live refresh.
 if name not in ('discharge_reference','weather_reference','gdacs_history'):raise ValueError('reference name')
 p=ARCH/(name+'.json');save(p,record);m=ARCH/'manifest.json'
 d=json.loads(m.read_text()) if m.exists() else {'sha256':{}}
 d['sha256'][p.name]=sha(p.read_bytes());atomic(m,json.dumps(d,indent=2).encode())
