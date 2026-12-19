"""Import authorized NASA GPM IMERG V07B Early half-hour files, not live telemetry."""
from dataclasses import dataclass
from datetime import datetime,timedelta,timezone
from pathlib import Path
import io,json,re,zipfile
import numpy as np
from PIL import Image,ImageDraw
from ._core.grid import target_axes,sha256,iso,utc_now
from ._core.store import atomic_bytes
from ._core.render import rgba,png,document,node,xml,SCALES
from .rainfall_monitor import IMERG

PRODUCT="GPM_3IMERGHHE_07 / IMERG Early V07B"
URL="https://disc.gsfc.nasa.gov/datasets/GPM_3IMERGHHE_07/summary"
PATTERN=re.compile(r"3B-HHR-E\.MS\.MRG\.3IMERG\.(\d{8})-S(\d{6})-E(\d{6})\.\d{4}\.V07B\.(?:RT-H5|HDF5|H5|nc4|nc)",re.I)

def period(name):
    m=PATTERN.fullmatch(Path(name).name)
    if not m:raise ValueError("Use the original IMERG Early V07B half-hour filename")
    day,start,end=m.groups()
    a=datetime.strptime(day+start,"%Y%m%d%H%M%S").replace(tzinfo=timezone.utc)
    b=datetime.strptime(day+end,"%Y%m%d%H%M%S").replace(tzinfo=timezone.utc)+timedelta(seconds=1)
    if a.minute not in (0,30) or a.second or b-a!=timedelta(minutes=30):
        raise ValueError("Expected exact 30-minute UTC interval")
    return iso(a),iso(b)

def aggregate(lon,lat,values):
    """Strict full 0.1° grid, 1° cell-area-weighted means; no missing fill."""
    x=np.asarray(lon,float);y=np.asarray(lat,float);v=np.asarray(values,float)
    if x.shape!=(3600,) or y.shape!=(1800,) or v.shape!=(1800,3600):
        raise ValueError("Expected complete global 0.1° native grid; regional subsets are not supported")
    x=(x+180)%360-180;ix=np.argsort(x);iy=np.argsort(y);x=x[ix];y=y[iy]
    if not np.allclose(x,-179.95+np.arange(3600)*.1,atol=5e-5,rtol=0) or not np.allclose(y,-89.95+np.arange(1800)*.1,atol=5e-5,rtol=0):
        raise ValueError("Unexpected grid registration")
    v=v[np.ix_(iy,ix)]
    if np.isinf(v).any() or np.any(v[np.isfinite(v)]<0):raise ValueError("Invalid precipitation; mask provider fill values")
    # cos(latitude) is proportional to exact equal-angle spherical cell area.
    weights=np.cos(np.deg2rad(y)).reshape(180,10,1,1)
    blocks=v.reshape(180,10,360,10)
    mask=np.isfinite(blocks).all(axis=(1,3))
    out=np.sum(np.where(np.isfinite(blocks),blocks,0)*weights,axis=(1,3))/(10*weights.sum(axis=1).reshape(180,1))
    out[~mask]=np.nan
    if not np.isfinite(out).any():raise ValueError("No fully covered 1° cells")
    return out.astype(np.float32)

