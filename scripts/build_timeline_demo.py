"""Separate mathematical demos and a single genuine archived NOAA snapshot."""
from datetime import datetime,timedelta,timezone
from pathlib import Path
import hashlib
import numpy as np
from live_engine._core.grid import Snapshot,target_axes,FIELDS,iso,utc_now
from live_engine.vector_field import merge_components
from live_engine.timeline_archive import write_series,load_series
from live_engine.timeline_exporter import write,payload_bytes
from live_engine.marine_live import demo_fields
from live_engine.data_validator import validate_store
from live_engine._core.store import atomic_bytes
ROOT=Path(__file__).resolve().parents[1]
def weather_frames():
    x,y=target_axes(5);lon,lat=np.meshgrid(np.deg2rad(x),np.deg2rad(y));t=datetime(2000,1,1,tzinfo=timezone.utc);out=[]
    for h in (0,6,12,24,30,36):
        p=lon-h/18; mask=np.cos(p)*np.cos(lat)>0.75
        vals={"u10":8*np.cos(lat)*np.cos(p),"v10":5*np.sin(p+lat),"temperature":28-45*np.abs(np.sin(lat))+5*np.sin(p),"wave":np.where(np.sin(lon*2+lat)<0,np.nan,2+np.sin(p)**2),"rainfall":np.where(mask,3+np.sin(p),0),"clouds":50+45*np.cos(p)*np.cos(lat),"pressure":1010+20*np.sin(p+lat)}
        meta={"kind":"synthetic","source":"Mathematical atmosphere playback fixture","product":"Synthetic timeline regression","run_time":iso(t),"valid_time":iso(t+timedelta(hours=h)),"retrieved_at":utc_now(),"raw_sha256":hashlib.sha256(f"synthetic timeline {h}".encode()).hexdigest(),"grid_resolution_deg":5,"resampling":"direct analytic grid"}
        fs={k:Snapshot(k,x,y,v.astype(np.float32),{**meta,"units":FIELDS[k][0]}).validate() for k,v in vals.items()}
        fs["wind"]=merge_components(fs["u10"],fs["v10"],"wind");out.append(fs)
    return out
def ocean_frames():
    baseline=demo_fields(5);out=[];t=datetime(2000,1,2,12,tzinfo=timezone.utc)
    for day in range(5):
        valid=iso(t+timedelta(days=day));batch=hashlib.sha256(("synthetic_daily_"+valid).encode()).hexdigest();fs={}
        for k,s in baseline.items():
            if k=="ocean_speed":continue
            a=s.values.copy()
            if k in ("ocean_u","ocean_v"):a=a*(1+0.15*np.sin(day))
            elif k=="ocean_sst" or k.startswith("ocean_thetao"):a=a+0.5*np.sin(day)
            elif k=="ocean_ice":a=np.clip(a+2*np.sin(day),0,100)
            fs[k]=Snapshot(k,s.lon,s.lat,a,{**s.meta,"valid_time":valid,"provider_day":valid[:10],"marine_batch_id":batch,"source":"Mathematical daily ocean timeline fixture"}).validate()
        fs["ocean_speed"]=merge_components(fs["ocean_u"],fs["ocean_v"],"ocean_speed");fs["ocean_speed"].meta["native_variable"]="hypot(uo,vo)"
        out.append(fs)
    return out
def serve_example(root,idx,frames,key,label,demo):
    folder=ROOT/"frontend"/"timeline_examples"/label;folder.mkdir(parents=True,exist_ok=True)
    # Relative imports from nested example viewer
    html=(ROOT/"frontend/timeline.html").read_text()
    for f in ("timeline.css","projection.js","scalar_overlay.js","wind_particles.js","ocean_particles.js","timeline.js"):
        html=html.replace('"'+f+'"','"../../'+f+'"')
    (folder/"index.html").write_text(html)
    atomic_bytes(folder/"data.json",payload_bytes(idx,frames,key))
    target=ROOT/"google_earth"/"timeline_examples"/label
    # KMZ archive only, no duplicate JSON in Google Earth directory.
    from live_engine.timeline_exporter import kmz
    atomic_bytes(target/(("demo_" if demo else "")+key+"_timeline.kmz"),kmz(idx,frames,key,demo))
if __name__=="__main__":
    specs=[("synthetic_forecast",weather_frames(),"forecast",6,"synthetic",("wind","temperature","wave")),("synthetic_ocean",ocean_frames(),"ocean_daily",24,"synthetic",("ocean_speed","ocean_sst","ocean_ice")),("archived_noaa_single",[validate_store(ROOT/"data/historical/20261214_00Z")],"history",6,"model",("wind",))]
    raw=ROOT/"fixtures/noaa_timeline/2026121400_006_atmos.grib2"
    if raw.exists():
        from live_engine._core.noaa import object_url
        from live_engine._core.decode import decode_grib
        f=decode_grib(raw,"atmos",1,object_url("2026121400",6,"atmos"),"2026-12-14T00:00:00Z","2026-12-14T06:00:00Z")
        base=specs[-1][1][0]
        specs.append(("noaa_atmos_forecast_2026121400",[{k:base[k] for k in f},f],"forecast",6,"model",("wind","temperature")))
    for name,frames,mode,cadence,kind,keys in specs:
        root=ROOT/("data/demo/timeline" if kind=="synthetic" else "data/timeline")/name
        write_series(root,frames,mode,cadence,kind)
        idx,fields=load_series(root)
        for key in keys:serve_example(root,idx,fields,key,("noaa_atmos_forecast" if name=="noaa_atmos_forecast_2026121400" else name)+"_"+key,kind=="synthetic")
        print(name,len(fields),"validated",flush=True)
