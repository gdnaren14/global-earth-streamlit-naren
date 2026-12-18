"""Bounded CelesTrak GP CSV acquisition, validation, and local cache.
Provider policy: https://celestrak.org/usage-policy.php. Single writer/process.
No unattended retries, no TLE-only catalog-ID limitation.
"""
from __future__ import annotations
import csv, gzip, hashlib, io, json, math, os, threading, tempfile
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.parse import urlencode

GROUPS = {
    "stations": "Space stations (ISS and other catalogued objects)",
    "gps-ops": "GPS operational",
    "galileo": "Galileo",
    "gnss": "GNSS — filter NavIC / IRNSS",
    "weather": "Weather satellites",
}
BASE = "https://celestrak.org/NORAD/elements/gp.php"
MIN_REFRESH_SECONDS = 7200
MAX_BYTES = 2_000_000
MAX_RECORDS = 3000
FIELDS = ("OBJECT_NAME", "OBJECT_ID", "EPOCH", "MEAN_MOTION", "ECCENTRICITY",
          "INCLINATION", "RA_OF_ASC_NODE", "ARG_OF_PERICENTER", "MEAN_ANOMALY",
          "EPHEMERIS_TYPE", "CLASSIFICATION_TYPE", "NORAD_CAT_ID",
          "ELEMENT_SET_NO", "REV_AT_EPOCH", "BSTAR", "MEAN_MOTION_DOT", "MEAN_MOTION_DDOT")
LOCK = threading.RLock()

def utc(value: str) -> datetime:
    if "T" not in value:
        raise ValueError("Expected full ISO timestamp")
    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    # CelesTrak GP epochs are UTC even when no offset appears.
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)

def source_url(group: str) -> str:
    if group not in GROUPS:
        raise ValueError("Unknown provider group")
    return BASE + "?" + urlencode({"GROUP": group, "FORMAT": "csv"})

def parse_csv(raw: bytes) -> list[dict[str, str]]:
    if not isinstance(raw, bytes) or not 0 < len(raw) <= MAX_BYTES:
        raise ValueError("CSV file size is outside allowed bounds")
    text = raw.decode("utf-8-sig")
    reader = csv.DictReader(io.StringIO(text, newline=""))
    if not reader.fieldnames or len(set(reader.fieldnames)) != len(reader.fieldnames) or not set(FIELDS) <= set(reader.fieldnames):
        raise ValueError("Not a CelesTrak-style GP CSV: missing or duplicate headers")
    rows, seen = [], set()
    ints = ("NORAD_CAT_ID", "EPHEMERIS_TYPE", "ELEMENT_SET_NO", "REV_AT_EPOCH")
    floats = ("MEAN_MOTION", "ECCENTRICITY", "INCLINATION", "RA_OF_ASC_NODE",
              "ARG_OF_PERICENTER", "MEAN_ANOMALY", "BSTAR", "MEAN_MOTION_DOT", "MEAN_MOTION_DDOT")
    for r in reader:
        if len(rows) >= MAX_RECORDS or None in r:
            raise ValueError("Malformed or oversized CSV")
        if any(r[k] is None or not r[k].strip() or len(r[k]) > 120 for k in FIELDS):
            raise ValueError("Missing or oversized field")
        row = {k:r[k].strip() for k in FIELDS}
        i = {k:int(row[k]) for k in ints}
        f = {k:float(row[k]) for k in floats}
        if not all(math.isfinite(v) for v in f.values()):
            raise ValueError("Nonfinite orbital elements")
        if (not 1 <= i["NORAD_CAT_ID"] <= 339999 or i["NORAD_CAT_ID"] in seen
            or i["EPHEMERIS_TYPE"] != 0 or min(i["ELEMENT_SET_NO"],i["REV_AT_EPOCH"]) < 0
            or row["CLASSIFICATION_TYPE"] not in {"U","C","S"}
            or not 0 < f["MEAN_MOTION"] <= 20 or not 0 <= f["ECCENTRICITY"] < 1
            or not 0 <= f["INCLINATION"] <= 180
            or any(not 0 <= f[k] <= 360 for k in ("RA_OF_ASC_NODE","ARG_OF_PERICENTER","MEAN_ANOMALY"))):
            raise ValueError("Invalid, duplicate or unsupported orbital elements")
        utc(row["EPOCH"])
        seen.add(i["NORAD_CAT_ID"])
        rows.append(row)
    if not rows:
        raise ValueError("No orbital records found")
    return rows

def navic(rows):
    return [r for r in rows if any(k in r["OBJECT_NAME"].upper() for k in ("IRNSS","NAVIC","NVS-","NVS "))]

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

