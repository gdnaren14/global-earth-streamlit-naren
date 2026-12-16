"""Atomic validated cache; snapshots retain source timestamps on failure."""
import json
from pathlib import Path
from ._core.store import manifest, publish, read_field, atomic_bytes
from ._core.grid import iso
def write_event(root,name,obj):
    if name not in ("earthquake","cyclone","space_weather"):raise ValueError("Unknown event kind")
    if obj["schema"]!=1 or not isinstance(obj["records"],list):raise ValueError("Bad event schema")
    iso(obj["retrieved_at"])
    return atomic_bytes(Path(root)/f"event_{name}.json",json.dumps(obj,allow_nan=False,indent=2).encode())
def read_event(root,name):
    if name not in ("earthquake","cyclone","space_weather"):raise ValueError("Unknown event kind")
    p=Path(root)/f"event_{name}.json"
    return json.loads(p.read_text()) if p.exists() else None

def read_remote_event(manifest_url,name):
    from urllib.parse import urljoin
    from ._core.remote import _fetch
    if name not in ("earthquake","cyclone","space_weather"):raise ValueError("Unknown event kind")
    obj=json.loads(_fetch(urljoin(manifest_url,f"event_{name}.json"),10_000_000))
    if obj.get("schema")!=1 or not isinstance(obj.get("records"),list):raise ValueError("Bad event schema")
    iso(obj["retrieved_at"])
    return obj
