"""NOAA GOES integral particle flux. Observatory measurements, never terrestrial leakage."""
from __future__ import annotations
import argparse, collections, concurrent.futures, datetime as dt, hashlib, json, math, os, pathlib, tempfile, urllib.request, urllib.parse, urllib.error, time, re
BASE = "https://services.swpc.noaa.gov/json/goes/"
ROOT = pathlib.Path(__file__).resolve().parents[1]
DATA = ROOT / "data/space_radiation"
UTC = dt.timezone.utc
STREAMS = {f"{role}_{species}": f"{role}/integral-{species}-1-day.json"
           for role in ("primary","secondary") for species in ("protons","electrons")}
FILES = {**STREAMS, "instrument_sources":"instrument-sources.json", "satellite_longitudes":"satellite-longitudes.json"}
UNITS = {"protons":"particles cm⁻² s⁻¹ sr⁻¹ (pfu)", "electrons":"particles cm⁻² s⁻¹ sr⁻¹"}
# Documented nominal slots, not ephemerides. Longitude East-positive.
SLOTS = {18:-137.0, 19:-75.2}
SLOT_SOURCE = "https://ospo.noaa.gov/resources/documents/PDFs/Beginners_Guide_to_GOES-R_Series_Data.pdf"
MAX_BYTES = 4_000_000

def now(): return dt.datetime.now(UTC)
def iso(t): return t.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
def utc(s):
    if not isinstance(s,str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z",s): raise ValueError("Expected ISO UTC Z timestamp (whole-second precision)")
    return dt.datetime.fromisoformat(s[:-1]+"+00:00")
def atomic(path, raw):
    path = pathlib.Path(path); path.parent.mkdir(parents=True,exist_ok=True)
    fd, temp = tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd,"wb") as f: f.write(raw)
        os.replace(temp,path)
    finally:
        if os.path.exists(temp): os.unlink(temp)
def download(url):
    if urllib.parse.urlsplit(url).hostname != "services.swpc.noaa.gov": raise ValueError("Unexpected URL")
    for i in range(3):
        try:
            rq=urllib.request.Request(url,headers={"User-Agent":"GlobalEarthTwin/SPACE-RAD-1.0A"})
            with urllib.request.urlopen(rq,timeout=30) as res:
                if urllib.parse.urlsplit(res.geturl()).hostname != "services.swpc.noaa.gov": raise ValueError("Unexpected redirect")
                b=res.read(MAX_BYTES+1)
            if not b or len(b)>MAX_BYTES: raise ValueError("Empty or oversized response")
            return b
        except (urllib.error.URLError,TimeoutError):
            if i==2: raise
            time.sleep(i+1)

def decode_rows(raw, key):
    role, species = key.split("_")
    obj=json.loads(raw)
    if not isinstance(obj,list) or not obj: raise ValueError(f"{key}: expected nonempty list")
    if len(obj)>10000: raise ValueError(f"{key}: too many rows")
    out=[]; reject=collections.Counter(); seen={}
    for row in obj:
        if not isinstance(row,dict): raise ValueError(f"{key}: malformed row")
        tag=row.get("time_tag"); stamp=utc(tag)
        sat=row.get("satellite"); en=row.get("energy"); val=row.get("flux")
        if type(sat) is not int or not 1<=sat<=99: raise ValueError("Invalid satellite id")
        if not isinstance(en,str) or not en.startswith(">=") or not en.endswith(" MeV"): raise ValueError("Unknown energy channel")
        try: mev=float(en[2:-4])
        except ValueError: raise ValueError("Invalid energy channel")
        if not math.isfinite(mev) or mev<=0: raise ValueError("Invalid threshold")
        if val is None or type(val) not in (int,float) or not math.isfinite(val) or val<0:
            reject["invalid_flux"]+=1; continue
        index=(stamp,sat,mev)
        if index in seen:
            if seen[index]!=val: raise ValueError("Conflicting duplicate observation")
            reject["duplicate"]+=1; continue
        seen[index]=val
        out.append(dict(time_tag=iso(stamp),satellite=sat,role=role,species=species,energy=en,energy_mev=mev,flux=float(val),unit=UNITS[species]))
    if not out: raise ValueError(f"{key}: no valid observations")
    return sorted(out,key=lambda x:(x["time_tag"],x["satellite"],x["energy_mev"])),dict(reject)

