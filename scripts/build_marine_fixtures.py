"""Clearly synthetic four-group NetCDF input; no real ocean observations."""
import numpy as np
import xarray as xr
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def make(group,date="2000-01-02",mask=True):
    # Deliberately simple mathematical pattern (not realistic water masses or coastlines).
    lon=np.arange(-177.5,180,5);lat=np.arange(-77.5,90,5)
    z=np.array([.494,10.5,47.4,92.3,109.7,193.6,222.5])
    xx,yy=np.meshgrid(lon,lat);wave=np.cos(np.deg2rad(yy))*np.cos(np.deg2rad(xx))
    mask2=(abs(xx-25)<25)&(abs(yy-15)<25) if mask else np.zeros(xx.shape,dtype=bool)
    coords={"time":[np.datetime64(date+"T12:00")],"latitude":lat,"longitude":lon}
    vals={}
    def field(name,a,units,depth=False):
        a=np.array(a,float)
        a[...,mask2]=np.nan
        dims=("time","depth","latitude","longitude") if depth else ("time","latitude","longitude")
        vals[name]=(dims,a[None].astype(np.float32),{"units":units})
    if group=="temperature":
        coords["depth"]=("depth",z,{"units":"m","positive":"down"})
        field("thetao",np.stack([26-18*abs(yy)/90+2*wave-0.035*d for d in z]),"degrees_C",True)
    if group=="salinity":
        coords["depth"]=("depth",z,{"units":"m","positive":"down"})
        field("so",np.stack([34.5+1.2*wave+.002*d for d in z]),"1",True)
    if group=="currents":
        coords["depth"]=("depth",z[:1],{"units":"m","positive":"down"})
        field("uo",(.4*np.sin(np.deg2rad(yy*2)))[None],"m s-1",True)
        field("vo",(.25*np.cos(np.deg2rad(xx*2)))[None],"m s-1",True)
    if group=="surface":
        field("zos",.7*wave,"m");field("mlotst",20+75*abs(wave),"m")
        field("siconc",np.clip((abs(yy)-60)/30,0,1),"1")
    return xr.Dataset(vals,coords=coords,attrs={"synthetic_fixture":"true","description":"Mathematical test only; NOT Copernicus Marine data"})
if __name__=="__main__":
    p=ROOT/"fixtures/marine";p.mkdir(parents=True,exist_ok=True)
    for g in ("temperature","salinity","currents","surface"):
        ds=make(g);ds.to_netcdf(p/(g+".nc"));ds.close()
    print("Synthetic marine fixtures written")
