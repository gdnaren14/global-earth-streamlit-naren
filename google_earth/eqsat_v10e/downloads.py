"""Local, deliberately approved ASF metadata downloads; no token is written to disk."""
import os,hashlib,tempfile,json
from pathlib import Path
from urllib.parse import urlsplit
from . import catalog as c
def plan(snapshot,ids):
    if not 1<=len(ids)<=10 or len(set(ids))!=len(ids):raise ValueError('Select 1–10 unique catalogue IDs')
    rows={}
    for p in snapshot['packets']:
        for r in p['rows']:
            if r['id'] in ids:
                if not c.clean_url(r['url']):continue
                if r['id'] in rows and rows[r['id']]['url']!=r['url']:raise ValueError('Conflicting catalogue product URL')
                rows[r['id']]={'id':r['id'],'url':r['url'],'source':r['source'],'filename':urlsplit(r['url']).path.rsplit('/',1)[-1]}
    if set(rows)!=set(ids):raise ValueError('Unknown or unavailable product URL')
    if len({r['filename'] for r in rows.values()})!=len(rows):raise ValueError('Duplicate output filename')
    return [rows[i] for i in ids]
def session():
    import asf_search
    token=os.environ.get('EARTHDATA_TOKEN','').strip()
    if not token:raise ValueError('Set EARTHDATA_TOKEN in local private environment; never commit token')
    return asf_search.ASFSession().auth_with_token(token)
def one(row,folder,cap,s):
    u=c.clean_url(row['url'])
    if not u or not 1<=cap<=20_000_000_000:raise ValueError('Invalid URL or cap')
    name=urlsplit(u).path.rsplit('/',1)[-1]
    if name!=row['filename'] or name.startswith('.'):raise ValueError('Filename mismatch')
    root=Path(folder);root.mkdir(parents=True,exist_ok=True);dest=root/name
    if dest.exists() or dest.with_suffix(dest.suffix+'.provenance.json').exists():raise FileExistsError('Target exists')
    tmp=None
    try:
        with s.get(u,stream=True,timeout=(15,90)) as r:
            r.raise_for_status()
            if r.headers.get('Content-Type','').lower().startswith(('text/','application/json')):raise ValueError('Not a binary product')
            expect=int(r.headers['Content-Length']) if 'Content-Length' in r.headers else None
            if expect is not None and (expect<=0 or expect>cap):raise ValueError('Product exceeds cap or is empty')
            size=0;h=hashlib.sha256();first=b''
            with tempfile.NamedTemporaryFile(dir=root,delete=False) as f:
                tmp=f.name
                for block in r.iter_content(1024*1024):
                    if not block:continue
                    first=(first+block)[:8];size+=len(block)
                    if size>cap:raise ValueError('Download byte cap exceeded')
                    f.write(block);h.update(block)
            if expect is not None and size!=expect:raise ValueError('Incomplete transfer')
            if not (first.startswith(b'PK') if name.endswith('.zip') else first.startswith(b'\x89HDF\r\n\x1a\n') if name.endswith('.h5') else first.startswith((b'\x89HDF',b'CDF'))):raise ValueError('Invalid product signature')
        # Hard link fails if output appeared during transfer; never silently overwrite.
        os.link(tmp,dest)
        meta={'id':row['id'],'source':row['source'],'source_url':u,'filename':name,'bytes':size,'sha256':h.hexdigest(),'retrieved_utc':c.iso(c.now()),'status':'LOCAL_PRODUCT_BYTES_NOT_SCIENTIFICALLY_VALIDATED'}
        c.write(dest.with_suffix(dest.suffix+'.provenance.json'),meta);return meta
    finally:
        if tmp and os.path.exists(tmp):os.unlink(tmp)
def execute(rows,folder,total_cap,approved=False,s=None):
    if approved is not True:raise ValueError('Explicit execution approval required')
    if not 1<=total_cap<=20_000_000_000 or not 1<=len(rows)<=10:raise ValueError('Invalid total byte cap')
    s=s or session();out=[]
    for row in rows:
        left=total_cap-sum(x['bytes'] for x in out)
        if left<=0:raise ValueError('Total byte cap exhausted')
        out.append(one(row,folder,left,s))
    return out
