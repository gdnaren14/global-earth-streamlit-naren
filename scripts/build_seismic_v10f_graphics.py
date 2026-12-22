import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np,pandas as pd,sqlite3,tempfile
from pathlib import Path
from live_engine.seismic_v10f.demo import DemoClient,FIX,make_demo
from live_engine.seismic_v10f.processing import synchronize
from live_engine.seismic_v10d.cartography import draw_coastlines
d=DemoClient();rows=d.stations()["stations"];stats=d.stats()
a=d.latest("DEMO-HASSAN")["packet"];b=d.latest("DEMO-SAKLESHPUR")["packet"];q=synchronize(a,b)
fig,ax=plt.subplots(2,2,figsize=(12.6,8),layout="constrained")
plt.rcParams.update({"font.family":"DejaVu Sans"})
fig.suptitle("Remote seismic telemetry gateway • demonstration",fontsize=20,weight="bold",color="#16344e")
draw_coastlines(ax[0,0]);ax[0,0].set(xlim=(75.25,76.75),ylim=(12.4,13.65),xlabel="Longitude (°)",ylabel="Latitude (°)",title="Illustrative regional station positions")
for r in rows:
 if not r["station_id"].startswith("DEMO"):continue
 ax[0,0].scatter(r["lon"],r["lat"],marker="^",s=60,c="#147b91")
 off=(5,8) if "HASSAN" in r["station_id"] else (5,-15)
 ax[0,0].annotate(r["station_id"],(r["lon"],r["lat"]),xytext=off,textcoords="offset points",fontsize=9)
ax[0,1].plot(q["t"]-q["t"][0],q["a"],label="Hassan demo",c="#19788b",lw=.9);ax[0,1].plot(q["t"]-q["t"][0],q["b"],label="Sakleshpur demo",c="#af7a29",lw=.9)
ax[0,1].legend(fontsize=9);ax[0,1].set(xlabel="Elapsed (s)",ylabel="Synthetic m/s²",title="800 synchronized synthetic samples")
p=d.latest("ANMO-REPLAY")["packet"];t=np.asarray(p["t"]);ax[1,0].plot(t-t[0],p["x"],color="#315b86",lw=.8);ax[1,0].set(xlabel="Elapsed (s)",ylabel="Digital counts",title="Historical IU.ANMO (New Mexico, USA)")
labels=["ANMO\nreplay","Hassan\ndemo","Sakleshpur\ndemo"];x=np.arange(3)
ax[1,1].bar(x-.2,[r["heartbeat_age_s"] for r in rows],.2,label="Heartbeat receipt age",color="#619aa7")
ax[1,1].bar(x,[r["receipt_age_s"] for r in rows],.2,label="Last packet receipt age",color="#8f9e69")
ax[1,1].bar(x+.2,[r["sample_age_s"] for r in rows],.2,label="Latest sample age",color="#c39352")
ax[1,1].set(xticks=x,xticklabels=labels,ylabel="Seconds at simulated as-of time",title="Receipt and sample ages are distinct");ax[1,1].legend(fontsize=8)
for v in ax.flat:v.grid(alpha=.17);v.spines[["top","right"]].set_visible(False)
fig.supxlabel("Only historical and synthetic data • 3 demo registrations • 5 stored snapshots • receipt and heartbeat times simulated",fontsize=10)
fig.savefig(FIX/"gateway_dashboard.png",dpi=170);plt.close(fig)
pd.DataFrame([{k:r[k] for k in ("station_id","source_kind","location_basis","archive_count","sample_age_s","receipt_age_s","heartbeat_age_s")} for r in rows]).to_csv(FIX/"demo_station_metrics.csv",index=False)
# Standalone inspection database: no reusable credentials, every registration disabled.
with tempfile.TemporaryDirectory() as t:
 p=Path(t);db=p/"demo.sqlite";make_demo(db,p/"unused")
 with sqlite3.connect(db) as c:
  c.execute("UPDATE stations SET enabled=0,token_hash='DISABLED-DEMO-NO-CREDENTIAL'");c.commit()
  dest=FIX/"demo_archive.sqlite"
  if dest.exists():dest.unlink()
  with sqlite3.connect(dest) as out:c.backup(out)
 with sqlite3.connect(dest) as c:
  assert c.execute("PRAGMA integrity_check").fetchone()[0]=="ok"
  assert c.execute("SELECT count(*) FROM packets").fetchone()[0]==5
  assert c.execute("SELECT sum(enabled) FROM stations").fetchone()[0]==0
print("Generated demonstration graphics, metrics and disabled inspection database.")
