"""Provider-separated archived catalogue database. No cross-provider identity merge."""
import sqlite3,json,csv,io
from live_engine.seismic_v10a.core import number,timestamp,iso,select,REGION
from live_engine.seismic_v10a.providers import ROOT
SOURCES=("NCS","EMSC","GFZ")
def snapshots(root=ROOT):
    rows=[]
    for provider in SOURCES:
        p=root/"data/seismic_v10c/snapshots"/("archive_"+provider.lower()+".json")
        if not p.exists():p=root/"data/seismic_v10b/snapshots"/(provider.lower()+".json")
        if not p.exists():continue
        d=json.loads(p.read_text())
        if d["provider"]!=provider:raise ValueError("Snapshot identity mismatch")
        rows.append(d)
    return rows
def create_db(source_data):
    db=sqlite3.connect(":memory:")
    db.execute("""CREATE TABLE sources(provider TEXT PRIMARY KEY,retrieved_utc TEXT,coverage TEXT,possibly_limited INTEGER,record_count INTEGER)""")
    db.execute("""CREATE TABLE events(provider TEXT,event_id TEXT,time_utc TEXT,lat REAL,lon REAL,depth_km REAL,mag REAL,mag_type TEXT,place TEXT,url TEXT,status TEXT,event_type TEXT,contributor TEXT,PRIMARY KEY(provider,event_id))""")
    for d in source_data:
        provider=d["provider"]
        if provider not in SOURCES:raise ValueError("Unexpected source")
        date=iso(timestamp(d["retrieved_utc"]));events=d["events"]
        db.execute("INSERT INTO sources VALUES (?,?,?,?,?)",(provider,date,str(d["coverage"]),int(d["possibly_limited"]),len(events)))
        for e in events:
            if e["source"]!=provider:raise ValueError("Event provenance mismatch")
            lat,lon=number(e["lat"]),number(e["lon"])
            if abs(lat)>90 or abs(lon)>180:raise ValueError("Invalid event coordinates")
            optional=lambda v:None if v is None else number(v)
            db.execute("INSERT INTO events VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",(provider,str(e["id"]),iso(timestamp(e["time_utc"])),lat,lon,optional(e["depth_km"]),optional(e["mag"]),str(e["mag_type"]),str(e["place"]),str(e["url"]),str(e["status"]),str(e.get("event_type","unspecified")),str(e.get("contributor",""))))
    db.commit();return db
def source_list(db):
    db.row_factory=sqlite3.Row
    return [dict(x) for x in db.execute("SELECT * FROM sources ORDER BY provider")]
def query(db,provider,start,end,center=REGION,radius=150,minimum=None):
    if provider not in SOURCES or start>end or not 0<radius<=1000:raise ValueError("Invalid query")
    db.row_factory=sqlite3.Row
    # Timestamp normalization may include optional fractions; compare parsed UTC times in select.
    rows=[dict(x) for x in db.execute("SELECT * FROM events WHERE provider=?",(provider,))]
    for e in rows:e["id"]=e["event_id"];e["source"]=provider
    return select(rows,center,radius,start,end,minimum)
def csv_export(rows):
    s=io.StringIO();w=csv.DictWriter(s,fieldnames=list(rows[0]) if rows else ["provider","event_id"])
    w.writeheader();w.writerows(rows);return s.getvalue()