def read_native(path):
    """Read NetCDF4-compatible HDF5 with CF time and native coordinate names."""
    import netCDF4 as nc
    p=Path(path);start,end=period(p.name)
    if p.stat().st_size>300*1024*1024:raise ValueError("Input exceeds 300 MiB")
    with nc.Dataset(p) as ds:
        g=ds.groups.get("Grid",ds)
        variables=g.variables
        candidates=[k for k in ("precipitation","precipitationCal") if k in variables]
        if len(candidates)!=1:raise ValueError("Select exactly one calibrated precipitation rate variable")
        var=variables[candidates[0]]
        if set(var.dimensions)!={"time","lat","lon"} or len(var.dimensions)!=3:
            raise ValueError("Expected time, lat, lon dimensions")
        if {d:n for d,n in zip(var.dimensions,var.shape)}!={"time":1,"lat":1800,"lon":3600}:raise ValueError("Unexpected grid size/time count")
        units=str(getattr(var,"units","")).lower().replace(" ","")
        if units not in ("mm/hr","mm/h","mmhour-1","mmh-1","mmhr-1","mmh^-1","mmhr^-1"):raise ValueError("Expected mm/hour rate")
        tv=variables["time"]
        if tv.shape!=(1,) or not getattr(tv,"units",None):raise ValueError("Missing CF time coordinate")
        t=nc.num2date(tv[:],tv.units,getattr(tv,"calendar","standard"))[0]
        stamp=iso(t.strftime("%Y-%m-%dT%H:%M:%SZ"))
        if not start<=stamp<=end:raise ValueError("CF timestamp disagrees with filename")
        # When available verify the time bounds, supporting start/end second inclusivity.
        bn=getattr(tv,"bounds","time_bnds")
        if bn in variables:
            bv=variables[bn]
            if bv.size!=2:raise ValueError("Unexpected time bounds")
            times=nc.num2date(np.asarray(bv[:]).ravel(),getattr(bv,"units",tv.units),getattr(bv,"calendar",getattr(tv,"calendar","standard")))
            aa,bb=[iso(z.strftime("%Y-%m-%dT%H:%M:%SZ")) for z in times]
            last=iso(datetime.fromisoformat(end.replace("Z","+00:00"))-timedelta(seconds=1))
            if aa!=start or bb not in (end,last):raise ValueError("Time bounds disagree with filename")
        order=[var.dimensions.index(k) for k in ("time","lat","lon")]
        arr=np.ma.asarray(var[:],dtype=np.float32).filled(np.nan).transpose(order)[0]
        lon=np.asarray(variables["lon"][:]);lat=np.asarray(variables["lat"][:])
        values=aggregate(lon,lat,arr)
    return values,{"kind":"observation","source":"NASA GPM IMERG satellite-derived precipitation estimate","product":PRODUCT,"period_start":start,"period_end":end,"valid_time":end,"retrieved_at":utc_now(),"raw_filename":p.name,"raw_sha256":sha256(p),"source_url":URL,"grid_resolution_deg":1.0,"resampling":"spherical area-weighted 10x10 aggregation; any missing native cell masks the whole 1° cell","provenance_note":"Authorized user-provided file; filename, units, grid and time checked locally, download provenance not independently authenticated"}

@dataclass
class Estimate:
    field:str
    lon:np.ndarray
    lat:np.ndarray
    values:np.ndarray
    meta:dict
    def validate(self):
        x,y=target_axes(1)
        if self.field not in ("rainfall","hydro_total_precip") or not np.array_equal(self.lon,x) or not np.array_equal(self.lat,y) or self.values.shape!=(180,360):
            raise ValueError("Invalid estimate axes/field")
        if np.isinf(self.values).any() or not np.isfinite(self.values).any() or np.nanmin(self.values)<0:raise ValueError("Invalid estimate values")
        if self.meta.get("product")!=PRODUCT or self.meta.get("kind")!="observation" or self.meta.get("units")!=("mm/h" if self.field=="rainfall" else "mm"):raise ValueError("Bad estimate metadata")
        if (self.meta.get("period_start"),self.meta.get("period_end"))!=period(self.meta["raw_filename"]) or self.meta.get("valid_time")!=self.meta["period_end"]:raise ValueError("Bad estimate period")
        if not re.fullmatch("[a-f0-9]{64}",self.meta.get("raw_sha256","")):raise ValueError("Missing raw digest")
        return self

def view(values,meta,amount=False):
    x,y=target_axes(1)
    return Estimate("hydro_total_precip" if amount else "rainfall",x,y,np.asarray(values,np.float32)*(0.5 if amount else 1),{**meta,"units":"mm" if amount else "mm/h"}).validate()

