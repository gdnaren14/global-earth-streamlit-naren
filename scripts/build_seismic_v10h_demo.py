"""Regenerate only bundled synthetic fixtures and plots."""
import csv,json
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from live_engine.seismic_v10h.demo import build,FIX,ROOT
from live_engine.seismic_v10h.signal import bandpass,sta_lta,time_frequency
from live_engine.seismic_v10h.model import PICK_COLUMNS
from live_engine.seismic_v10h.catalogue import distance_km
from live_engine.seismic_v10h.exports import event_kml
from live_engine.seismic_v10f.schema import iso
from live_engine.seismic_v10g.exports import metrics_csv

def main():
    d,e=build();p=e["picks"];fit=e["fit"];truth=e["truth"]
    rows=[dict(station_id=r["station_id"],lat=r["lat"],lon=r["lon"],phase=r["phase"],pick_utc=iso(r["pick_epoch"]),uncertainty_s=r["uncertainty_s"]) for r in p]
    (FIX/"synthetic_pick_input.csv").write_text(metrics_csv(rows))
    (FIX/"synthetic_arrival_metrics.csv").write_text(metrics_csv([dict(r,truth_epoch=iso(r["truth_epoch"]),pick_epoch=iso(r["pick_epoch"])) for r in e["arrivals"]]))
    w=d["waveforms"]["SYN-CHIKKAMAGALURU"][0]["packet"];t=np.asarray(w["t"])-w["t"][0]
    q=sta_lta(w);sp=time_frequency(w,128)
    k=ROOT/"google_earth/seismic_v10h";k.mkdir(parents=True,exist_ok=True);(k/"synthetic_research_epicenter.kml").write_bytes(event_kml(e))
    fig=plt.figure(figsize=(12,8),facecolor="#f1f5f7",layout="constrained")
    gs=fig.add_gridspec(2,2)
    ax=fig.add_subplot(gs[0,0])
    ax.plot(t,w["x"],lw=.8,color="#28748c")
    for row in e["arrivals"]:
        if row["station_id"]=="SYN-CHIKKAMAGALURU":ax.axvline(row["pick_epoch"]-w["t"][0],color="#bd7632" if row["phase"]=="S" else "#25638e",ls="--",label=row["phase"]+" candidate")
    ax.set(xlim=(8,22),title="Synthetic Chikkamagaluru waveform",xlabel="Seconds since first sample",ylabel="Acceleration (m/s²)");ax.legend(fontsize=8);ax.grid(alpha=.2)
    ax=fig.add_subplot(gs[0,1]);m=ax.pcolormesh(sp["elapsed_s"],sp["f"],sp["relative_db"],shading="auto",vmin=-75,vmax=0,cmap="viridis")
    fig.colorbar(m,ax=ax,label="Relative dB");ax.set(xlim=(8,24),ylim=(0,20),title="Synthetic time-frequency analysis",xlabel="Seconds since first sample",ylabel="Frequency (Hz)")
    ax=fig.add_subplot(gs[1,0]);ax.plot(t,q["ratio"],lw=.8,color="#a86829")
    ax.axhline(4.,ls="--",color="#c64134",label="On");ax.axhline(1.5,ls="--",color="#27765f",label="Off")
    ax.set(xlim=(8,24),title="STA/LTA candidate detection",xlabel="Seconds since first sample",ylabel="Energy ratio");ax.legend(fontsize=8);ax.grid(alpha=.2)
    ax=fig.add_subplot(gs[1,1])
    for row in p:
        if row["phase"]!="P":continue
        ax.scatter(row["lon"],row["lat"],marker="^",color="#256c83",s=50)
        offset=(-6,-8) if "SAKLESH" in row["station_id"] else (5,5)
        ax.annotate(row["station_id"].replace("SYN-",""),(row["lon"],row["lat"]),xytext=offset,ha="right" if offset[0]<0 else "left",textcoords="offset points",fontsize=7)
    ax.scatter(truth["lon"],truth["lat"],s=130,facecolors="none",edgecolors="#26805d",label="Synthetic source")
    ax.scatter(fit["lon"],fit["lat"],s=85,marker="x",color="#c24537",label="Fitted source")
    ax.set(xlim=(75.52,76.24),ylim=(12.81,13.45),title="Local model — illustrative registry",xlabel="Longitude (°)",ylabel="Latitude (°)");ax.legend(fontsize=8);ax.grid(alpha=.2)
    fig.suptitle("SEISMIC V1.0H  |  Research signal analysis\nSYNTHETIC ONLY • not actual earthquake activity",fontsize=16,fontweight="bold")
    fig.savefig(FIX/"research_dashboard.png",dpi=145);plt.close(fig)
    summary=dict(stations=5,picks=10,historical_separate=1,max_abs_pick_error_s=max(abs(r["error_s"]) for r in e["arrivals"]),fit_rms_s=fit["rms_residual_s"],horizontal_error_m=1000*distance_km(truth["lat"],truth["lon"],fit["lat"],fit["lon"]),sta_lta_demo_candidates=q["total_triggers"])
    (FIX/"synthetic_fit_metrics.json").write_text(json.dumps(summary,indent=2));print(json.dumps(summary,indent=2))
if __name__=="__main__":main()
