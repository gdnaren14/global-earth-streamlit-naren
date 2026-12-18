"""Immutable snapshot files and atomic manifest; never overwrite last good on failure."""
from pathlib import Path
import hashlib,json,os,tempfile
from .grid import save,load,sha256,utc_now

def atomic_bytes(path,data):
    p=Path(path);p.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(dir=p.parent)
    try:
        with os.fdopen(fd,"wb") as f:f.write(data)
        os.replace(tmp,p)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)
    return p

def manifest(root):
    p=Path(root)/"manifest.json"
    if not p.exists():return {"schema":1,"layers":{}}
    obj=json.loads(p.read_text(encoding="utf-8"))
    if obj.get("schema")!=1 or not isinstance(obj.get("layers"),dict):raise ValueError("Bad manifest schema")
    return obj

def publish(root,fields):
    """Single-writer contract. Caller must serialize scheduler and manual writes."""
    root=Path(root);root.mkdir(parents=True,exist_ok=True)
    old=manifest(root)
    # Separate directories/manifests are required for synthetic vs real data.
    kinds={s.meta["kind"] for s in fields.values()}
    if len(kinds)!=1 or (old["layers"] and kinds!={old.get("kind")}):
        raise ValueError("Do not mix synthetic and model snapshots in a store")
    updates={}
    for key,s in sorted(fields.items()):
        if key!=s.field:raise ValueError("Layer key mismatch")
        s.validate()
        stage=root/"snapshots"/f".{key}.{os.getpid()}.npz"
        save(s,stage)
        digest=sha256(stage);name=f"{key}_{digest[:16]}.npz"
        target=root/"snapshots"/name
        os.replace(stage,target)
        updates[key]={"file":f"snapshots/{name}","sha256":digest,"meta":s.meta,
                      "finite_cells":int(__import__("numpy").isfinite(s.values).sum()),
                      "total_cells":int(s.values.size)}
    obj={**old,"schema":1,"kind":next(iter(kinds)),"published_at":utc_now(),
         "layers":{**old["layers"],**updates}}
    atomic_bytes(root/"manifest.json",json.dumps(obj,indent=2,allow_nan=False).encode())
    return obj

def read_field(root,key,man=None):
    root=Path(root).resolve()
    item=(man or manifest(root))["layers"][key]
    p=(root/item["file"]).resolve()
    if root not in p.parents or not p.is_file():raise ValueError("Invalid snapshot path")
    if sha256(p)!=item["sha256"]:raise ValueError("Snapshot checksum mismatch")
    s=load(p)
    if s.field!=key or s.meta!=item["meta"]:raise ValueError("Manifest mismatch")
    return s
