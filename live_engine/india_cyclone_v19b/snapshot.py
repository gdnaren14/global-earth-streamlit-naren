from pathlib import Path
from datetime import datetime, timezone
from urllib.parse import urlsplit
import hashlib,json,io,zipfile
from live_engine.landfall_v19a.snapshot import BASE, LAND_URL, fetch, atomic
from .engine import parse,normalize,state_features,PreparedLand

ACTIVE=BASE+"ibtracs.ACTIVE.list.v04r01.csv"
ARCHIVE=BASE+"ibtracs.NI.list.v04r01.csv"
STATES="https://www.geoboundaries.org/api/current/gbOpen/IND/ADM1/"
HEADER="sid,name,basin,subbasin,time_utc,lat,lon,wind_kt,pressure_hpa,kind,source,issue_utc,uncertainty_km,nature,agency,track_type\n"
def bundle(path, files, metadata):
    """Write a single atomically replaced ZIP; all data members are checksummed."""
    meta=dict(metadata,retrieved_utc=datetime.now(timezone.utc).isoformat(),
              sha256={n:hashlib.sha256(b).hexdigest() for n,b in files.items()})
    out=io.BytesIO()
    with zipfile.ZipFile(out,"w",zipfile.ZIP_DEFLATED) as z:
        for n,b in files.items():z.writestr(n,b)
        z.writestr("metadata.json",json.dumps(meta,indent=2))
    atomic(Path(path),out.getvalue())
    return meta

def load(path, expected):
    with zipfile.ZipFile(path) as z:
        if len(z.namelist())!=len(set(z.namelist())):raise ValueError("Duplicate ZIP entries")
        if set(z.namelist())!=set(expected)|{"metadata.json"}:raise ValueError("Unexpected snapshot members")
        if any(z.getinfo(n).file_size>130_000_000 for n in z.namelist()):raise ValueError("Snapshot exceeds limit")
        m=json.loads(z.read("metadata.json"))
        data={n:z.read(n) for n in expected}
    if m["sha256"]!={n:hashlib.sha256(b).hexdigest() for n,b in data.items()}:raise ValueError("Snapshot checksum mismatch")
    return data,m

def update_tracks(root,kind):
    url=ACTIVE if kind=="active" else ARCHIVE
    text=fetch(url,130_000_000).decode("utf-8-sig")
    groups,bad=parse(text)
    if (kind=="archive" and not groups) or (not groups and bad):raise ValueError("No usable North Indian tracks")
    # A valid globally active snapshot may have no NI storm. Never fabricate a track.
    body=(normalize(groups) or HEADER).encode()
    last=max((f.time for fs in groups.values() for f in fs if f.basin=="NI"),default=None)
    return bundle(Path(root)/(kind+".zip"),{"tracks.csv":body},
                  {"source":url,"kind":kind,"north_indian_tracks":len(groups),"rejected_rows":bad,
                   "latest_ni_fix_utc":last.isoformat() if last else None})

def boundary_download_url(meta):
    u=meta.get("gjDownloadURL","")
    parsed=urlsplit(u)
    host=parsed.hostname or ""
    if parsed.scheme!="https" or not (host=="github.com" or host=="raw.githubusercontent.com" or host=="media.githubusercontent.com" or host=="geoboundaries.org" or host.endswith(".geoboundaries.org")):
        raise ValueError("Unexpected boundary download address")
    return u

def update_geometry(root):
    land_bytes=fetch(LAND_URL,30_000_000)
    PreparedLand(json.loads(land_bytes))
    meta=json.loads(fetch(STATES,1_000_000))
    url=boundary_download_url(meta)
    state_bytes=fetch(url,100_000_000)
    normalized,names=state_features(json.loads(state_bytes))
    PreparedLand(normalized)
    state_bytes=json.dumps(normalized,separators=(",",":")).encode()
    return bundle(Path(root)/"geometry.zip",{"land.geojson":land_bytes,"states.geojson":state_bytes},
                  {"land_source":LAND_URL,"boundary_api":STATES,"boundary_source":url,
                   "boundary_id":meta.get("boundaryID"),"boundary_year":meta.get("boundaryYearRepresented"),
                   "boundary_license":meta.get("boundaryLicense"),"boundary_license_source":meta.get("licenseSource"),
                   "boundary_attribution":"geoBoundaries, India ADM1; see provider license and source",
                   "boundary_metadata":meta,"recognized_coastal_labels":names})
