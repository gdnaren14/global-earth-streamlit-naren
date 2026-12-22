"""Deterministic V1.0G fixture and imported evidence; no actual regional sensors."""
from pathlib import Path
import tempfile,json,csv
import numpy as np
from live_engine.seismic_v10f.demo import DemoClient
from live_engine.seismic_v10f.store import Store
from live_engine.seismic_v10f.schema import iso
from .evidence import CLOCK_COLUMNS,CAL_COLUMNS
ROOT=Path(__file__).resolve().parents[2]
FIX=ROOT/"data/seismic_v10g/fixtures"
NOW=1735689900.
def write_csv(path,fields,rows):
    with path.open("w",encoding="utf-8",newline="") as f:
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(rows)
def build():
    FIX.mkdir(parents=True,exist_ok=True)
    prior=DemoClient()
    with tempfile.TemporaryDirectory() as tmp:
        s=Store(Path(tmp)/"demo.sqlite")
        keys=("station_id","label","lat","lon","stream_id","source_kind","location_basis","publish_kml")
        for r in prior.stations()["stations"]:
            reg={k:r[k] for k in keys};id=reg["station_id"]
            _,token=s.register(reg,now=NOW-600)
            for h in reversed(prior.history(id)):
                s.ingest(id,token,prior.waveform(id,h["packet_id"])["packet"],now=h["received"])
            s.heartbeat(id,token,now=NOW-10)
        reg=dict(station_id="DEMO-CHIKKAMAGALURU",label="Chikkamagaluru — illustrative synthetic",lat=13.3153,lon=75.7754,
                 stream_id="XX.CKG01.00.HNZ",source_kind="synthetic_acceleration",location_basis="illustrative_town_center",publish_kml=True)
        id=reg["station_id"];_,tok=s.register(reg,now=NOW-600)
        t0=NOW-40;rate=40.;idx=np.arange(1200)
        x=.018*np.sin(2*np.pi*2*idx/rate)+.001*np.cos(2*np.pi*9*idx/rate)
        # Unambiguous 20-sample internal gap; 100 overlapping samples; delayed older upload.
        def w(ix):
            return dict(stream_id=reg["stream_id"],source_kind=reg["source_kind"],units="m/s²",rate_hz=rate,
                        t=(t0+ix/rate).tolist(),x=x[ix].tolist())
        s.ingest(id,tok,w(idx[:400]),now=NOW-8)
        s.ingest(id,tok,w(idx[600:]),now=NOW-5)
        s.ingest(id,tok,w(np.r_[idx[300:480],idx[500:600]]),now=NOW-2)
        s.heartbeat(id,tok,now=NOW-200)
        d=dict(mode="DEMO_ONLY",server_time=NOW,stations=s.stations(NOW),stats=s.stats(),
               waveforms={r["station_id"]:[s.waveform(r["station_id"],h["packet_id"]) for h in s.history(r["station_id"])] for r in s.stations(NOW)})
        (FIX/"quality_demo.json").write_text(json.dumps(d,separators=(",",":"),allow_nan=False))
    ids=["DEMO-CHIKKAMAGALURU","DEMO-HASSAN","DEMO-SAKLESHPUR"]
    write_csv(FIX/"synthetic_clock_evidence.csv",CLOCK_COLUMNS,[
        dict(station_id=id,measured_utc=iso(NOW-age),source=src,offset_ms=offset,uncertainty_ms=unc,lock_status=lock,evidence_ref="SYNTHETIC-"+str(i))
        for i,(id,age,src,offset,unc,lock) in enumerate(zip(ids,[60,60,7200],["GPS","NTP","GPS"],[.5,12,2],[.2,1,1],["locked","locked","unknown"]))])
    write_csv(FIX/"synthetic_calibration_registry.csv",CAL_COLUMNS,[
        dict(station_id=id,stream_id=next(r["stream_id"] for r in d["stations"] if r["station_id"]==id),instrument_id="DEMO-INSTR-"+str(i),
             calibrated_utc=iso(NOW-86400),valid_until_utc=iso(NOW+end),input_units="counts",output_units="m/s²",
             method="Synthetic example; no physical calibration",evidence_ref="SYNTHETIC-CERT-"+str(i))
        for i,(id,end) in enumerate(zip(ids,[86400,-100,86400]))])
    return d
def demo_client():return DemoClient(FIX/"quality_demo.json")