def download(group: str) -> bytes:
    req = Request(source_url(group),headers={"Accept-Encoding":"gzip","User-Agent":"GlobalEarthDigitalTwin/1.7.1 educational orbit viewer"})
    with build_opener(NoRedirect()).open(req,timeout=20) as response:
        if response.status != 200:
            raise RuntimeError(f"Provider HTTP {response.status}: stop and investigate")
        payload = response.read(MAX_BYTES+1)
        if len(payload) > MAX_BYTES:
            raise ValueError("Provider compressed payload too large")
        if response.headers.get("Content-Encoding","").lower() == "gzip":
            with gzip.GzipFile(fileobj=io.BytesIO(payload)) as stream:
                payload = stream.read(MAX_BYTES+1)
        if len(payload)>MAX_BYTES:
            raise ValueError("Provider decompressed payload too large")
        return payload

def atomic_json(path: Path, data: dict):
    path.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w",encoding="utf-8",dir=path.parent,delete=False) as f:
        tmp=Path(f.name)
        try:
            json.dump(data,f,ensure_ascii=False,allow_nan=False)
            f.flush();os.fsync(f.fileno())
        except Exception:
            tmp.unlink(missing_ok=True);raise
    try:os.replace(tmp,path)
    finally:tmp.unlink(missing_ok=True)

def cache_dir():
    return Path(os.environ.get("ORBIT_CACHE_DIR", str(Path(__file__).resolve().parents[1]/"data/satellite/orbit_cache")))

def read_cache(root: Path, group: str) -> dict:
    url=source_url(group)
    p=Path(root)/(group+".json")
    if not p.exists():raise FileNotFoundError("No verified cached provider data")
    if p.stat().st_size>MAX_BYTES*2+4096:raise ValueError("Oversized cached record")
    doc=json.loads(p.read_text(encoding="utf-8"))
    raw=doc["csv"].encode("utf-8")
    if doc.get("schema")!=1 or doc.get("source_url")!=url or hashlib.sha256(raw).hexdigest()!=doc.get("sha256"):
        raise ValueError("Cached provider source or SHA-256 mismatch")
    utc(doc["retrieved_utc"])
    rows=parse_csv(raw)
    return {**doc,"rows":rows}

def state(root: Path):
    p=Path(root)/"provider_status.json"
    if not p.exists():return {"schema":1,"last_attempt":{},"stopped":None}
    if p.stat().st_size>100000:raise ValueError("Invalid status file")
    d=json.loads(p.read_text(encoding="utf-8"))
    if d.get("schema")!=1 or not isinstance(d.get("last_attempt"),dict):raise ValueError("Invalid status file")
    return d

def resume_provider(root: Path):
    """Call only after an operator has investigated provider failure."""
    with LOCK:
        d=state(root);d["stopped"]=None
        atomic_json(Path(root)/"provider_status.json",d)

def refresh(root: Path, group: str, fetch=download, now=None) -> dict:
    """One attempt per group per two hours; stop all fetching after any failure.
    Existing verified archive is preserved, and retrieval errors are surfaced.
    """
    root=Path(root);url=source_url(group)
    now=now or datetime.now(timezone.utc)
    if now.tzinfo is None:raise ValueError("Refresh time must be timezone-aware")
    with LOCK:
        d=state(root)
        if d["stopped"]:
            raise RuntimeError("Provider requests paused: "+str(d["stopped"])+"; investigate before resuming")
        prev=d["last_attempt"].get(group)
        if prev and (now-utc(prev)).total_seconds()<MIN_REFRESH_SECONDS:
            result=read_cache(root,group);result["refresh_status"]="Reused archive: two-hour provider limit";return result
        d["last_attempt"][group]=now.isoformat()
        atomic_json(root/"provider_status.json",d)
        try:
            raw=fetch(group)
            rows=parse_csv(raw)
            # Retain original bytes, including any UTF-8 BOM.
            doc={"schema":1,"source_url":url,"retrieved_utc":now.isoformat(),"sha256":hashlib.sha256(raw).hexdigest(),"csv":raw.decode("utf-8")}
            atomic_json(root/(group+".json"),doc)
        except Exception as e:
            d["stopped"]=f"{type(e).__name__}: {str(e)[:220]}"
            atomic_json(root/"provider_status.json",d)
            raise RuntimeError("Provider fetch stopped; last valid archive retained: "+d["stopped"]) from e
        return {**doc,"rows":rows,"refresh_status":"Provider archive refreshed"}
