"""Read an explicitly configured HTTPS timeline publisher (model data only)."""
from urllib.parse import urlsplit,urljoin
from urllib.request import urlopen
import json
from ._core.remote import _fetch,read_remote_field
from .timeline_archive import validate_index,hashbytes,validate_fields,signature
def read_remote_index(url,opener=urlopen):
    p=urlsplit(url)
    if p.scheme!="https" or not p.hostname or p.username or p.password or not p.path.endswith("/index.json") or p.query or p.fragment:raise ValueError("Expected trusted HTTPS timeline index.json URL")
    idx=validate_index(json.loads(_fetch(url,1_000_000,opener)))
    if idx["kind"]!="model":raise ValueError("Remote playback accepts model-only data")
    return idx
def load_remote_frame(url,idx,i,opener=urlopen):
    validate_index(idx)
    if idx["kind"]!="model" or not 0<=i<len(idx["frames"]):raise ValueError("Invalid remote frame")
    row=idx["frames"][i];uri=urljoin(url,row["manifest"])
    data=_fetch(uri,1_000_000,opener)
    if hashbytes(data)!=row["sha256"]:raise ValueError("Remote frame manifest checksum mismatch")
    m=json.loads(data)
    if m.get("schema")!=1 or m.get("kind")!="model" or set(m.get("layers",{}))!=set(idx["fields"]):raise ValueError("Remote frame manifest schema mismatch")
    fields={k:read_remote_field(uri,k,m,opener) for k in idx["fields"]}
    if validate_fields(fields,idx["mode"],idx["kind"])!=(row["valid"],row["run"]) or signature(fields)!=idx["fields"]:raise ValueError("Remote frame metadata mismatch")
    return fields
