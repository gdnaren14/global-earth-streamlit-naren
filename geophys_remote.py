"""Read a trusted HTTPS geophysics publisher; validate raw provider bytes."""
import json
from urllib.parse import urlsplit,urljoin
from urllib.request import build_opener
from .geophys_store import SameHostRedirect,validate_meta,decode_verified,MAX_BYTES
from .geophys_catalog import CATALOG
from ._core.remote import _fetch

def read_index(url,opener=None):
    p=urlsplit(url)
    if p.scheme!="https" or not p.hostname or p.username or p.password or p.query or p.fragment or not p.path.endswith("/index.json"):
        raise ValueError("Expected trusted HTTPS /index.json publisher")
    op=opener or build_opener(SameHostRedirect()).open
    m=json.loads(_fetch(url,1_000_000,op))
    if m.get("schema")!=1 or not isinstance(m.get("products"),dict):raise ValueError("Invalid geophysics publisher")
    for key,row in m["products"].items():
        if key not in CATALOG:raise ValueError("Unknown geophysics product")
        validate_meta(key,row)
    return m

def read_product(url,index,key,opener=None):
    row=index["products"][key];f=validate_meta(key,row)
    op=opener or build_opener(SameHostRedirect()).open
    raw=_fetch(urljoin(url,f),MAX_BYTES,op)
    return decode_verified(key,raw,row)
