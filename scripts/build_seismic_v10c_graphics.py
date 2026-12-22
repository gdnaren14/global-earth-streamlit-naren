"""Generate demo-only waveform visualizations and a historical provider map."""
import json
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from live_engine.seismic_v10c.groundmotion import *
from live_engine.seismic_v10c.shakemap import parse_grid,sample_grid
from live_engine.seismic_v10c.regional import points_kml,station_motion
from live_engine.seismic_v10a.providers import ROOT
P=ROOT/"data/seismic_v10c";OUT=ROOT/"google_earth/seismic_v10c";OUT.mkdir(exist_ok=True,parents=True)
t,a=synthetic_three_axis();x=a[:,0];f,y=spectrum(t,x);fp,p=psd(t,x,256);c,ia=arias(t,x);d=duration(t,x);rs=response_spectrum(t,x,np.geomspace(.15,4,36));sta,groups=sta_lta(t,x)
plt.rcParams.update({"font.size":11,"text.color":"#18364a","axes.labelcolor":"#18364a","axes.titlecolor":"#18364a","xtick.color":"#345066","ytick.color":"#345066","axes.edgecolor":"#9fb3be"})
fig,axs=plt.subplots(3,2,figsize=(14,12),layout="constrained",facecolor="#f3f7fa")
fig.suptitle("SEISMIC V1.0C | Ground-motion research demonstration",fontsize=21,fontweight="bold")
for ax in axs.flat:
 ax.set_facecolor("white")
 ax.grid(alpha=.22)
 ax.spines[["top","right"]].set_visible(False)
ax=axs[0,0]
for i,k in enumerate(["East","North","Up"]):ax.plot(t,a[:,i],lw=1,label=k)
ax.set(title="Synchronized acceleration",xlabel="Elapsed time (s)",ylabel="Acceleration (m/s²)");ax.legend(frameon=False)
ax=axs[0,1];ax.plot(f,y,color="#117e8b");ax.set(title="Fourier amplitude",xlabel="Frequency (Hz)",ylabel="Peak amplitude (m/s²)",xlim=(0,15))
ax=axs[1,0];ax.semilogy(fp,np.maximum(p,1e-15),color="#3072a3");ax.set(title="Welch power spectral density",xlabel="Frequency (Hz)",ylabel="(m/s²)²/Hz",xlim=(0,20))
ax=axs[1,1];ax.plot(t,sta,color="#3072a3");ax.axhline(3,ls="--",color="#b86b43",label="Trigger 3");ax.axhline(1.5,ls=":",color="#b86b43",label="Release 1.5");ax.legend(frameon=False);ax.set(title="STA/LTA local trigger candidate",xlabel="Elapsed time (s)",ylabel="Energy ratio")
ax=axs[2,0];ax.plot(t,c,color="#117e8b")
for at,l in [(d["start_s"],"5%"),(d["end_s"],"95%")]:ax.axvline(at,color="#b86b43",ls="--",label=l)
ax.legend(frameon=False);ax.set(title=f"Arias intensity and D5–95 = {d['duration_s']:.2f} s",xlabel="Elapsed time (s)",ylabel="Cumulative intensity (m/s)")
ax=axs[2,1];ax.semilogx([r["period_s"] for r in rs],[r["psa_m_s2"] for r in rs],color="#3072a3",label="Pseudo-acceleration");ax.semilogx([r["period_s"] for r in rs],[r["absolute_acc_m_s2"] for r in rs],color="#b86b43",label="Absolute acceleration");ax.legend(frameon=False);ax.set(title="Linear response spectrum • 5% damping",xlabel="Period (s)",ylabel="Spectral acceleration (m/s²)")
fig.text(.5,.006,"SYNTHETIC DATA ONLY — not observed Karnataka earthquake, not an engineering design spectrum.",ha="center",color="#9b5138",fontsize=12,fontweight="bold")
fig.savefig(P/"fixtures/synthetic_dashboard.png",dpi=130,bbox_inches="tight");plt.close(fig)
meta=json.loads((P/"snapshots/historical_shakemap_metadata.json").read_text())
g=parse_grid((P/"snapshots/historical_shakemap_grid.xml.zip").read_bytes())
fig,axs=plt.subplots(1,3,figsize=(15,6),layout="constrained",facecolor="#f3f7fa")
fig.suptitle("Historical USGS ShakeMap | San Juan Bautista, California",fontsize=20,fontweight="bold")
for ax,key in zip(axs,["PGA","PGV","MMI"]):
 lon,lat,v,unit=sample_grid(g,key,60000)
 s=ax.scatter(lon,lat,c=v,s=3,cmap="viridis",marker="s",linewidths=0);fig.colorbar(s,ax=ax,label={"PGA":"% g","PGV":"cm/s","MMI":"Instrumental intensity"}[key],shrink=.78)
 ax.set(title=key,xlabel="Longitude (°)",ylabel="Latitude (°)",aspect="equal");ax.tick_params(labelsize=8)
 lon,lat,v,unit=sample_grid(g,key,2500)
 rows=[{"lon":float(x),"lat":float(y),"value":float(z)} for x,y,z in zip(lon,lat,v)]
 (OUT/("historical_california_"+key.lower()+".kml")).write_bytes(points_kml("Historical California ShakeMap "+key,rows,"value",unit,json.dumps(meta)+"; modeled/observational grid; uniformly subsampled nodes; not Karnataka."))
fig.text(.5,.015,"USGS nc21350824 — historic grid version 8, processed 2017. Published shaking estimates, not site measurements. No Karnataka inference.",ha="center",fontsize=11,color="#9b5138")
fig.savefig(P/"snapshots/historical_shakemap_map.png",dpi=145,bbox_inches="tight");plt.close(fig)
rows=station_motion((P/"fixtures/stations_synthetic.csv").read_text())
(OUT/"synthetic_karnataka_station_peaks.kml").write_bytes(points_kml("SIMULATED regional stations",rows,"pga_m_s2","m/s²","Synthetic illustration; no observed station or actual ground-motion readings."))
