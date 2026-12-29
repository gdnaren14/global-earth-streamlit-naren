"""Reproduce historical snapshots from public source files; this is a bounded, opt-in multi-download job."""
import argparse,hashlib
from pathlib import Path
import numpy as np,pandas as pd
from live_engine.coastal_v10f import providers as p,analysis as a
YEARS=(2023,2024,2025)
FENGAL=("2024-11-24","2024-11-26","2024-11-28","2024-11-30","2024-12-02")
def get(url,download=p.download):
    raw=download(url)
    return raw,dict(url=url,sha256=hashlib.sha256(raw).hexdigest())
def historical(download=p.download):
    s=[];r=[];sm=[];rm=[]
    for y in YEARS:
        for m in range(1,13):
            b,meta=get(p.ersst_url(y,m),download)
            rows=p.parse_ersst(b,y,m)
            if len(rows)!=len(p.PAIR_POINTS):raise ValueError("Incomplete SST month")
            s.extend(rows);sm.append(meta)
        b,meta=get(p.rain_url(y),download);obj=p.parse_points(b,year=y)
        r.extend(obj["rows"]);rm.append(meta)
    if len(s)!=72 or len(a.monthly_rain(r))!=72:raise ValueError("Incomplete 2023–2025 history; no replacements saved")
    return {"ersst_history":p.wrap(p.ERSST,"NOAA NCEI ERSSTv5 monthly 2° analyzed SST at two offshore grid centers",s,files=sm),
            "rain_history":p.wrap(p.ERA,"ERA5 daily precipitation reanalysis at two land/coastal grid points",r,files=rm)}
def fengal(track_file,download=p.download):
    track=pd.read_csv(track_file).sort_values("ISO_TIME")
    if not (track.NAME.eq("FENGAL")&track.TRACK_TYPE.eq("main")).all():raise ValueError("Expected FENGAL main-track subset")
    t=pd.to_datetime(track.ISO_TIME,utc=True);rows=[];meta=[];miss=[]
    for day in FENGAL:
        b,m=get(p.oisst_url(day),download);meta.append(m);lat,lon,v=p.read_sst(b,day)
        dt=abs(t-pd.Timestamp(day+"T12:00:00Z"));i=dt.idxmin();r=track.loc[i]
        if dt.loc[i]>pd.Timedelta(hours=6) or not str(r.ISO_TIME).startswith(day):miss.append(dict(date=day,reason="no nearby-in-time track fix"));continue
        yi=np.where(abs(lat-r.LAT)<=1.5)[0];xi=np.where(abs(lon-r.LON)<=1.5)[0]
        y,x=np.meshgrid(lat[yi],lon[xi],indexing="ij");vv=v[np.ix_(yi,xi)]
        dist=a.distance_km(y,x,r.LAT,r.LON);mask=np.isfinite(vv)&(dist<=75)
        if not mask.any():miss.append(dict(date=day,reason="no valid nearby ocean SST"));continue
        n=np.argmin(np.where(mask,dist,np.inf));i,j=np.unravel_index(n,dist.shape)
        rows.append(dict(time=day,track_time=str(r.ISO_TIME).replace(" ","T")+"Z",site="FENGAL",track_lat=float(r.LAT),track_lon=float(r.LON),lat=float(y[i,j]),lon=float(x[i,j]),distance_km=round(float(dist[i,j]),2),sst_C=round(float(vv[i,j]),3)))
    return p.wrap(p.OISST,"Historical NOAA OISST v2.1 nearest native wet cells to IBTrACS FENGAL main-track sample; not intensity attribution",rows,files=meta,unmatched=miss,track_source="NOAA IBTrACS v4r01 North Indian Ocean 2015–2024 subset bundled in COASTAL-V1.0E",track_sha256=hashlib.sha256(Path(track_file).read_bytes()).hexdigest())
def main():
    ap=argparse.ArgumentParser();ap.add_argument("--dataset",choices=["history","fengal","all"],default="all");args=ap.parse_args()
    data={}
    if args.dataset in ("history","all"):data.update(historical())
    if args.dataset in ("fengal","all"):data["fengal_sst"]=fengal(p.DATA/"archive/fengal_track.csv")
    for name,payload in data.items():p.save(name,payload,p.DATA/"latest");print(name,len(payload["rows"]))
if __name__=="__main__":main()
