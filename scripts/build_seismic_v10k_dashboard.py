"""Build a static archive overview with explicit source separation."""
import sys,json,csv
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
import numpy as np
from live_engine.seismic_v10k.catalogue import ROOT,archive,read_latest
from live_engine.seismic_v10k.waveforms import parse_mseed,parse_stationxml,metadata_match
from live_engine.seismic_v10j.evidence import utc,bundled_reports

def build(out):
    out=Path(out);out.mkdir(exist_ok=True,parents=True)
    meta,events=archive();latest=read_latest();r=bundled_reports()[0]
    p=ROOT/"data/seismic_v10d/snapshots"
    trace=parse_mseed((p/"anmo_historical.mseed").read_bytes())[0]
    match=metadata_match([trace],parse_stationxml((p/"anmo_station.xml").read_bytes()))
    with (out/"SEISMIC_V1_0K_Historical_Events.csv").open("w",newline="",encoding="utf-8") as f:
        w=csv.DictWriter(f,fieldnames=list(events[0]));w.writeheader();w.writerows(events)
    fig,axs=plt.subplots(1,2,figsize=(12,6.8),facecolor="#f3f6fa",gridspec_kw={"width_ratios":[.9,1.1]})
    fig.subplots_adjust(left=.075,right=.96,top=.65,bottom=.18,wspace=.29)
    fig.text(.075,.94,"KARNATAKA REGIONAL OBSERVATORY",fontsize=12,fontweight="bold",color="#367081")
    fig.text(.075,.878,"Catalogue coverage and archival waveform",fontsize=23,fontweight="bold",color="#132a3e")
    num=len(latest["events"]) if latest else "Unavailable"
    fig.text(.075,.795,f"{num} recent USGS records",fontsize=20,color="#132a3e",fontweight="bold")
    fig.text(.075,.752,"30-day regional query; not proof of no seismic activity",fontsize=10.5,color="#8c5b27")
    fig.text(.60,.795,f"{len(events)} historical catalogue records",fontsize=20,color="#132a3e",fontweight="bold")
    fig.text(.60,.752,"Inherited 2015–2025 query",fontsize=10.5,color="#526b7a")
    ax=axs[0]
    geo=json.loads((ROOT/"data/seismic_v10d/assets/coastlines.geojson").read_text())
    for f in geo["features"]:
        g=f["geometry"]
        for co in ([g["coordinates"]] if g["type"]=="LineString" else g["coordinates"] if g["type"]=="MultiLineString" else []):
            a=np.array(co);ax.plot(a[:,0],a[:,1],color="#a6afb8",lw=.7)
    ax.scatter([e["lon"] for e in events],[e["lat"] for e in events],color="#087f8c",s=42,label="Historical USGS")
    ax.scatter(r["longitude"],r["latitude"],s=110,c="#ca8d3c",marker="*",label="User-supplied M4.0")
    ax.set(xlim=(72,81),ylim=(8,19),xlabel="Longitude °E",ylabel="Latitude °N",aspect="equal",title="Regional record locations")
    ax.legend(fontsize=8,loc="lower right");ax.grid(alpha=.18)
    ax=axs[1];t=np.arange(len(trace.data))/trace.stats.sampling_rate
    ax.plot(t,trace.data,color="#126c84",lw=.72)
    ax.set(xlabel="Seconds since trace start",ylabel="Raw sample values",title="ANMO archival recording | 1 Jan 2025")
    ax.grid(alpha=.2)
    ax.text(.02,.96,f"{len(trace.data):,} samples · 40 Hz\nNot a Karnataka event waveform",transform=ax.transAxes,va="top",fontsize=10,color="#132a3e",bbox=dict(facecolor="white",alpha=.9,edgecolor="none"))
    fig.text(.075,.09,"Separate sources: the reported M4.0 case is not independently classified or associated with any USGS record.",fontsize=10.5,color="#526b7a")
    fig.text(.075,.055,"Recent retrieval UTC: "+(latest["retrieved_utc"] if latest else "not available"),fontsize=9.5,color="#526b7a")
    fig.savefig(out/"SEISMIC_V1_0K_Observatory_Dashboard.png",dpi=150)
    plt.close(fig)
if __name__=="__main__":build(sys.argv[1])
