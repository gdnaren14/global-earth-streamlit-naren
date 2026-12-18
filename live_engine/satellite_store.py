"""Content-addressed immutable imagery and atomic, single-writer index."""
import json,hashlib
from pathlib import Path
from .satellite_catalog import PRODUCTS
from .satellite_gibs import decode_png,parse_time
from ._core.store import atomic_bytes

def index(root):
    p=Path(root)/"index.json"
    if not p.exists():return {"schema":1,"products":{}}
    result=json.loads(p.read_text(encoding="utf-8"))
    if result.get("schema")!=1 or not isinstance(result.get("products"),dict):raise ValueError("Invalid image index")
    return result

def validate(raw,meta):
    p=PRODUCTS[meta["key"]]
    if meta.get("schema")!=1 or meta["kind"] not in ("provider_browse","synthetic_fixture"):raise ValueError("Unknown imagery kind")
    if meta["layer"]!=p.layer or meta["crs"]!="EPSG:4326" or meta["bounds"]!=[-180,-90,180,90]:raise ValueError("Metadata mismatch")
    parse_time(meta["requested_time"])
    if hashlib.sha256(raw).hexdigest()!=meta["raster_sha256"]:raise ValueError("Raster checksum mismatch")
    if meta["height"]*2!=meta["width"] or not 360<=meta["width"]<=2048:raise ValueError("Invalid dimensions")
    _,fraction=decode_png(raw,meta["width"],allow_empty=p.explicit_time)
    if abs(fraction-meta["opaque_or_partial_alpha_fraction"])>1e-8:raise ValueError("Alpha coverage metadata mismatch")

def put(root,raw,meta):
    validate(raw,meta)
    root=Path(root); obj=index(root)
    if obj["products"] and obj.get("kind")!=meta["kind"]:raise ValueError("Do not mix provider and synthetic imagery")
    key=meta["key"]; digest=meta["raster_sha256"]
    filename=f"rasters/{key}_{digest}.png"
    atomic_bytes(root/filename,raw)
    dates=obj["products"].setdefault(key,{})
    dates[meta["requested_time"]]={"file":filename,"meta":meta}
    obj["kind"]=meta["kind"]
    atomic_bytes(root/"index.json",json.dumps(obj,indent=2,allow_nan=False).encode())
    return filename

def get(root,key,instant):
    root=Path(root).resolve()
    record=index(root)["products"][key][instant]
    path=(root/record["file"]).resolve()
    if root not in path.parents:raise ValueError("Raster path escapes archive")
    raw=path.read_bytes();meta=record["meta"]
    if meta["key"]!=key or meta["requested_time"]!=instant:raise ValueError("Index key mismatch")
    validate(raw,meta)
    return raw,meta
