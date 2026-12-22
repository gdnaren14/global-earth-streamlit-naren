from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from live_engine.seismic_v10b.motion import demo,derive_velocity,pga,pgv,gnss
from live_engine.seismic_v10a.providers import ROOT
t,a=demo();v=derive_velocity(t,a);p=pga(t,a);q=pgv(t,v)
d=gnss((ROOT/"data/seismic_v10b/fixtures/gnss_synthetic.csv").read_text())
fig,axs=plt.subplots(3,1,figsize=(13,10),layout="constrained",facecolor="#102330")
for ax in axs:
 ax.set_facecolor("#152e40");ax.tick_params(colors="#d8e7ef");ax.xaxis.label.set_color("#d8e7ef");ax.yaxis.label.set_color("#d8e7ef");ax.grid(alpha=.2,color="#bcc9d5")
 for sp in ax.spines.values():sp.set_color("#55728b")
fig.suptitle("SEISMIC V1.0B • Synthetic signal and displacement demonstration",color="white",fontsize=20,fontweight="bold")
axs[0].plot(t,a,color="#56d9cb",lw=.9)
for line,name,col in [(7,"P pick","#ffcc88"),(13,"S pick","#ff8b80")]:
 axs[0].axvline(line,color=col,ls="--");axs[0].annotate(name,(line+.25,.05),color=col)
axs[0].set_title(f"Simulated acceleration | PGA {p['pga_m_s2']:.5f} m/s²",color="white",loc="left");axs[0].set(xlabel="Elapsed time (s)",ylabel="Acceleration (m/s²)")
axs[1].plot(t,v,color="#92c5ff",lw=1)
axs[1].set_title(f"Experimental derived velocity | PGV {q['pgv_cm_s']:.3f} cm/s",color="white",loc="left");axs[1].set(xlabel="Elapsed time (s)",ylabel="Velocity (m/s)")
for i,(name,col) in enumerate(zip(["East","North","Up"],["#72e0b5","#ffb080","#b8a7fa"])):
 axs[2].plot(d["days"],d["positions"][:,i],marker="o",label=name,color=col)
axs[2].legend(facecolor="#243e50",labelcolor="white");axs[2].set_title("Simulated ENU position offsets — not observed station motion",color="white",loc="left");axs[2].set(xlabel="Elapsed days",ylabel="Offset (mm)")
out=ROOT/"data/seismic_v10b/fixtures/synthetic_dashboard.png"
fig.savefig(out,dpi=135,facecolor=fig.get_facecolor());plt.close(fig)
