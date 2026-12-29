"""Explicit, bounded local downloads of selected ASF catalogue products."""
import os,re,hashlib,json,tempfile
from pathlib import Path
from urllib.parse import urlsplit
ASF_HOSTS={'datapool.asf.alaska.edu','nisar.asf.earthdatacloud.nasa.gov','aria.asf.alaska.edu','asf.earthdatacloud.nasa.gov'}
def checked_url(url):
    p=urlsplit(url)
    if p.scheme!='https' or p.hostname not in ASF_HOSTS or p.username or p.password or p.port not in (None,443) or p.query or p.fragment:raise ValueError('Use a public HTTPS ASF product URL without query credentials')
    name=p.path.rsplit('/',1)[-1]
    if not re.fullmatch(r'[A-Za-z0-9_.-]+\.(zip|h5|nc)',name) or name.startswith('.'):raise ValueError('Expected ASF ZIP, HDF5 or NetCDF product name')
    return name

def auth_session():
    import asf_search
    token=os.environ.get('EARTHDATA_TOKEN','').strip()
    if not token:raise ValueError('Set EARTHDATA_TOKEN in your local environment; do not put it in Git')
    return asf_search.ASFSession().auth_with_token(token)

def download(url,dest,max_bytes=2_000_000_000,session=None):
    # User runs CLI, not scheduled/public UI. Provider-managed authentication; no URL emitted with credentials.
    name=checked_url(url)
    if not 1<=max_bytes<=20_000_000_000:raise ValueError('Maximum byte cap must be 1–20 GB')
    root=Path(dest);root.mkdir(parents=True,exist_ok=True);path=root/name
    if path.exists():raise FileExistsError('Download target already exists; use a different folder')
    s=session or auth_session()
    tmp=None
    try:
        with s.get(url,stream=True,timeout=(15,90)) as response:
            response.raise_for_status()
            if response.headers.get('Content-Type','').lower().startswith(('text/','application/json')):raise ValueError('Provider returned text instead of product')
            length=response.headers.get('Content-Length')
            if length and int(length)>max_bytes:raise ValueError('Product exceeds selected byte cap')
            size=0;h=hashlib.sha256();first=b''
            with tempfile.NamedTemporaryFile(dir=root,delete=False) as f:
                tmp=f.name
                for block in response.iter_content(1024*1024):
                    if not block:continue
                    first=(first+block)[:8] if len(first)<8 else first
                    size+=len(block)
                    if size>max_bytes:raise ValueError('Product exceeds selected byte cap')
                    f.write(block);h.update(block)
            if length and size!=int(length):raise ValueError('Incomplete transfer')
            if not (first.startswith(b'PK') if name.endswith('.zip') else first.startswith(b'\x89HDF\r\n\x1a\n') if name.endswith('.h5') else first.startswith((b'\x89HDF',b'CDF'))):raise ValueError('Unexpected product magic')
        os.replace(tmp,path)
        meta={'source_url':url,'name':name,'bytes':size,'sha256':h.hexdigest()}
        path.with_suffix(path.suffix+'.provenance.json').write_text(json.dumps(meta,indent=2))
        return meta
    finally:
        if tmp and os.path.exists(tmp):os.unlink(tmp)
