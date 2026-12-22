"""Fictional event and stations at illustrative regional town centres."""
import json,tempfile
from pathlib import Path
import numpy as np
from live_engine.seismic_v10f.demo import DemoClient
from live_engine.seismic_v10f.store import Store
from live_engine.seismic_v10f.schema import iso
from live_engine.seismic_v10g.demo import demo_client as previous
from .signal import guided_pick
from .model import xy,travel,locate
ROOT=Path(__file__).resolve().parents[2];FIX=ROOT/"data/seismic_v10h/fixtures"
START=1735689600.;ORIGIN=START+9
TRUE=dict(lat=13.12,lon=75.91,origin_epoch=ORIGIN,depth_km=8.,vp=6.,vs=3.5)
STATIONS=[
("SYN-CHIKKAMAGALURU","CKG01","Chikkamagaluru",13.3153,75.7754),
("SYN-HASSAN","HAS01","Hassan",13.0072,76.0962),
("SYN-SAKLESHPUR","SAK01","Sakleshpur",12.943,75.787),
("SYN-MUDIGERE","MUD01","Mudigere",13.1335,75.6452),
("SYN-BELUR","BEL01","Belur",13.1635,75.8684)]
def build():
    FIX.mkdir(parents=True,exist_ok=True)
    lat0,lon0=np.mean([(r[3],r[4]) for r in STATIONS],axis=0)
    epic=xy(TRUE["lat"],TRUE["lon"],lat0,lon0);rng=np.random.default_rng(2026);picks=[];arrivals=[]
    with tempfile.TemporaryDirectory() as tmp:
        s=Store(Path(tmp)/"demo.sqlite")
        t=START+np.arange(4500)/100
        for id,code,name,lat,lon in STATIONS:
            reg=dict(station_id=id,label=name+" — synthetic illustration",lat=lat,lon=lon,stream_id="XX."+code+".00.HNZ",source_kind="synthetic_acceleration",location_basis="illustrative_town_center",publish_kml=True)
            _,tok=s.register(reg,now=START)
            d=float(np.linalg.norm(xy(lat,lon,lat0,lon0)-epic));q=travel(d,TRUE["depth_km"],TRUE["vp"],TRUE["vs"])
            pt,st=ORIGIN+q["p_s"],ORIGIN+q["s_s"]
            x=rng.normal(0,.00008,len(t))
            for a,f,tau,amp in [(pt,7.,.3,.018),(st,3.,.8,.04)]:
                u=t-a;m=u>=0;x[m]+=amp*np.sin(2*np.pi*f*u[m])*np.exp(-u[m]/tau)
            packet=dict(stream_id=reg["stream_id"],source_kind=reg["source_kind"],units="m/s²",rate_hz=100.,t=t.tolist(),x=x.tolist())
            s.ingest(id,tok,packet,now=START+60)
            s.heartbeat(id,tok,now=START+61)
            for phase,truth in (("P",pt),("S",st)):
                # Intentionally truth-guided window: numerical demonstration, not blind benchmark.
                cand=guided_pick(packet,truth-.35,truth+.8,baseline_s=.7,sigma=6.,smooth_s=.04)["candidate_utc_epoch"]
                if cand is None:raise ValueError(f"Demo guided pick not found: {id} {phase}")
                picks.append(dict(station_id=id,lat=lat,lon=lon,phase=phase,pick_epoch=cand,uncertainty_s=.08))
                arrivals.append(dict(station_id=id,phase=phase,truth_epoch=truth,pick_epoch=cand,error_s=cand-truth,distance_km=d))
        # Prior real historical recording is only for filtering/spectrum, not this event model.
        old=previous();r=next(r for r in old.stations()["stations"] if r["station_id"]=="ANMO-REPLAY")
        reg={k:r[k] for k in ("station_id","label","lat","lon","stream_id","source_kind","location_basis","publish_kml")}
        _,tok=s.register(reg,now=START);s.ingest(reg["station_id"],tok,old.latest(reg["station_id"])["packet"],now=START+60)
        now=START+65
        data=dict(mode="DEMO_ONLY",server_time=now,stations=s.stations(now),stats=s.stats(),waveforms={r["station_id"]:[s.waveform(r["station_id"],h["packet_id"]) for h in s.history(r["station_id"])] for r in s.stations(now)})
        (FIX/"waveform_demo.json").write_text(json.dumps(data,separators=(",",":"),allow_nan=False))
    result=locate(picks,TRUE["depth_km"],TRUE["vp"],TRUE["vs"])
    event=dict(mode="SYNTHETIC_ONLY",note="Truth-guided picks from known synthetic arrival windows; not a blind detection benchmark.",truth=TRUE,arrivals=arrivals,picks=picks,fit=result)
    (FIX/"synthetic_event.json").write_text(json.dumps(event,indent=2,allow_nan=False))
    return data,event
def client():return DemoClient(FIX/"waveform_demo.json")
def event():return json.loads((FIX/"synthetic_event.json").read_text())
