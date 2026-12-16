"""Bounded HTTPS JSON requests to fixed provider endpoints."""
import json
from urllib.request import Request, urlopen
from urllib.parse import urlparse
from ._core.grid import utc_now

def fetch_json(url, max_bytes=10_000_000, timeout=30):
    if urlparse(url).scheme != "https": raise ValueError("HTTPS required")
    with urlopen(Request(url, headers={"User-Agent":"GlobalEarthTwin/1.1", "Accept":"application/json"}), timeout=timeout) as r:
        if urlparse(r.url).scheme != "https": raise ValueError("Insecure redirect")
        data=r.read(max_bytes+1)
    if len(data)>max_bytes: raise ValueError("Response too large")
    return json.loads(data)

def envelope(source,url,records,provider_time=None):
    return {"schema":1,"source":source,"url":url,"retrieved_at":utc_now(),
            "provider_time":provider_time,"records":records}
