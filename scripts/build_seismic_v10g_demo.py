"""Build deterministic diagnostics, sanitized demo archive, KML and graphics."""
import json,tempfile,csv
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from live_engine.seismic_v10g.demo import build,FIX,ROOT,NOW
from live_engine.seismic_v10g.quality import continuity,receipt_order,health,waveform_spectrum
from live_engine.seismic_v10g.evidence import clock_rows,calibration_rows
from live_engine.seismic_v10g.archive import backup,audit
from live_engine.seismic_v10g.exports import quality_kml,metrics_csv
from live_engine.seismic_v10f.store import Store
from live_engine.seismic_v10d.cartography import draw_coastlines

def main():
    d=build();out=FIX/"quality_demo.sqlite"
    with tempfile.TemporaryDirectory() as tmp:
        s=Store(Path(tmp)/"demo.sqlite")
        for r in d["stations"]:
            reg={k:r[k] for k in ("station_id","label","lat","lon","stream_id","source_kind","location_basis","publish_kml")}
            id=r["station_id"];_,tok=s.register(reg,now=r["registered"])
            for w in reversed(d["waveforms"][id]):s.ingest(id,tok,w["packet"],now=w["summary"]["received"])
            s.heartbeat(id,tok,now=r["heartbeat_received"])
            s.disable(id)
        with s.db(True) as c:c.execute("UPDATE stations SET token_hash=?",("0"*64,))
        # Replace only generated fixture on explicit rebuild; no external DB path.
        out.unlink(missing_ok=True);backup(s.path,out)
    quality=[]
    for r in d["stations"]:
        windows=[w["packet"] for w in d["waveforms"][r["station_id"]]]
        c=continuity(windows)
        ro=receipt_order([w["summary"] for w in d["waveforms"][r["station_id"]]])
        quality.append(dict(station_id=r["station_id"],source_kind=r["source_kind"],windows=c["windows"],unique_samples=c["unique_samples"],overlap_samples=c["overlap_samples"],missing_samples=c["missing_samples"],conflict_ticks=c["conflict_ticks"],coverage_pct=round(c["coverage_pct"],4),out_of_order_windows=sum(q["archive_out_of_order"] is True for q in ro),heartbeat_status=health(r)["heartbeat_status"]))
    (FIX/"quality_metrics.csv").write_text(metrics_csv(quality))
    k=ROOT/"google_earth/seismic_v10g";k.mkdir(exist_ok=True,parents=True)
    (k/"regional_station_quality.kml").write_bytes(quality_kml(d["stations"],NOW))
    # Diagnostic engineering plot (not predicted event map).
    fig,axs=plt.subplots(2,2,figsize=(12,8),layout="constrained",facecolor="#f3f6f8")
    fig.suptitle("SEISMIC V1.0G  |  Instrument quality diagnostics\nHistorical ANMO + synthetic Karnataka-area demonstration • NOT live seismic activity",fontsize=16,fontweight="bold")
    ax=axs[0,0];draw_coastlines(ax);ax.set(xlim=(74.6,76.5),ylim=(12.55,13.65),title="Illustrative town-centre registry",xlabel="Longitude (°)",ylabel="Latitude (°)")
    for r in d["stations"]:
        if r["station_id"].startswith("DEMO-"):
            ax.scatter(r["lon"],r["lat"],s=80,color="#14647a",marker="^")
            ax.annotate(r["station_id"].replace("DEMO-",""),(r["lon"],r["lat"]),xytext=(-6,-8) if "SAKLESHPUR" in r["station_id"] else (6,6),ha="right" if "SAKLESHPUR" in r["station_id"] else "left",textcoords="offset points",fontsize=8)
    ax.grid(alpha=.2)
    ax=axs[0,1];waves=d["waveforms"]["DEMO-CHIKKAMAGALURU"];origin=min(w["packet"]["t"][0] for w in waves)
    for i,w in enumerate(reversed(waves)):
        p=w["packet"];t=np.array(p["t"])-origin;x=np.array(p["x"])
        for j,ix in enumerate(np.split(np.arange(len(t)),np.flatnonzero(np.diff(t)*p["rate_hz"]>1.005)+1)):
            ax.plot(t[ix],x[ix],lw=.8,color=["#276ca2","#b57227","#2a8a70"][i],label=f"Archive window {i+1}" if j==0 else None)
    for g in continuity([w["packet"] for w in waves])["gaps"]:
        ax.axvspan(g["start_utc_epoch"]-origin,g["end_utc_epoch"]-origin+1/40,alpha=.24,color="#c74752",label="Missing samples")
    ax.set(title="Synthetic waveform — overlapping windows and gap",xlabel="Elapsed from first sample (s)",ylabel="Acceleration (m/s²)");ax.legend(fontsize=8);ax.grid(alpha=.2)
    ax=axs[1,0];names=[q["station_id"].replace("DEMO-","") for q in quality];ys=np.arange(len(names))
    ax.barh(ys,[q["unique_samples"] for q in quality],label="Unique sample ticks",color="#327c8a")
    ax.barh(ys,[q["missing_samples"] for q in quality],left=[q["unique_samples"] for q in quality],label="Missing ticks",color="#d98c31")
    ax.set(yticks=ys,yticklabels=names,title="Selected archive sample coverage",xlabel="Sample ticks (different station intervals)");ax.legend(fontsize=8)
    ax=axs[1,1];p=waves[0]["packet"];sp=waveform_spectrum(p);ax.semilogy(sp["frequency_hz"],np.maximum(sp["psd"],1e-24),color="#14647a")
    ax.set(title="Synthetic waveform spectrum (not certified noise)",xlabel="Frequency (Hz)",ylabel="(m/s²)²/Hz");ax.grid(alpha=.2)
    fig.savefig(FIX/"quality_dashboard.png",dpi=145);plt.close(fig)
    print(json.dumps(dict(stats=d["stats"],quality=quality,archive=audit(out)),indent=2))
if __name__=="__main__":main()
