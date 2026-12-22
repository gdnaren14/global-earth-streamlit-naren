"""Explicit offline maintenance. No destructive action is exposed by the dashboard."""
import sqlite3, json, os, re, math, time
from pathlib import Path
from contextlib import closing
from live_engine.seismic_v10f.schema import station,packet
from live_engine.seismic_v10f.store import MAX_STATIONS,MAX_PACKETS_PER_STATION,MAX_ARCHIVE_BYTES

def readonly(path):
    p=Path(path).resolve(strict=True)
    return sqlite3.connect(p.as_uri()+"?mode=ro",uri=True,timeout=5)

def _integrity(c,full=True):
    if c.execute("PRAGMA integrity_check").fetchall()!=[("ok",)]:raise ValueError("SQLite integrity check failed")
    if c.execute("PRAGMA foreign_key_check").fetchone():raise ValueError("Broken foreign keys")
    objects=c.execute("SELECT type,name FROM sqlite_master WHERE name NOT LIKE 'sqlite_%'").fetchall()
    if set(objects)!={("table","stations"),("table","packets"),("index","packet_latest")}:
        raise ValueError("Not an expected V1.0F archive schema")
    for table,keys in (("stations",["id","meta","token_hash","registered","heartbeat","enabled"]),
                       ("packets",["station_id","packet_id","sample_end","received","summary","payload","size"])):
        if [q[1] for q in c.execute("PRAGMA table_info("+table+")")]!=keys:
            raise ValueError("Unexpected archive table columns")
    stations={}
    for id,meta,token_hash,registered,heartbeat,enabled in c.execute("SELECT * FROM stations"):
        m=station(json.loads(meta))
        if m["station_id"]!=id or not re.fullmatch("[0-9a-f]{64}",token_hash) or enabled not in (0,1):raise ValueError("Invalid station record")
        if not math.isfinite(registered) or (heartbeat is not None and not math.isfinite(heartbeat)):raise ValueError("Invalid station timestamps")
        stations[id]=m
    n,b=c.execute("SELECT count(*),coalesce(sum(size),0) FROM packets").fetchone()
    if len(stations)>MAX_STATIONS or b>MAX_ARCHIVE_BYTES or n>MAX_STATIONS*MAX_PACKETS_PER_STATION:
        raise ValueError("Archive over supported limits")
    if c.execute("SELECT 1 FROM packets GROUP BY station_id HAVING count(*)>? LIMIT 1",(MAX_PACKETS_PER_STATION,)).fetchone():raise ValueError("Station archive limit exceeded")
    if full:
        for id,pid,end,received,summary,payload,size in c.execute("SELECT * FROM packets"):
            if id not in stations or not math.isfinite(received) or not isinstance(payload,bytes) or size!=len(payload):raise ValueError("Invalid packet metadata")
            _,raw,s=packet(json.loads(payload),stations[id],now=received)
            if raw!=payload or s["packet_id"]!=pid or s["sample_end"]!=end or s!=json.loads(summary):
                raise ValueError("Packet hash, content or summary mismatch")
    return dict(stations=len(stations),packets=n,payload_bytes=b,integrity="ok",payloads_checked=bool(full))

def audit(path):
    with closing(readonly(path)) as c:
        c.execute("BEGIN")
        return _integrity(c)

def _fresh(path):
    p=Path(path)
    p.parent.mkdir(parents=True,exist_ok=True)
    # Never overwrite, including a symlink or an existing empty file.
    for suffix in ("-wal","-shm","-journal"):
        if os.path.lexists(str(p)+suffix):raise FileExistsError("Destination sidecar already exists")
    fd=os.open(p,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600);os.close(fd)
    return p

def _copy(source,destination):
    p=_fresh(destination)
    try:
        with closing(readonly(source)) as src,closing(sqlite3.connect(p,timeout=5)) as dst:
            deadline=time.monotonic()+60
            def progress(status,remaining,total):
                if time.monotonic()>deadline:raise TimeoutError("SQLite backup exceeded 60 seconds")
            src.backup(dst,pages=256,sleep=.05,progress=progress)
            # Make the delivered snapshot self-contained, without WAL sidecars.
            dst.execute("PRAGMA journal_mode=DELETE").fetchone()
            dst.commit()
        result=audit(p)
        return result
    except BaseException:
        for q in (p,Path(str(p)+"-wal"),Path(str(p)+"-shm"),Path(str(p)+"-journal")):
            q.unlink(missing_ok=True)
        raise

def backup(source,destination):
    """SQLite online snapshot, then validate all canonical packet payloads."""
    return _copy(source,destination)

def restore(source,destination):
    """Restore into new database, disable restored credentials pending rotation."""
    result=_copy(source,destination)
    with closing(sqlite3.connect(destination)) as c:
        c.execute("UPDATE stations SET enabled=0")
        c.commit()
    result=audit(destination);result["stations_disabled"]=True
    return result

def _plan(c,cutoff):
    if not math.isfinite(cutoff) or cutoff<0:raise ValueError("Invalid UTC cutoff")
    # Keep the latest sample window from every station, independent of receipt order.
    return c.execute("""
      SELECT station_id,packet_id,size,received FROM packets AS p
      WHERE received < ? AND packet_id != (
        SELECT packet_id FROM packets WHERE station_id=p.station_id
        ORDER BY sample_end DESC,received DESC,packet_id LIMIT 1
      ) ORDER BY station_id,received,packet_id
    """,(cutoff,)).fetchall()

def preview(path,cutoff):
    with closing(readonly(path)) as c:
        c.execute("BEGIN");before=_integrity(c)
        candidates=_plan(c,cutoff)
    return dict(cutoff_epoch=cutoff,candidates=len(candidates),logical_bytes=sum(r[2] for r in candidates),archive_packets=before["packets"],preserve_latest=True)

def prune(source,cutoff,backup_path,confirm=False):
    """Explicit offline operation; verified pre-delete backup under writer lock."""
    if confirm is not True:raise ValueError("Explicit apply confirmation required")
    source=Path(source).resolve(strict=True)
    with closing(sqlite3.connect(source,timeout=5)) as c:
        c.execute("PRAGMA foreign_keys=ON")
        c.execute("BEGIN IMMEDIATE")
        try:
            before=_integrity(c)
            candidates=_plan(c,cutoff)
            # Lock prevents ingestion while the other read connection copies the committed state.
            b=backup(source,backup_path)
            if b["packets"]!=before["packets"] or b["payload_bytes"]!=before["payload_bytes"]:
                raise ValueError("Backup does not match pre-delete archive")
            c.executemany("DELETE FROM packets WHERE station_id=? AND packet_id=?",[(r[0],r[1]) for r in candidates])
            after=_integrity(c)
            if before["packets"]-after["packets"]!=len(candidates):raise ValueError("Unexpected deletion count")
            c.commit()
        except BaseException:
            c.rollback();raise
    return dict(deleted=len(candidates),logical_bytes_removed=sum(r[2] for r in candidates),remaining=after["packets"],backup_verified=True)