def decode_metadata(raw,key):
    obj=json.loads(raw)
    if not isinstance(obj,list) or not obj: raise ValueError(f"{key}: expected list")
    if key=="instrument_sources":
        for row in obj:
            utc(row["time_tag"])
            for kind in ("protons","electrons"):
                for role in ("primary","secondary"):
                    if type(row[kind][role]) is not int: raise ValueError("Bad instrument source ID")
    else:
        for row in obj:
            if type(row.get("satellite")) is not int: raise ValueError("Bad satellite")
            v=row.get("longitude")
            if v is not None and (type(v) not in (int,float) or not math.isfinite(v) or abs(v)>360):
                raise ValueError("Bad longitude")
    return obj

def build(raws, retrieved_at=None):
    retrieved_at=retrieved_at or iso(now()); rt=utc(retrieved_at)
    if set(raws)!=set(FILES): raise ValueError("Incomplete feed batch")
    entries={}; allrows={}
    for key,path in FILES.items():
        b=raws[key]
        if not 0<len(b)<=MAX_BYTES: raise ValueError("Empty or oversized file")
        meta={"url": BASE+path, "sha256":hashlib.sha256(b).hexdigest(), "bytes":len(b)}
        if key in STREAMS:
            rows,reject=decode_rows(b,key)
            times=[utc(x["time_tag"]) for x in rows]
            if max(times)>rt+dt.timedelta(minutes=10): raise ValueError("Observation significantly in the future")
            meta.update(rows=len(rows), first=iso(min(times)),last=iso(max(times)),rejected=reject)
            allrows[key]=rows
        else: decode_metadata(b,key)
        # Embed the provider JSON verbatim as a string for byte-identical integrity checks.
        entries[key]={"meta":meta,"raw":b.decode("utf-8")}
    return {"schema":1,"provider":"NOAA SWPC GOES","kind":"observed_integral_particle_flux",
            "retrieved_at":retrieved_at,"feeds":entries}

def read(path):
    p=pathlib.Path(path)
    if p.stat().st_size>30_000_000: raise ValueError("Archive too large")
    doc=json.loads(p.read_text(encoding="utf-8"))
    if (doc.get("schema"),doc.get("provider"),doc.get("kind"))!=(1,"NOAA SWPC GOES","observed_integral_particle_flux"):
        raise ValueError("Unknown archive")
    if set(doc["feeds"])!=set(FILES): raise ValueError("Missing/unknown feed")
    raw={k:e["raw"].encode("utf-8") for k,e in doc["feeds"].items()}
    expected=build(raw,doc["retrieved_at"])
    if expected!=doc: raise ValueError("Manifest/hash/metadata validation failed")
    return doc

def observations(doc, species=None):
    return [row for k in STREAMS if species is None or k.endswith("_"+species)
            for row in decode_rows(doc["feeds"][k]["raw"],k)[0]]

def series(rows):
    groups=collections.defaultdict(list)
    for r in rows: groups[(r["role"],r["satellite"],r["species"],r["energy_mev"])].append(r)
    return {k:sorted(v,key=lambda r:r["time_tag"]) for k,v in sorted(groups.items())}

def latest_rows(rows): return [v[-1] for v in series(rows).values()]
def age_minutes(tag, reference=None): return ((reference or now())-utc(tag)).total_seconds()/60
def freshness(tag, reference=None): 
    age=age_minutes(tag,reference)
    return "future_timestamp" if age < -10 else "stale" if age > 60 else "recent"
def refresh(dest=None, fetch=download):
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        pairs=list(pool.map(lambda it:(it[0],fetch(BASE+it[1])), FILES.items()))
    doc=build(dict(pairs))
    # Refuse to publish a stale batch or a feed missing its reference channel.
    for k in STREAMS:
        if freshness(doc["feeds"][k]["meta"]["last"])!="recent":
            raise ValueError(f"{k}: latest observation not recent; preserving previous archive")
        rows,_=decode_rows(doc["feeds"][k]["raw"],k)
        threshold=10 if k.endswith("_protons") else 2
        selected=[r for r in rows if r["energy_mev"]==threshold]
        if not selected or freshness(selected[-1]["time_tag"])!="recent":
            raise ValueError(f"{k}: missing/stale reference channel")
    atomic(dest or DATA/"latest"/"snapshot.json",json.dumps(doc,ensure_ascii=False,indent=2).encode("utf-8"))
    return doc

def main():
    p=argparse.ArgumentParser()
    p.add_argument("command",choices=["refresh","status"])
    p.add_argument("--file",type=pathlib.Path,default=DATA/"latest"/"snapshot.json")
    a=p.parse_args()
    d=refresh(a.file) if a.command=="refresh" else read(a.file)
    print("Retrieved:",d["retrieved_at"])
    for k in STREAMS: print(k,d["feeds"][k]["meta"])
if __name__=="__main__": main()
