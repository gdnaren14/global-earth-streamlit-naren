"""Single-host SQLite archive; separate receipt times, sample times and heartbeat times."""
import sqlite3,json,hashlib,hmac,secrets
from pathlib import Path
from contextlib import contextmanager
from .schema import station,packet,epoch_now,DEMO_KINDS,sid
MAX_STATIONS=50
MAX_ARCHIVE_BYTES=100_000_000
MAX_PACKETS_PER_STATION=2000
class Conflict(ValueError):pass
class Missing(ValueError):pass
class Capacity(ValueError):pass
class Denied(ValueError):pass
def digest_token(token):return hashlib.sha256(token.encode()).hexdigest()
def make_token():return secrets.token_urlsafe(32)
def check_token(token,expected):
    return isinstance(token,str) and len(token)<=256 and hmac.compare_digest(digest_token(token),expected)
class Store:
    def __init__(self,path,max_bytes=MAX_ARCHIVE_BYTES,max_packets=MAX_PACKETS_PER_STATION):
        self.path=Path(path);self.path.parent.mkdir(parents=True,exist_ok=True);self.max_bytes=max_bytes;self.max_packets=max_packets
        with self.db() as c:
            c.execute("PRAGMA journal_mode=WAL")
            c.executescript("""
                CREATE TABLE IF NOT EXISTS stations(id TEXT PRIMARY KEY, meta TEXT NOT NULL, token_hash TEXT NOT NULL, registered REAL NOT NULL, heartbeat REAL, enabled INTEGER NOT NULL DEFAULT 1);
                CREATE TABLE IF NOT EXISTS packets(station_id TEXT NOT NULL REFERENCES stations(id), packet_id TEXT NOT NULL, sample_end REAL NOT NULL, received REAL NOT NULL, summary TEXT NOT NULL, payload BLOB NOT NULL, size INTEGER NOT NULL, PRIMARY KEY(station_id,packet_id));
                CREATE INDEX IF NOT EXISTS packet_latest ON packets(station_id,sample_end DESC,received DESC,packet_id);
            """)
    @contextmanager
    def db(self,write=False):
        c=sqlite3.connect(self.path,timeout=5);c.row_factory=sqlite3.Row;c.execute("PRAGMA foreign_keys=ON")
        try:
            if write:c.execute("BEGIN IMMEDIATE")
            yield c;c.commit()
        except BaseException:c.rollback();raise
        finally:c.close()
    def register(self,v,now=None):
        d=station(v);token=make_token();now=epoch_now() if now is None else now
        with self.db(True) as c:
            if c.execute("SELECT 1 FROM stations WHERE id=?",(d["station_id"],)).fetchone():raise Conflict("Station already registered")
            if c.execute("SELECT count(*) FROM stations").fetchone()[0]>=MAX_STATIONS:raise Capacity("Station limit reached")
            c.execute("INSERT INTO stations(id,meta,token_hash,registered) VALUES (?,?,?,?)",(d["station_id"],json.dumps(d),digest_token(token),now))
        return d,token
    def authorize(self,c,id,token):
        r=c.execute("SELECT * FROM stations WHERE id=?",(sid(id),)).fetchone()
        # Same error for unknown station, revoked station and incorrect token.
        if not r or not r["enabled"] or not check_token(token,r["token_hash"]):raise Denied("Invalid station credential")
        return r
    def rotate(self,id):
        token=make_token()
        with self.db(True) as c:
            if not c.execute("UPDATE stations SET token_hash=?,enabled=1 WHERE id=?",(digest_token(token),sid(id))).rowcount:raise Missing("Unknown station")
        return token
    def disable(self,id):
        with self.db(True) as c:
            if not c.execute("UPDATE stations SET enabled=0 WHERE id=?",(sid(id),)).rowcount:raise Missing("Unknown station")
    def heartbeat(self,id,token,now=None):
        now=epoch_now() if now is None else now
        with self.db(True) as c:
            self.authorize(c,id,token);c.execute("UPDATE stations SET heartbeat=? WHERE id=?",(now,id))
        return {"station_id":id,"heartbeat_received":now}
    def ingest(self,id,token,v,now=None):
        now=epoch_now() if now is None else now
        with self.db(True) as c:
            reg=json.loads(self.authorize(c,id,token)["meta"])
            _,raw,s=packet(v,reg,now);p=s["packet_id"]
            old=c.execute("SELECT received,summary FROM packets WHERE station_id=? AND packet_id=?",(id,p)).fetchone()
            if old:return dict(json.loads(old["summary"]),received=old["received"],duplicate=True)
            count=c.execute("SELECT count(*) FROM packets WHERE station_id=?",(id,)).fetchone()[0]
            total=c.execute("SELECT coalesce(sum(size),0) FROM packets").fetchone()[0]
            if count>=self.max_packets or total+len(raw)>self.max_bytes:raise Capacity("Archive quota reached. No data silently deleted.")
            c.execute("INSERT INTO packets VALUES (?,?,?,?,?,?,?)",(id,p,s["sample_end"],now,json.dumps(s),raw,len(raw)))
        return dict(s,received=now,duplicate=False)
    @staticmethod
    def _summary(r):return dict(json.loads(r["summary"]),received=r["received"])
    def stations(self,now=None):
        now=epoch_now() if now is None else now;out=[]
        with self.db() as c:
            for r in c.execute("SELECT * FROM stations ORDER BY id").fetchall():
                m=json.loads(r["meta"])
                latest=c.execute("SELECT summary,received FROM packets WHERE station_id=? ORDER BY sample_end DESC,received DESC,packet_id LIMIT 1",(r["id"],)).fetchone()
                receipt=c.execute("SELECT max(received),count(*) FROM packets WHERE station_id=?",(r["id"],)).fetchone()
                s=self._summary(latest) if latest else None
                out.append(dict(m,enabled=bool(r["enabled"]),registered=r["registered"],heartbeat_received=r["heartbeat"],last_packet_received=receipt[0],archive_count=receipt[1],latest=s,
                    heartbeat_age_s=None if r["heartbeat"] is None else now-r["heartbeat"],
                    receipt_age_s=None if receipt[0] is None else now-receipt[0],
                    sample_age_s=None if s is None else now-s["sample_end"],
                    demo=m["source_kind"] in DEMO_KINDS))
        return out
    def history(self,id,limit=30,offset=0):
        if not 1<=limit<=100 or not 0<=offset<=10000:raise ValueError("Invalid pagination")
        with self.db() as c:
            if not c.execute("SELECT 1 FROM stations WHERE id=?",(sid(id),)).fetchone():raise Missing("Unknown station")
            return [self._summary(r) for r in c.execute("SELECT summary,received FROM packets WHERE station_id=? ORDER BY sample_end DESC,received DESC,packet_id LIMIT ? OFFSET ?",(id,limit,offset))]
    def waveform(self,id,pid=None):
        with self.db() as c:
            if pid is None:r=c.execute("SELECT * FROM packets WHERE station_id=? ORDER BY sample_end DESC,received DESC,packet_id LIMIT 1",(sid(id),)).fetchone()
            else:r=c.execute("SELECT * FROM packets WHERE station_id=? AND packet_id=?",(sid(id),pid)).fetchone()
            if not r:raise Missing("Waveform not found")
            return dict(station_id=id,summary=self._summary(r),packet=json.loads(r["payload"]))
    def stats(self):
        with self.db() as c:
            n,b=c.execute("SELECT count(*),coalesce(sum(size),0) FROM packets").fetchone()
            return {"stations":c.execute("SELECT count(*) FROM stations").fetchone()[0],"packets":n,"payload_bytes":b,"quota_bytes":self.max_bytes,"quota_packets_per_station":self.max_packets}
