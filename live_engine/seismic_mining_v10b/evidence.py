"""Evidence register and report consistency; no asserted identity is authentication."""
import hashlib
import json
import math
import re
from pathlib import Path
from datetime import timezone
from live_engine.seismic_v10j.evidence import utc,iso,string,strict_object
ROOT=Path(__file__).resolve().parents[2]
FIXTURES=ROOT/"data/seismic_mining_v10b/fixtures"
ARCHIVE=ROOT/"data/seismic_v10d/snapshots"
KINDS={"waveform":{"mseed","msd"},"station_metadata":{"xml"},"mining_activity":{"csv"},"source_report":{"json"}}
LIMITS={"waveform":2_000_000,"station_metadata":2_000_000,"mining_activity":1_000_000,"source_report":100_000}
FIELDS={"file","kind","sha256","issuer","record_reference","event_reference","received_utc"}
REPORT_FIELDS={"report_id","issuer","event_reference","issued_utc","reported_source","method","uncertainty","reference"}
TYPES=("natural earthquake","direct industrial blast","mining-induced earthquake","other","undetermined")
def digest(b):return hashlib.sha256(b).hexdigest()
def json_read(b,limit):
    if not isinstance(b,bytes) or not 1<=len(b)<=limit:raise ValueError("JSON size invalid")
    try:return json.loads(b.decode("utf-8-sig"),object_pairs_hook=strict_object)
    except (UnicodeError,ValueError,RecursionError) as e:raise ValueError("Invalid bounded JSON") from e
def parse_manifest(raw):
    d=json_read(raw,100000)
    if not isinstance(d,dict) or set(d)!={"case_reference","records"}:raise ValueError("Invalid manifest keys")
    case=string(d["case_reference"],"case",100)
    rows=d["records"]
    if not isinstance(rows,list) or not 1<=len(rows)<=8:raise ValueError("Require 1–8 evidence records")
    result=[];names=set();kinds=[]
    for r in rows:
        if not isinstance(r,dict) or set(r)!=FIELDS:raise ValueError("Invalid record fields")
        v={k:string(r[k],k,200) for k in FIELDS}
        fn=v["file"];kind=v["kind"]
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,99}",fn) or ".." in fn or fn in names:raise ValueError("Invalid or duplicate basename")
        if kind not in KINDS or fn.rsplit(".",1)[-1].lower() not in KINDS[kind]:raise ValueError("Kind/extension mismatch")
        if not re.fullmatch(r"[0-9a-f]{64}",v["sha256"]):raise ValueError("Expected lowercase SHA-256")
        v["received_utc"]=iso(utc(v["received_utc"]))
        names.add(fn);kinds.append(kind);result.append(v)
    if any(kinds.count(k)>1 for k in ("waveform","station_metadata","mining_activity")) or kinds.count("source_report")>5:raise ValueError("One item per input type; up to five source reviews")
    return {"case_reference":case,"records":result}
def parse_source(raw):
    r=json_read(raw,100000)
    if not isinstance(r,dict) or set(r)!=REPORT_FIELDS:raise ValueError("Invalid source report schema")
    d={k:string(r[k],k,500 if k in ("method","uncertainty") else 200) for k in REPORT_FIELDS}
    if d["reported_source"] not in TYPES:raise ValueError("Use one declared source category")
    d["issued_utc"]=iso(utc(d["issued_utc"]))
    return d
def attach(manifest_bytes,uploads):
    """Atomic register: exact file set, per-kind size, digest, parsed content.
    Never trusts filenames as filesystem paths; nothing written to disk.
    """
    m=parse_manifest(manifest_bytes)
    if set(uploads)!={x["file"] for x in m["records"]}:raise ValueError("Upload exact declared filenames")
    from live_engine.seismic_v10k.waveforms import parse_mseed,parse_stationxml
    from live_engine.seismic_mining.records import mining_records
    parsed={};report_ids=set()
    for r in m["records"]:
        b=uploads[r["file"]];k=r["kind"]
        if not isinstance(b,bytes) or not 1<=len(b)<=LIMITS[k]:raise ValueError("Evidence size invalid")
        if digest(b)!=r["sha256"]:raise ValueError("Hash mismatch for "+r["file"])
        if k=="waveform":obj=parse_mseed(b)
        elif k=="station_metadata":obj=parse_stationxml(b)
        elif k=="mining_activity":obj=mining_records(b)
        else:
            obj=parse_source(b)
            if obj["report_id"] in report_ids:raise ValueError("Duplicate source report ID")
            report_ids.add(obj["report_id"])
        parsed[r["file"]]=obj
    return {"manifest":m,"manifest_sha256":digest(manifest_bytes),"parsed":parsed,"provenance":"Operator supplied; hashes checked, authenticity not verified"}
def entries(bundle,kind):
    if bundle is None:return []
    return [(r,bundle["parsed"][r["file"]]) for r in bundle["manifest"]["records"] if r["kind"]==kind]
def consistency(bundle):
    if bundle is None:return []
    case=bundle["manifest"]["case_reference"]
    rows=[]
    for r in bundle["manifest"]["records"]:
        q=bundle["parsed"][r["file"]]
        rows.append({"filename":r["file"],"kind":r["kind"],"digest_check":"Matched at intake",
          "event_reference_matches_case":r["event_reference"]==case,
          "source_report_event_matches_manifest":q["event_reference"]==r["event_reference"] if r["kind"]=="source_report" else None,
          "source_report_issuer_matches_manifest":q["issuer"]==r["issuer"] if r["kind"]=="source_report" else None,
          "authenticity":"Not independently verified"})
    return rows
def summary(bundle):
    rs=consistency(bundle);kind_counts={k:len(entries(bundle,k)) for k in KINDS}
    source_rows=entries(bundle,"source_report")
    values=sorted({q["reported_source"] for _,q in source_rows})
    return {"document_counts":kind_counts,"registered_files":len(rs),
        "declared_event_reference_mismatches":sum(not x["event_reference_matches_case"] for x in rs),
        "source_report_reference_or_issuer_mismatches":sum(x["source_report_event_matches_manifest"] is False or x["source_report_issuer_matches_manifest"] is False for x in rs),
        "source_statement_count":len(source_rows),"different_reported_categories":len(values),
        "source_statement_disagreement":len(values)>1,"physical_source":"Not independently established",
        "note":"Counts and matching identifiers only; no causal inference or authentication"}
def historical_pair():
    from live_engine.seismic_v10k.waveforms import parse_mseed,parse_stationxml
    return parse_mseed((ARCHIVE/"anmo_historical.mseed").read_bytes()),parse_stationxml((ARCHIVE/"anmo_station.xml").read_bytes())