def import_file(path,root=IMERG):
    a,m=read_native(path);view(a,m)
    root=Path(root)
    folder=root/m["period_start"].replace(":","").replace("-","")
    b=io.BytesIO();np.savez_compressed(b,rate=a,meta=json.dumps(m,allow_nan=False))
    return atomic_bytes(folder/"imerg.npz",b.getvalue())

def load(path,amount=False):
    p=Path(path)
    if p.stat().st_size>5_000_000:raise ValueError("Estimate archive too large")
    with zipfile.ZipFile(p) as z:
        if set(z.namelist())!={"rate.npy","meta.npy"} or sum(x.file_size for x in z.infolist())>5_000_000:raise ValueError("Invalid archive budget")
    with np.load(p,allow_pickle=False) as z:return view(z["rate"],json.loads(str(z["meta"])),amount)

def kmz(s):
    s.validate();root,doc=document("IMERG Early satellite-derived estimate")
    label="30-minute precipitation total (mm)" if s.field=="hydro_total_precip" else "30-minute mean precipitation rate (mm/h)"
    note=f"{label} | {s.meta['period_start']} to {s.meta['period_end']} UTC | {PRODUCT} | 1° area-weighted aggregation | Missing cells transparent | Not an official warning"
    node(doc,"description",note);img=rgba(s)
    b=io.BytesIO()
    with zipfile.ZipFile(b,"w",zipfile.ZIP_DEFLATED) as z:
        for name,left,right,west,east in (("west",0,180,-180,0),("east",180,360,0,180)):
            fn=name+".png";z.writestr(fn,png(img[:,left:right]))
            o=node(doc,"GroundOverlay");node(o,"name",label+" "+name);node(o,"description",note)
            span=node(o,"TimeSpan");node(span,"begin",s.meta["period_start"]);node(span,"end",s.meta["period_end"])
            node(node(o,"Icon"),"href",fn);box=node(o,"LatLonBox")
            for k,v in (("north",90),("south",-90),("west",west),("east",east)):node(box,k,v)
        lo,hi,pal=SCALES[s.field];im=Image.new("RGBA",(470,95),(15,25,40,245));d=ImageDraw.Draw(im)
        d.text((10,8),label,fill="white")
        rgb=np.array([[int(c[i:i+2],16) for i in (1,3,5)] for c in pal])
        for i in range(440):d.line((10+i,27,10+i,47),fill=tuple(int(np.interp(i/439,np.linspace(0,1,len(rgb)),rgb[:,j])) for j in range(3))+(255,))
        d.text((10,53),str(lo),fill="white");d.text((390,53),f"{hi}+ (clipped)",fill="white")
        d.text((10,74),s.meta["period_start"]+" to "+s.meta["period_end"],fill="white")
        ib=io.BytesIO();im.save(ib,format="PNG");z.writestr("legend.png",ib.getvalue())
        o=node(doc,"ScreenOverlay");node(o,"name","Legend");node(node(o,"Icon"),"href","legend.png")
        node(o,"overlayXY",attrs={"x":"0","y":"0","xunits":"fraction","yunits":"fraction"})
        node(o,"screenXY",attrs={"x":"15","y":"15","xunits":"pixels","yunits":"pixels"})
        node(o,"size",attrs={"x":"470","y":"95","xunits":"pixels","yunits":"pixels"})
        z.writestr("doc.kml",xml(root))
    return b.getvalue()

def main():
    import argparse
    p=argparse.ArgumentParser(description=__doc__);sp=p.add_subparsers(dest="cmd",required=True)
    a=sp.add_parser("import-file");a.add_argument("file");a.add_argument("--root",default=str(IMERG))
    a=sp.add_parser("export");a.add_argument("file");a.add_argument("--amount",action="store_true");a.add_argument("--output",required=True)
    x=p.parse_args()
    print(import_file(x.file,x.root) if x.cmd=="import-file" else atomic_bytes(x.output,kmz(load(x.file,x.amount))))
if __name__=="__main__":main()
