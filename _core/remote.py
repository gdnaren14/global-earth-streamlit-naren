"""Optional trusted HTTPS static publisher client; checksum and byte-budget validation."""
import hashlib,json,re,tempfile
from pathlib import Path
from urllib.parse import urlsplit,urljoin
from urllib.request import Request,urlopen
from .grid import load

def _fetch(url,limit,opener=urlopen):
    req=Request(url,headers={"User-Agent":"GlobalEarthTwin/1.0B"})
    with opener(req,timeout=30) as r:
        if urlsplit(r.geturl()).netloc!=urlsplit(url).netloc or urlsplit(r.geturl()).scheme!="https":
            raise ValueError("Unexpected redirect on publisher")
        data=r.read(limit+1)
    if len(data)>limit:raise ValueError("Published file exceeds transfer budget")
    return data

def read_manifest(url,opener=urlopen,allowed_kinds=("model",)):
    p=urlsplit(url)
    if p.scheme!="https" or not p.hostname or p.username or p.password or not p.path.endswith("/manifest.json") or p.query or p.fragment:
        raise ValueError("Expected trusted public HTTPS /manifest.json URL")
    m=json.loads(_fetch(url,1_000_000,opener))
    if m.get("schema")!=1 or m.get("kind") not in allowed_kinds or not isinstance(m.get("layers"),dict):
        raise ValueError("Expected model-only manifest schema 1")
    return m

def read_remote_field(url,key,m,opener=urlopen):
    item=m["layers"][key];path=item["file"]
    if not re.fullmatch(r"snapshots/[a-z0-9_]+_[0-9a-f]{16}\.npz",path):
        raise ValueError("Unexpected published snapshot path")
    b=_fetch(urljoin(url,path),25*1024*1024,opener)
    if hashlib.sha256(b).hexdigest()!=item["sha256"]:raise ValueError("Remote snapshot checksum mismatch")
    with tempfile.TemporaryDirectory() as tmp:
        p=Path(tmp)/"field.npz";p.write_bytes(b);s=load(p)
    if s.field!=key or s.meta!=item["meta"]:raise ValueError("Remote manifest mismatch")
    return s
