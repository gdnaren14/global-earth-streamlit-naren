"""Reproducible synthetic fixtures and independently labelled real NOAA archived rate."""
from pathlib import Path
import json,hashlib,shutil
import xarray as xr
import numpy as np
from live_engine import hydro_catalog as H,hydro_import as I,hydro_science as S,hydro_basin as B,hydro_export as E,hydro_noaa as N
from live_engine._core.grid import Snapshot,target_axes,sha256,utc_now
from live_engine._core.store import atomic_bytes
ROOT=Path(__file__).resolve().parents[1]
FIX=ROOT/"fixtures/hydro"
def create(path,variables,stamp,mask):
    x=np.arange(2.5,360,5.0);y=np.arange(87.5,-90,-5.0)
    xx,yy=np.meshgrid(np.deg2rad(x),np.deg2rad(y))
    ds=xr.Dataset(coords={"time":("time",[np.datetime64(stamp.replace("Z",""))]),"longitude":("longitude",x,{"units":"degrees_east"}),"latitude":("latitude",y,{"units":"degrees_north"})},attrs={"synthetic_fixture":"mathematical regression; NOT provider data"})
    for k,(unit,func) in variables.items():
        a=np.asarray(func(xx,yy),dtype=np.float32)
        if mask:a=np.where(np.cos(xx*2)*np.cos(yy)>.4,np.nan,a)
        ds[k]=(("time","latitude","longitude"),a[None],{"units":unit})
    ds.to_netcdf(path,engine="netcdf4")
