"""Rebuild geographic reference products from actual saved model inputs and track archive."""
from pathlib import Path
import sys,json
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import numpy as np,pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection
from live_engine.coastal_v10e import providers as p,analysis as a,exports as e
D=p.DATA;OUT=ROOT/"google_earth/coastal_v10e";OUT.mkdir(parents=True,exist_ok=True)
def rows(o,months,sites=None):
    r=[]
    for q in o["series"]:
        if sites is not None and q["site"] not in sites:continue
        v=a.seasonal(a.frame(q,"precipitation_sum"),months).iloc[0]
        r.append(dict(site=q["site"],latitude=q["grid"][0],longitude=q["grid"][1],rainfall_mm=v.complete_sum_mm))
    return pd.DataFrame(r)
def build():
    names=[]
    def save(name,data):
        (OUT/name).write_bytes(data);names.append(name)
    o,_=p.read_snapshot("global_rainfall")
    g=rows(o,list(range(1,13)));i=rows(o,[6,7,8,9],p.INDIA)
    save("global_annual_precipitation.kmz",e.points(g,"ERA5 2025 annual precipitation point samples","16 selected points, totals include snowfall water equivalent where present, not spatial mean; "+o["source"],"rainfall_mm","mm"))
    save("india_jjas_precipitation.kmz",e.points(i,"ERA5 India June–September 2025 point precipitation","Six point samples, not IMD gauge totals; "+o["source"],"rainfall_mm","mm"))
    gh,_=p.read_snapshot("ghats_transect");tr=a.transect(gh,[6,7,8,9]);save("western_ghats_transect.kmz",e.points(tr,"ERA5 Western Ghats June–September 2025 transect","Eight selected points; no causal orographic attribution; "+gh["source"],"rainfall_mm","mm"))
    mo,_=p.read_snapshot("regional_moisture");d=a.partial_transport(mo);t=d.time_utc.min();m=d[d.time_utc==t]
    save("partial_moisture_transport.kmz",e.vectors(m,"500–850 hPa partial model moisture transport","Trapezoid estimate from sampled GFS pressure-level fields, not full IVT; valid "+str(t)+"; "+mo["source"]))
    save("total_column_water_vapour.kmz",e.points(m,"Model total-column integrated water vapour",mo["source"]+"; valid "+str(t)+"; not rainfall","tcwv_kg_m2","kg/m²"))
    track=pd.read_csv(D/"archive/ibtracs_NI_2015_2024.csv");track=track[(track.NAME=="FENGAL")&(track.TRACK_TYPE=="main")].dropna(subset=["LAT","LON"]).sort_values("ISO_TIME")
    fw=track.rename(columns={"LAT":"latitude","LON":"longitude","ISO_TIME":"time_utc","NAME":"site"}).copy();fw["sample_index"]=np.arange(len(fw))
    save("fengal_best_track.kmz",e.points(fw,"FENGAL 2024 historical IBTrACS samples","NOAA IBTrACS v4r01 North Indian basin, historical archived track positions only","sample_index","index"))
    rain,_=p.read_snapshot("fengal_rainfall")
    # The cyclone archive covers only 12 days, not full calendar months: use the complete 12-day period sum explicitly.
    rr=[]
    for q in rain["series"]:
        vals=np.asarray(q["values"]["precipitation_sum"],float)
        rr.append(dict(site=q["site"],latitude=q["grid"][0],longitude=q["grid"][1],period_precip_mm=vals.sum() if np.isfinite(vals).all() else np.nan))
    rr=pd.DataFrame(rr);save("fengal_period_precipitation.kmz",e.points(rr,"ERA5 2024-11-23 through 2024-12-04 point precipitation","Same 12-day period as FENGAL case study; not cyclone-attributed rainfall; "+rain["source"],"period_precip_mm","mm"))
    w,_=p.read_snapshot("coastal_weather");s=w["series"][0];d0=a.frame(s,"precipitation")
    d0=d0.assign(site=s["site"],latitude=s["grid"][0],longitude=s["grid"][1])
    save("coastal_rain_model_timeseries.kmz",e.points(d0,"GFS coastal model hourly precipitation samples",w["source"],"precipitation","mm"))
    ma,_=p.read_snapshot("coastal_marine");s=ma["series"][0];d1=a.frame(s,"sea_level_height_msl").assign(site=s["site"],latitude=s["grid"][0],longitude=s["grid"][1])
    save("offshore_sea_level_timeseries.kmz",e.points(d1,"Offshore marine model sea-level samples",ma["source"]+"; relative to model MSL, not a tide gauge","sea_level_height_msl","m"))
    (OUT/"coastal_monsoon_atlas.kml").write_bytes(e.atlas(names,"Independent research overlays. Archive and model times are explicitly recorded; no flood or monsoon warning."))
    # Two informative CPU-rendered panels with actual data values.
    coastline=json.loads((D/"archive/natural_earth_coastlines.geojson").read_text());lines=[]
    for f in coastline["features"]:
        geo=f["geometry"];lines.extend([geo["coordinates"]] if geo["type"]=="LineString" else geo["coordinates"] if geo["type"]=="MultiLineString" else [])
    fig,axs=plt.subplots(1,2,figsize=(14,7),facecolor="#f5f7fa")
    ax=axs[0];ax.set_facecolor("#eef4f8");ax.add_collection(LineCollection(lines,colors="#8094a6",lw=.7));ax.set(xlim=(65,100),ylim=(5,36),xlabel="Longitude (°E)",ylabel="Latitude (°N)",title="India · June–September 2025")
    sc=ax.scatter(i.longitude,i.latitude,c=i.rainfall_mm,s=95,cmap="Blues",edgecolor="#17334d",linewidth=.8)
    for q in i.itertuples():ax.annotate(q.site,(q.longitude,q.latitude),xytext=(-6,5) if q.site=="Mangaluru" else (5,5),ha="right" if q.site=="Mangaluru" else "left",textcoords="offset points",fontsize=9)
    fig.colorbar(sc,ax=ax,shrink=.77,label="ERA5 point precipitation (mm)");ax.grid(alpha=.2)
    ax=axs[1];ax.set_facecolor("#eef4f8");ax.add_collection(LineCollection(lines,colors="#8094a6",lw=.75));ax.set(xlim=(66,86),ylim=(5,24),xlabel="Longitude (°E)",ylabel="Latitude (°N)",title="500–850 hPa moisture transport")
    q=m.dropna(subset=["partial_east_kg_m_s","partial_north_kg_m_s"])
    if len(q):
        ar=ax.quiver(q.longitude,q.latitude,q.partial_east_kg_m_s,q.partial_north_kg_m_s,q.partial_magnitude_kg_m_s,cmap="plasma",angles="uv",scale_units="width",scale=1700);fig.colorbar(ar,ax=ax,shrink=.77,label="kg m⁻¹ s⁻¹")
    ax.grid(alpha=.2)
    fig.suptitle("COASTAL-V1.0E | Monsoon rainfall and atmosphere",fontsize=19,fontweight="bold",x=.05,ha="left",y=.96)
    fig.text(.05,.035,"Model grid points, not gauges or continuous spatial interpolation. Moisture valid UTC: "+str(t)+" • partial layer only; not full-column IVT.",fontsize=9)
    fig.subplots_adjust(left=.07,right=.97,bottom=.12,top=.87,wspace=.28)
    fig.savefig(OUT/"monsoon_moisture_preview.png",dpi=150);plt.close(fig)
    print(json.dumps(dict(kmz=len(names),global_points=len(g),india_points=len(i),transect_points=len(tr),partial_vectors=len(q),fengal_track_rows=len(fw),valid_model_utc=str(t)),indent=2))
if __name__=="__main__":build()
