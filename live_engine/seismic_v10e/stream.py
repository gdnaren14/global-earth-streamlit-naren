"""One exact NSLC, one SeedLink v3 TCP connection; no credentials or automatic reconnection.
This is a research collector, not an early-warning or continuously operated safety system.
"""
from pathlib import Path
from datetime import datetime,timezone
import socket,time,re,math,json,os,tempfile
from io import BytesIO
import numpy as np
from obspy import read
ROOT=Path(__file__).resolve().parents[2]
DATA=ROOT/"data/seismic_v10e"
HOST="rtserve.earthscope.org"
PORT=18000
MAX_SAMPLES=120_000
MAX_SNAPSHOT=8_000_000
KINDS=("historical_replay","seedlink_capture")
def iso(epoch):return datetime.fromtimestamp(epoch,timezone.utc).isoformat().replace("+00:00","Z")
def codes(sid):
    p=sid.strip().upper().split(".")
    if len(p)!=4 or not all(re.fullmatch(r,x) is not None for r,x in zip((r"[A-Z0-9]{1,2}",r"[A-Z0-9]{1,5}",r"(?:[A-Z0-9]{2})?",r"[A-Z0-9]{3}"),p)):
        raise ValueError("Exact NET.STA.LOC.CHA codes required; no wildcard or newline")
    return tuple(p)
def decode(packet):
    if len(packet)!=520 or not re.fullmatch(b"SL[0-9A-Fa-f]{6}",packet[:8]):
        raise ValueError("Expected SeedLink v3 data packet (8+512 bytes)")
    st=read(BytesIO(packet[8:]),format="MSEED")
    if len(st)!=1 or not 1<=len(st[0].data)<=10000:raise ValueError("Expected one bounded MiniSEED trace")
    tr=st[0];return dict(sid=tr.id,seq=int(packet[2:8],16),start=float(tr.stats.starttime.timestamp),rate=float(tr.stats.sampling_rate),values=np.asarray(tr.data,float))
class Buffer:
    """Retain bounded samples on one rate/alignment grid. First value wins conflicts."""
    def __init__(self,sid,retention_s=120,max_samples=MAX_SAMPLES):
        self.sid=".".join(codes(sid))
        if not 1<=retention_s<=3600 or not 2<=max_samples<=MAX_SAMPLES:raise ValueError("Invalid retention")
        self.retention_s=float(retention_s);self.max_samples=int(max_samples)
        self.origin=None;self.rate=None;self.points={};self.last_arrival=None;self.latencies=[]
        self.metrics=dict(packets=0,accepted_samples=0,duplicate_samples=0,conflicting_samples=0,expired_samples=0,evicted_samples=0,rejected_packets=0,record_sequence_last=None)
    def push(self,p,arrival):
        try:
            if p["sid"]!=self.sid:raise ValueError("Packet stream mismatch")
            x=np.asarray(p["values"],float);rate=float(p["rate"]);start=float(p["start"]);arrival=float(arrival)
            if x.ndim!=1 or not 1<=len(x)<=10000 or not np.isfinite(x).all() or not all(math.isfinite(v) for v in (rate,start,arrival)) or not 0<rate<=10000 or not 0<=start<4.2e9 or not 0<=arrival<4.2e9:
                raise ValueError("Invalid packet")
            if self.rate is not None and not math.isclose(rate,self.rate,rel_tol=1e-9):raise ValueError("Sample rate changed; restart collector for new epoch")
            origin=start if self.origin is None else self.origin
            offset=(start-origin)*rate
            if abs(offset-round(offset))>max(.002,np.spacing(max(abs(start),abs(origin)))*rate*4):
                raise ValueError("Off-grid packet time")
            seq=int(p["seq"])
            if not 0<=seq<=0xffffff:raise ValueError("Sequence outside v3 range")
        except (ValueError,KeyError,TypeError,OverflowError):
            self.metrics["rejected_packets"]+=1;raise
        if self.origin is None:self.origin=start;self.rate=rate
        i=int(round(offset));last=i+len(x)-1
        end=max(last,max(self.points,default=last))
        capacity=min(self.max_samples,max(2,int(self.retention_s*rate)))
        cut=end-capacity+1
        expired=[k for k in self.points if k<cut]
        for k in expired:del self.points[k]
        self.metrics["evicted_samples"]+=len(expired)
        for j,val in enumerate(x,i):
            if j<cut:self.metrics["expired_samples"]+=1
            elif j in self.points:
                self.metrics["duplicate_samples" if self.points[j]==val else "conflicting_samples"]+=1
            else:self.points[j]=float(val);self.metrics["accepted_samples"]+=1
        self.metrics["packets"]+=1;self.metrics["record_sequence_last"]=seq
        self.last_arrival=arrival
        self.latencies=(self.latencies+[float(arrival-(start+(len(x)-1)/rate))])[-1000:]
    def snapshot(self,kind,status,source,error=None,now=None):
        if kind not in KINDS:raise ValueError("Unknown data kind")
        i=sorted(self.points);t=[self.origin+j/self.rate for j in i]
        missing=(i[-1]-i[0]+1-len(i)) if i else 0
        return dict(schema=1,kind=kind,status=status,source=source,error=error,sid=self.sid,
                    rate=self.rate,t=t,x=[self.points[j] for j in i],missing_internal=missing,
                    retention_s=self.retention_s,metrics=self.metrics.copy(),arrival_utc=iso(self.last_arrival) if self.last_arrival is not None else None,
                    latency_seconds=self.latencies.copy(),published_utc=iso(time.time() if now is None else now),units="counts")