def build():
    FIX.mkdir(parents=True,exist_ok=True);p=FIX/"era5_land_synthetic.nc"
    period=("2000-01-01T00:00:00Z","2000-01-02T00:00:00Z")
    create(p,{"tp":("m",lambda x,y:.02*(1+np.sin(x))**2*np.cos(y)**2),"swvl1":("m3 m-3",lambda x,y:.22+.15*np.sin(x)*np.cos(y)),"sro":("m",lambda x,y:.003*(1+np.sin(x))**2),"snowc":("%",lambda x,y:np.clip((abs(y)-.7)*120,0,100)),"sd":("m of water equivalent",lambda x,y:np.maximum(0,(abs(y)-.7)*.2)),"e":("m of water equivalent",lambda x,y:-.003*np.cos(y)*np.sin(x))},period[1],True)
    fs=I.read_netcdf(p,"era5_land",list(H.SOURCES["era5_land"][3]),*period,kind="synthetic",resolution=5)
    p=FIX/"glofas_synthetic.nc";create(p,{"dis24":("m3 s-1",lambda x,y:2000*(1+np.sin(x*3)*np.cos(y))**2)},period[1],True)
    fs.update(I.read_netcdf(p,"glofas",["hydro_discharge"],*period,kind="synthetic",resolution=5))
    p=FIX/"flood_fraction_synthetic.nc";create(p,{"flood_fraction":("1",lambda x,y:np.clip((np.cos(x*3)*np.cos(y)-.75)*2,0,1))},period[1],True)
    fs.update(I.read_netcdf(p,"gfm",["hydro_flood_fraction"],*period,kind="synthetic",resolution=5,product_id="synthetic test fixture",source_url="https://global-flood.emergency.copernicus.eu/",processing="Artificial coverage mask and flood pattern, for regression only",quality_mask_note="Artificial mask; missing not dry"))
    p=FIX/"groundwater_synthetic.nc";month=("2000-01-01T00:00:00Z","2000-02-01T00:00:00Z");create(p,{"groundwater_storage_anomaly":("mm",lambda x,y:100*np.sin(x)*np.cos(y))},month[1],True)
    fs.update(I.read_netcdf(p,"groundwater",["hydro_groundwater_anomaly"],*month,kind="synthetic",resolution=5,product_id="synthetic test",source_url="https://earthdata.nasa.gov/",processing="Mathematical groundwater-specific anomaly fixture",baseline="Artificial reference 1970–1999"))
    a=fs["hydro_total_precip"];xx,yy=np.meshgrid(np.deg2rad(a.lon),np.deg2rad(a.lat))
    m={**a.meta,"units":"mm/h","period_start":period[1],"period_end":period[1],"valid_time":period[1],"source_time":period[1],"time_semantics":"instant","native_variable":"analytic_test_rate","native_units":"mm/h","provenance_note":"Independent mathematical precipitation rate, not a derived provider rate"}
    fs["hydro_precip_rate"]=Snapshot("hydro_precip_rate",a.lon,a.lat,np.asarray(6*(1+np.cos(xx))*np.cos(yy)**2,np.float32),m).validate()
    def monthly(year,amplitude):
        start=f"{year}-01-01T00:00:00Z";end=f"{year}-02-01T00:00:00Z";md={**a.meta,"period_start":start,"period_end":end,"valid_time":end,"source_time":end,"raw_sha256":hashlib.sha256(f"annual synthetic {year}".encode()).hexdigest(),"source_digest_scope":"analytic synthetic fixture digest","source":"Synthetic monthly precipitation baseline","product":"Synthetic monthly precipitation","provider_product_id":"fixture-monthly","native_variable":"analytic_monthly_amount"}
        return Snapshot(a.field,a.lon,a.lat,np.where(np.isfinite(a.values),100+amplitude+20*np.sin(xx)*np.cos(yy),np.nan).astype(np.float32),md).validate()
    fs["hydro_drought_z"]=S.drought_z(monthly(2000,-17),[monthly(y,((y-1970)%10)*5-25) for y in range(1970,2000)])
    root=ROOT/"data/demo/hydro";I.publish_hydro(root,fs,True);E.export(fs,ROOT/"google_earth/hydro_demo",True)
    real={"hydro_precip_rate":N.from_noaa_rate(ROOT/"data/historical/20261214_00Z")}
    I.publish_hydro(ROOT/"data/hydro/archived_noaa",real);E.export(real,ROOT/"google_earth/hydro_archived")
    obj={"type":"FeatureCollection","synthetic_fixture":True,"features":[{"type":"Feature","id":"DEMO-001","properties":{"HYBAS_ID":"DEMO-001"},"geometry":{"type":"Polygon","coordinates":[[[15,10],[25,10],[25,18],[20,24],[15,10]],[[19,13],[21,13],[21,15],[19,13]]]}},{"type":"Feature","id":"DEMO-002","properties":{"HYBAS_ID":"DEMO-002"},"geometry":{"type":"MultiPolygon","coordinates":[[[[70,20],[82,20],[76,31],[70,20]]],[[[89,20],[93,20],[91,24],[89,20]]]]}}]}
    p=FIX/"basins_synthetic.geojson";p.write_text(json.dumps(obj,indent=2))
    b=B.read(p,"synthetic","Synthetic polygon fixture","https://www.hydrosheds.org/products/hydrobasins","Arbitrary shapes; not actual watershed boundaries")
    B.save(root,b);atomic_bytes(ROOT/"google_earth/hydro_demo/demo_basins.kml",B.kml(b))
    for label,folder,initial in (("hydro_demo","hydro_demo","hydro_total_precip"),("hydro_archived","hydro_archived","hydro_precip_rate")):
        dest=ROOT/"frontend"/label;dest.mkdir(exist_ok=True)
        html=(ROOT/"frontend/index.html").read_text().replace("</head>",f'<script>window.INITIAL_LAYER="{initial}";</script></head>')
        for file in ("styles.css","projection.js","scalar_overlay.js","wind_particles.js","ocean_particles.js","controls.js","globe.js"):html=html.replace('"'+file+'"','"../'+file+'"')
        (dest/"index.html").write_text(html);shutil.copyfile(ROOT/"google_earth"/folder/"data.json",dest/"data.json")
    print("Synthetic scalar layers",len(fs),"real archived",len(real))
if __name__=="__main__":build()
