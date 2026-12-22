"""Deterministic demonstration data: historical ANMO plus invented regional waveforms."""
import json,csv,io,tempfile
from pathlib import Path
import numpy as np
from .schema import iso
from .store import Store
from .processing import from_snapshot,accelerometer_csv
ROOT=Path(__file__).resolve().parents[2]
DATA=ROOT/"data/seismic_v10f"
FIX=DATA/"fixtures"
def make_demo(dbpath,output=FIX):
    output.mkdir(parents=True,exist_ok=True)
    if Path(dbpath).exists():raise ValueError("Demo builder requires a new database")
    store=Store(dbpath);now=1735689850.
    stations=[
     dict(station_id="DEMO-HASSAN",label="Hassan — illustrative synthetic",lat=13.0072,lon=76.0962,stream_id="XX.HAS01.00.HNZ",source_kind="synthetic_acceleration",location_basis="illustrative_town_center",publish_kml=True),
     dict(station_id="DEMO-SAKLESHPUR",label="Sakleshpur — illustrative synthetic",lat=12.943,lon=75.787,stream_id="XX.SAK01.00.HNZ",source_kind="synthetic_acceleration",location_basis="illustrative_town_center",publish_kml=True),
     dict(station_id="ANMO-REPLAY",label="IU.ANMO — historical replay (USA)",lat=34.9459,lon=-106.4572,stream_id="IU.ANMO.00.BHZ",source_kind="historical_replay",location_basis="provider_metadata",publish_kml=True)]
    # Use the exact provider registry coordinates for ANMO if present.
    from live_engine.seismic_v10d.sources import archive
    for r in archive("stations_global")["stations"]:
        if r["network"]=="IU" and r["station"]=="ANMO" and r["kind"]=="provider metadata":
            stations[-1]["lat"]=r["lat"];stations[-1]["lon"]=r["lon"];break
    rng=np.random.default_rng(16)
    t=np.arange(800)/40;x=.04*np.sin(2*np.pi*1.8*t)*np.exp(-((t-8)/2.5)**2)
    demo_waves={}
    for i,reg in enumerate(stations):
        _,tok=store.register(reg,now=now-100);store.heartbeat(reg["station_id"],tok,now=now-10-i)
        if i==2:v=from_snapshot(ROOT/"data/seismic_v10e/fixtures/anmo_replay.json")
        else:
            wave=(x if i==0 else .75*np.roll(x,3))+rng.normal(0,.001,len(t))
            v=dict(stream_id=reg["stream_id"],source_kind=reg["source_kind"],units="m/s²",rate_hz=40,t=(1735689600+t).tolist(),x=wave.tolist())
            # First half and complete snapshot demonstrate overlapping archive windows.
            half=dict(v,t=v["t"][:400],x=v["x"][:400]);store.ingest(reg["station_id"],tok,half,now=now-40)
            if i==0:
                with (output/"synthetic_acceleration.csv").open("w") as f:
                    w=csv.writer(f);w.writerow(["time_utc","east_m_s2","north_m_s2","up_m_s2"])
                    for j,ti in enumerate(v["t"]):w.writerow([iso(ti),0.5*wave[j],0.75*wave[j],wave[j]])
        store.ingest(reg["station_id"],tok,v,now=now-20-i)
        demo_waves[reg["station_id"]]=[store.waveform(reg["station_id"],r["packet_id"]) for r in store.history(reg["station_id"])]
        (output/("register_"+reg["station_id"]+".json")).write_text(json.dumps(reg,indent=2))
    demo={"mode":"DEMO_ONLY","server_time":now,"stations":store.stations(now),"stats":store.stats(),"waveforms":demo_waves}
    (output/"gateway_demo.json").write_text(json.dumps(demo,separators=(",",":"),allow_nan=False))
    return demo
class DemoClient:
    def __init__(self,path=FIX/"gateway_demo.json"):self.d=json.loads(Path(path).read_text())
    def stations(self):return {"server_time":self.d["server_time"],"stations":self.d["stations"]}
    def stats(self):return self.d["stats"]
    def history(self,id,limit=30,offset=0):return [x["summary"] for x in self.d["waveforms"][id][offset:offset+limit]]
    def latest(self,id):return self.d["waveforms"][id][0]
    def waveform(self,id,pid):return next(x for x in self.d["waveforms"][id] if x["summary"]["packet_id"]==pid)
