"""Read numeric HDF5/NetCDF4 IMERG-style rectilinear grids, preserving units and masks.
No image-to-rainfall conversion, no credential collection, no implicit rate integration."""
import io
import h5py,numpy as np,pandas as pd
def text(v):
    if isinstance(v,bytes):return v.decode("utf-8","replace")
    return str(v)
def dataset_inventory(raw):
    if len(raw)>100_000_000:raise ValueError("Upload limit 100 MB")
    with h5py.File(io.BytesIO(raw),"r") as f:
        info=[]
        def visit(name,obj):
            if isinstance(obj,h5py.Dataset):
                info.append(dict(path="/"+name,shape=str(obj.shape),units=text(obj.attrs.get("units","")),dtype=str(obj.dtype)))
        f.visititems(visit)
    return info
def parse(raw,lat_path,lon_path,rain_path,order,time_index,bbox,stride=1,unit_override=None):
    if len(raw)>100_000_000:raise ValueError("Maximum 100 MB file")
    if order not in ("lat,lon","lon,lat","time,lat,lon","time,lon,lat"):raise ValueError("Explicit axis order required")
    if not isinstance(stride,int) or not 1<=stride<=20:raise ValueError("Stride outside 1–20")
    west,south,east,north=map(float,bbox)
    if not (-180<=west<east<=180 and -90<=south<north<=90):raise ValueError("Invalid extent")
    with h5py.File(io.BytesIO(raw),"r") as f:
        ld,xd,d=f[lat_path],f[lon_path],f[rain_path]
        if any(not isinstance(v,h5py.Dataset) or v.is_virtual or bool(v.external) for v in (ld,xd,d)):raise ValueError("External or virtual arrays are not supported")
        if ld.ndim!=1 or xd.ndim!=1 or ld.size>10000 or xd.size>10000:raise ValueError("1D rectilinear axes required")
        lat=np.asarray(ld[:],float);lon=np.asarray(xd[:],float)
        if not np.isfinite(lat).all() or not np.isfinite(lon).all() or not ((lat>=-90)&(lat<=90)).all() or not ((lon>=-180)&(lon<=360)).all():raise ValueError("Invalid coordinates")
        lon=(lon+180)%360-180
        if len(np.unique(lat))!=len(lat) or len(np.unique(lon))!=len(lon):raise ValueError("Duplicated axes")
        axes=order.split(",");sizes={"lat":len(lat),"lon":len(lon)}
        if d.ndim!=len(axes) or any(d.shape[i]!=sizes[k] for i,k in enumerate(axes) if k!="time"):raise ValueError("Selected axes do not match dataset shape")
        if "time" in axes and not 0<=time_index<d.shape[0]:raise ValueError("Time index out of range")
        yi=np.flatnonzero((lat>=south)&(lat<=north))[::stride]
        xi=np.flatnonzero((lon>=west)&(lon<=east))[::stride]
        if len(yi)*len(xi)==0 or len(yi)*len(xi)>100000:raise ValueError("Choose extent/stride yielding 1–100,000 samples")
        # Read each selected row using HDF5 slicing; coordinate order is explicit, even for square grids.
        # Avoid allocating a full decompressed global 3-D cube.
        arr=np.empty((len(yi),len(xi)),float)
        for j,y in enumerate(yi):
            sub=[]
            for k in axes:
                sub.append(time_index if k=="time" else int(y) if k=="lat" else xi)
            arr[j,:]=np.asarray(d[tuple(sub)],float)
        mask=~np.isfinite(arr)
        for key in ("_FillValue","missing_value"):
            if key in d.attrs:
                for v in np.ravel(d.attrs[key]):mask|=(arr==float(v))
        # Explicit packed valid range if present.
        if "valid_range" in d.attrs:
            vl,vh=np.ravel(d.attrs["valid_range"]);mask|=(arr<float(vl))|(arr>float(vh))
        arr=arr*float(d.attrs.get("scale_factor",1))+float(d.attrs.get("add_offset",0))
        mask|=~np.isfinite(arr)|(arr<0);arr[mask]=np.nan
        units=text(d.attrs.get("units","")).strip() or (unit_override or "").strip()
        if not units:raise ValueError("Provide verified source units")
    xx,yy=np.meshgrid(lon[xi],lat[yi]);df=pd.DataFrame({"lat":yy.ravel(),"lon":xx.ravel(),"precipitation":arr.ravel()})
    if not df.precipitation.notna().any():raise ValueError("No valid cells")
    return df,units
