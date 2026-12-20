"""Generate a non-geographic ScreenOverlay KMZ from validated OMNI2 archive data."""
import sys,argparse,zipfile,io
from pathlib import Path
from datetime import date,datetime
from xml.etree import ElementTree as ET
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from live_engine.nasa_omni_loader import ROOT,ARCHIVE,read
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
NS="http://www.opengis.net/kml/2.2"
ET.register_namespace("",NS)
def elem(parent,tag,value=None,**attrs):
    e=ET.SubElement(parent,f"{{{NS}}}{tag}",attrs)
    if value is not None:e.text=str(value)
    return e
def render(rows,meta,start,end):
    if start>end or start.year!=meta["year"] or end.year!=meta["year"]:raise ValueError("Choose a same-year date interval")
    rr=[r for r in rows if start.isoformat()<=r["timestamp"][:10]<=end.isoformat()]
    if not rr:raise ValueError("No slots in interval")
    series=[("speed_kms","Solar wind speed","km/s"),("proton_density_cm3","Proton density","cm⁻³"),
            ("bz_gsm_nt","IMF Bz (GSM)","nT"),("pressure_npa","Flow pressure","nPa"),
            ("kp","Kp (3-hour index)","index"),("dst_nt","Dst (may be provisional)","nT")]
    if not any(r[k] is not None for r in rr for k,_,_ in series):raise ValueError("No valid plotted data")
    fig,axs=plt.subplots(3,2,figsize=(12,8),layout="constrained",sharex=True)
    times=[datetime.fromisoformat(r["timestamp"].replace("Z","+00:00")) for r in rr]
    for ax,(k,label,unit) in zip(axs.flat,series):
        xs=[t for t,r in zip(times,rr) if r[k] is not None];ys=[r[k] for r in rr if r[k] is not None]
        ax.scatter(xs,ys,s=13,color="#1583a1",alpha=.85)
        ax.set_title(label,loc="left",fontweight="bold",fontsize=10)
        ax.set_ylabel(unit);ax.grid(alpha=.18)
        if k=="bz_gsm_nt":ax.axhline(0,color="gray",linewidth=.8,linestyle="--")
        if not xs:ax.text(.5,.5,"No published values",transform=ax.transAxes,ha="center")
        ax.xaxis.set_major_locator(mdates.AutoDateLocator(minticks=3,maxticks=5))
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %d"))
    fig.suptitle(f"NASA SPDF OMNI2 · Near-Earth space weather\n{start} — {end} UTC | Hourly archive · Screen-only charts (not a geographic map)",weight="bold")
    buf=io.BytesIO();fig.savefig(buf,format="png",dpi=130,facecolor="white");plt.close(fig)
    return buf.getvalue()
def export(path,rows,meta,start,end,png_path=None):
    png=render(rows,meta,start,end)
    root=ET.Element(f"{{{NS}}}kml");doc=elem(root,"Document")
    elem(doc,"name",f"NASA OMNI2 archive {start} — {end} UTC")
    elem(doc,"description","Historical near-Earth measurements, not a ground map. "+meta["source_url"]+" SHA-256 "+meta["raw_sha256"])
    so=elem(doc,"ScreenOverlay");elem(so,"name","Solar wind, IMF and geomagnetic observations")
    elem(elem(so,"Icon"),"href","omni_charts.png")
    elem(so,"overlayXY",x="0.02",y="0.98",xunits="fraction",yunits="fraction")
    elem(so,"screenXY",x="0.02",y="0.98",xunits="fraction",yunits="fraction")
    elem(so,"size",x="0.73",y="0",xunits="fraction",yunits="fraction")
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(path,"w",zipfile.ZIP_DEFLATED) as z:
        z.writestr("doc.kml",ET.tostring(root,encoding="utf-8",xml_declaration=True));z.writestr("omni_charts.png",png)
    if png_path:Path(png_path).write_bytes(png)
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--archive",type=Path,required=True);p.add_argument("--start",type=date.fromisoformat,required=True)
    p.add_argument("--end",type=date.fromisoformat,required=True);p.add_argument("--output",type=Path,required=True)
    p.add_argument("--png",type=Path);a=p.parse_args()
    rows,meta=read(a.archive);export(a.output,rows,meta,a.start,a.end,a.png)
    print(a.output)
if __name__=="__main__":main()
