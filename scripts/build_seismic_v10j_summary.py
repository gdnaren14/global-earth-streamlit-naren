"""Build static evidence summary graphic and comparison CSV without external data."""
import csv
import sys
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from live_engine.seismic_v10j.evidence import bundled_reports,compare,report_rows

def build(out):
    out=Path(out); out.mkdir(parents=True,exist_ok=True)
    rows=bundled_reports(); c=compare(*rows)
    with (out/"SEISMIC_V1_0J_Report_Comparison.csv").open("w",newline="",encoding="utf-8") as f:
        w=csv.DictWriter(f,fieldnames=list(c));w.writeheader();w.writerow(c)
    fig=plt.figure(figsize=(12,7.2),facecolor="#f3f6fa")
    fig.text(.055,.94,"DAKSHINA KANNADA  |  SEISMIC EVIDENCE REVIEW",fontsize=11,fontweight="bold",color="#32607e")
    fig.text(.055,.877,"Reported M4.0 regional seismic event",fontsize=25,fontweight="bold",color="#112e42")
    fig.text(.055,.825,"22 December 2026 · 07:20:21 IST (user-supplied bulletin)",fontsize=13,color="#49677c")
    fig.text(.055,.757,"Physical source not independently established",fontsize=16,fontweight="bold",color="#a36420",bbox=dict(facecolor="#fff1de",edgecolor="none",boxstyle="round,pad=.55"))
    for x,top,bottom in [(.055,"4.0","Reported magnitude"),(.36,"5 km","Reported depth"),(.65,"Reviewed","Supplied status")]:
        fig.text(x,.657,top,fontsize=26,fontweight="bold",color="#112e42")
        fig.text(x,.618,bottom,fontsize=11,color="#49677c")
    ax=fig.add_axes([.065,.22,.49,.32],facecolor="white")
    ax.scatter([0,12],[1,0],s=110,c=["#137a93","#d19342"],zorder=4)
    ax.set_yticks([0,1],["Media report","User bulletin"])
    ax.set_xlim(-2,14);ax.set_ylim(-.5,1.5);ax.set_xlabel("Seconds relative to user-supplied origin")
    ax.set_title("Two supplied origin-time reports",loc="left",fontsize=13,fontweight="bold")
    ax.grid(axis="x",alpha=.2)
    ax.spines[["top","right","left"]].set_visible(False)
    ax.annotate("12 s difference",xy=(12,0),xytext=(4,.28),arrowprops=dict(arrowstyle="->",color="#9b6b27"),fontsize=11)
    fig.text(.62,.54,"Evidence inventory",fontsize=14,fontweight="bold",color="#112e42")
    for i,(k,v) in enumerate([("User bulletin","Provided"),("Earlier media account","Provided"),("Official event identifier","Not supplied"),("Actual event waveforms","Not supplied"),("Verified physical source","Unestablished")]):
        y=.487-i*.062
        fig.text(.62,y,k,fontsize=10.7,color="#112e42")
        fig.text(.95,y,v,ha="right",fontsize=10.7,color="#137a93" if i<2 else "#a36420")
    fig.text(.055,.071,"Reported location: 12.926° N, 75.550° E · Archive only. No live alert, blast inference or hazard forecast.",fontsize=10.7,color="#49677c")
    fig.savefig(out/"SEISMIC_V1_0J_Evidence_Dashboard.png",dpi=150,bbox_inches="tight",pad_inches=.24)
    plt.close(fig)
if __name__=="__main__":build(sys.argv[1])
