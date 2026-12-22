from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np,pandas as pd
from live_engine.seismic_v10e.stream import DATA,load_snapshot
from live_engine.seismic_v10e.analysis import time_frequency,calibrate,paired_csv,correlation
from live_engine.seismic_v10d.sources import DATA as D,archive
from live_engine.seismic_v10d.ui import map_points
from live_engine.seismic_v10d.cartography import draw_coastlines
from live_engine.seismic_v10a.core import TOWNS
p=DATA/"fixtures";s=D/"snapshots"
d=load_snapshot(p/"anmo_replay.json");t=np.asarray(d["t"]);x=np.asarray(d["x"]);f,ts,z=time_frequency(d,256)
r=calibrate((s/"anmo_historical.mseed").read_bytes(),(s/"anmo_station.xml").read_bytes())
plt.rcParams.update({"font.family":"DejaVu Sans","axes.spines.top":False,"axes.spines.right":False,"axes.titlecolor":"#16344e","axes.labelcolor":"#31495d","text.color":"#16344e"})
fig,ax=plt.subplots(3,1,figsize=(10.8,9.5),layout="constrained")
fig.suptitle("Seismic streaming & instrument-response research",fontsize=19,weight="bold")
ax[0].set_title("Historical IU.ANMO.00.BHZ • New Mexico, USA • 1 January 2025",loc="left",fontsize=11)
ax[0].plot(t-t[0],x,c="#217c91",lw=.9);ax[0].set(ylabel="Digital counts",xlabel="Elapsed time (s)")
m=ax[1].pcolormesh(ts,f,10*np.log10(np.maximum(z,1e-20)),shading="auto",cmap="magma")
fig.colorbar(m,ax=ax[1],label="dB re 1 count²/Hz");ax[1].set(ylabel="Frequency (Hz)",xlabel="Elapsed time (s)",title="Spectrogram • Hann window, 50% overlap")
ax[2].plot(r["t"],r["x"]*1e6,c="#1e6b54",lw=.8);ax[2].set(ylabel="Velocity (µm/s)",xlabel="Elapsed time (s)",title="Response removal: 0.02 / 0.05 / 10 / 15 Hz · 60 dB water level")
for a in (ax[0],ax[2]):a.grid(alpha=.2)
fig.supxlabel("4,800 historical samples • 9 MiniSEED records • simulated receipt times • NOT live Karnataka measurements",fontsize=9)
fig.savefig(p/"streaming_waveform_dashboard.png",dpi=165);plt.close(fig)
t,g,x=paired_csv((p/"gnss_seismic_synthetic.csv").read_bytes());c=correlation(g,x,8);reg=[q for q in archive("stations_regional")["stations"] if q["kind"]=="provider metadata"]
fig,ax=plt.subplots(1,2,figsize=(12,5.6),layout="constrained")
fig.suptitle("Regional metadata and paired-signal correlation",fontsize=18,weight="bold")
draw_coastlines(ax[0]);ax[0].set(xlim=(72,81),ylim=(8,19),xlabel="Longitude (°)",ylabel="Latitude (°)",title="EarthScope regional station metadata")
for sr in reg:
 ax[0].scatter(sr["lon"],sr["lat"],marker="v",color="#276c99",s=55)
 ax[0].annotate(sr["network"]+"."+sr["station"],(sr["lon"],sr["lat"]),xytext=(4,5),textcoords="offset points",fontsize=9)
for n,(y,x) in TOWNS.items():ax[0].scatter(x,y,marker="^",s=40,color="#17806e")
ax[0].annotate("Chikkamagaluru\nHassan\nSakleshpur",(75.85,13.12),xytext=(76.55,14.1),arrowprops=dict(arrowstyle="-",color="#17806e"),fontsize=9)
ax[1].plot([u["lag_bins"] for u in c],[u["pearson_r"] for u in c],"o-",c="#8e631f")
ax[1].set(xlabel="GNSS lag relative to seismic metric (1-minute bins)",ylabel="Pearson r",ylim=(-1.05,1.05),title="Synthetic correlation example")
ax[1].axhline(0,color="#88989f",lw=.7)
for a in ax:a.grid(alpha=.18)
fig.supxlabel("Station coordinates do not establish active telemetry. GNSS series is synthetic. Correlation is not causation or prediction.",fontsize=9)
fig.savefig(p/"regional_instrument_dashboard.png",dpi=165);plt.close(fig)
pd.DataFrame({"elapsed_s":r["t"],"velocity_m_s":r["x"]}).to_csv(p/"anmo_historical_response_corrected.csv",index=False)