def save_snapshot(path,d):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    raw=json.dumps(d,allow_nan=False,separators=(",",":")).encode()
    if len(raw)>MAX_SNAPSHOT:raise ValueError("Snapshot too large")
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:
        temp=Path(f.name);f.write(raw)
    try:os.replace(temp,path)
    finally:
        if temp.exists():temp.unlink()
def load_snapshot(path):
    with open(path,"rb") as f:raw=f.read(MAX_SNAPSHOT+1)
    if len(raw)>MAX_SNAPSHOT:raise ValueError("Oversized snapshot")
    d=json.loads(raw)
    if d.get("schema")!=1 or d.get("kind") not in KINDS or d.get("units")!="counts":raise ValueError("Unrecognized snapshot")
    codes(d["sid"]);t=np.asarray(d["t"],float);x=np.asarray(d["x"],float)
    if t.ndim!=1 or x.shape!=t.shape or len(t)>MAX_SAMPLES or not np.isfinite(t).all() or not np.isfinite(x).all() or np.any(np.diff(t)<=0):raise ValueError("Invalid snapshot arrays")
    if len(t) and (not isinstance(d["rate"],(int,float)) or not 0<d["rate"]<=10000):raise ValueError("Invalid rate")
    if d["kind"]=="seedlink_capture" and d["source"]!=HOST+":"+str(PORT):raise ValueError("Unexpected capture source")
    return d
class Protocol:
    def __init__(self,s,deadline):self.s=s;self.deadline=deadline;self.pending=bytearray()
    def limit(self):
        left=self.deadline-time.monotonic()
        if left<=0:raise TimeoutError("Capture deadline reached")
        self.s.settimeout(min(left,5.0))
    def take(self,n):
        while len(self.pending)<n:
            self.limit();b=self.s.recv(min(65536,max(4096,n-len(self.pending))))
            if not b:raise EOFError("SeedLink connection closed")
            self.pending.extend(b)
        out=bytes(self.pending[:n]);del self.pending[:n];return out
    def line(self):
        b=bytearray()
        while len(b)<1024:
            x=self.take(1);b.extend(x)
            if x==b"\n":return bytes(b).strip()
        raise ValueError("Handshake line too long")
    def send(self,cmd):
        self.limit();self.s.sendall(cmd.encode("ascii")+b"\r")
    def ack(self,cmd):
        self.send(cmd);r=self.line()
        if r!=b"OK":raise RuntimeError(f"SeedLink rejected {cmd.split()[0]}: {r[:120]!r}")
    def negotiate(self,sid):
        net,sta,loc,ch=codes(sid);self.send("HELLO")
        greeting=self.line();self.line()
        if b"seedlink" not in greeting.lower():raise RuntimeError("Unexpected HELLO response")
        self.ack(f"STATION {sta} {net}");self.ack("SELECT "+(loc or "--")+ch+".D")
        self.ack("DATA");self.send("END")
    def packet(self):return self.take(520)
def capture(sid,duration_s,output,retention_s=120,connect=socket.create_connection):
    if not 1<=duration_s<=3600:raise ValueError("Duration must be 1–3600 seconds")
    b=Buffer(sid,retention_s);source=HOST+":"+str(PORT);end=time.monotonic()+duration_s
    status="completed";error=None
    try:
        with connect((HOST,PORT),timeout=min(5,duration_s)) as s:
            p=Protocol(s,end);p.negotiate(b.sid)
            while time.monotonic()<end:
                try:raw=p.packet()
                except socket.timeout:
                    if time.monotonic()>=end:break
                    continue
                pkt=decode(raw);b.push(pkt,time.time())
                save_snapshot(output,b.snapshot("seedlink_capture","receiving",source))
    except EOFError as e:status="closed";error=str(e)
    except TimeoutError as e:
        if b.metrics["packets"]==0:status="failed";error=str(e)
    except Exception as e:status="failed";error=f"{type(e).__name__}: {e}"
    if not b.metrics["packets"] and status=="completed":status="no_packets"
    d=b.snapshot("seedlink_capture",status,source,error);save_snapshot(output,d)
    return d
def replay(raw,sid="IU.ANMO.00.BHZ",retention_s=120):
    if not raw or len(raw)%512 or len(raw)>2_000_000:raise ValueError("Expected bounded 512-byte MiniSEED records")
    b=Buffer(sid,retention_s)
    for i in range(0,len(raw),512):
        pkt=decode(("SL%06X"%(i//512)).encode()+raw[i:i+512])
        # Deterministic synthetic receipt time, never measured network latency.
        b.push(pkt,pkt["start"]+(len(pkt["values"])-1)/pkt["rate"]+2.0)
    return b.snapshot("historical_replay","replay_complete","EarthScope historical IU.ANMO reference (simulated receipt)",now=max(b.latencies,default=0)+max(b.points)/b.rate+b.origin)
