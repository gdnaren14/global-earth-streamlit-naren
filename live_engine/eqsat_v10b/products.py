"""Read bounded, explicit GUNW and aligned GeoTIFF subsets; no external HDF links."""
from .insar import Grid,validate,wavelength,MAX_PIXELS
import numpy as np
import re
from io import BytesIO
from pathlib import Path
MAX_UPLOAD=120_000_000

def _hard(f,path):
    import h5py
    node=f
    for part in path.strip('/').split('/'):
        if not isinstance(node,h5py.Group) or not isinstance(node.get(part,getlink=True),h5py.HardLink):raise ValueError('Missing dataset or unsupported HDF5 link: '+path)
        node=node[part]
    if not isinstance(node,h5py.Dataset) or node.is_virtual or node.external:raise ValueError('Unsupported HDF5 storage: '+path)
    return node

def _array(ds):
    if ds.ndim>2 or ds.size>MAX_PIXELS or not np.issubdtype(ds.dtype,np.number):raise ValueError('Dataset must be a bounded numeric array')
    a=ds[()]
    return np.asarray(a)

def _float(ds):
    a=_array(ds).astype('float64')
    for key in ('_FillValue','missing_value'):
        if key in ds.attrs:
            v=np.asarray(ds.attrs[key])
            if v.size==1:a[a==float(v.reshape(-1)[0])]=np.nan
    return a

def _component(ds):
    a=_array(ds)
    if not np.issubdtype(a.dtype,np.integer):raise ValueError('Connected component dataset must be integer')
    a=a.astype('int64')
    for key in ('_FillValue','missing_value'):
        if key in ds.attrs:
            v=np.asarray(ds.attrs[key])
            if v.size==1:a[a==int(v.reshape(-1)[0])]=0
    # Standard unsigned integer max is a common sentinel; reject it as an actual component.
    if np.issubdtype(ds.dtype,np.unsignedinteger):a[a==np.iinfo(ds.dtype).max]=0
    a[a<0]=0
    return a

def hdf_inventory(file):
    import h5py
    candidates=[]
    with h5py.File(file,'r') as f:
        def visit(name,node):
            if isinstance(node,h5py.Dataset) and name.endswith('/unwrappedPhase') and re.fullmatch(r'science/(LSAR|SSAR)/GUNW/grids/frequency[A-B]/unwrappedInterferogram/(HH|VV|HV|VH)/unwrappedPhase',name):
                candidates.append('/'+name)
        f.visititems(visit)
    return sorted(candidates)

def read_gunw(file,path,source='User-supplied GUNW HDF5',window=None):
    import h5py
    # Explicit allowlist schema, prevents arbitrary datasets and wrapped-grid mismatch.
    if not re.fullmatch(r'/science/(LSAR|SSAR)/GUNW/grids/frequency[A-B]/unwrappedInterferogram/(HH|VV|HV|VH)/unwrappedPhase',path):raise ValueError('Expected GUNW unwrappedInterferogram polarization path')
    pol=path.rsplit('/',1)[0];grid=pol.rsplit('/',1)[0];freq=grid.rsplit('/',1)[0]
    with h5py.File(file,'r') as f:
        ds=[_hard(f,name) for name in (path,pol+'/coherenceMagnitude',pol+'/connectedComponents')]
        if any(not np.issubdtype(d.dtype,np.number) or np.issubdtype(d.dtype,np.complexfloating) for d in ds):raise ValueError('Real numeric raster layers required')
        if 'synthetic' in str(f.attrs.get('disclaimer','')).lower():source='SYNTHETIC training fixture — not a satellite observation'
        shape=ds[0].shape
        if len(shape)!=2 or any(d.shape!=shape for d in ds):raise ValueError('Unwrapped-grid layer shape mismatch')
        x=_array(_hard(f,grid+'/xCoordinates'));y=_array(_hard(f,grid+'/yCoordinates'))
        if x.ndim !=1 or y.ndim!=1 or (len(y),len(x))!=shape:raise ValueError('Grid coordinate mismatch')
        if window is None:window=(0,shape[0],0,shape[1])
        r0,r1,c0,c1=window
        if not 0<=r0<r1<=shape[0] or not 0<=c0<c1<=shape[1] or (r1-r0)*(c1-c0)>MAX_PIXELS:raise ValueError('Select a smaller valid raster subset (max 4 million pixels)')
        sl=(slice(r0,r1),slice(c0,c1))
        p,co=[np.asarray(d[sl],dtype=float) for d in ds[:2]]
        for a,d in zip((p,co),ds):
            for attr in ('_FillValue','missing_value'):
                if attr in d.attrs and np.asarray(d.attrs[attr]).size==1:a[a==float(np.asarray(d.attrs[attr]).reshape(-1)[0])]=np.nan
        d=ds[2]
        if not np.issubdtype(d.dtype,np.integer):raise ValueError('Components must be integer labels')
        k=np.asarray(d[sl]).astype('int64')
        for attr in ('_FillValue','missing_value'):
            if attr in d.attrs and np.asarray(d.attrs[attr]).size==1:k[k==int(np.asarray(d.attrs[attr]).reshape(-1)[0])]=0
        if np.issubdtype(d.dtype,np.unsignedinteger):k[k==np.iinfo(d.dtype).max]=0
        k[k<0]=0
        # Current NASA NISAR GUNW mask: lower byte WRS decimal digits;
        # remaining bits encode anomalies/reserved. Mask water, invalid subswaths and anomaly flags.
        # Older products may omit this layer; analyst must check additional provider QA.
        if grid+'/mask' in f:
            md=_hard(f,grid+'/mask')
            if md.shape!=shape or not np.issubdtype(md.dtype,np.unsignedinteger):raise ValueError('Invalid provider mask layout')
            m=np.asarray(md[sl],dtype='uint64');low=m&255
            valid=(low//100==0)&((low//10)%10>0)&(low%10>0)&(m>>8==0)
            k[~valid]=0
        proj=_hard(f,grid+'/projection');epsg=int(np.asarray(proj[()]).item())
        if 'epsg_code' in proj.attrs:epsg=int(np.asarray(proj.attrs['epsg_code']).item())
        lam=None
        for name in (freq+'/centerFrequency',grid+'/centerFrequency'):
            try:lam=wavelength(float(np.asarray(_hard(f,name)[()]).item()));break
            except (ValueError,TypeError,KeyError):pass
        return validate(Grid(p,co,k,x[c0:c1],y[r0:r1],epsg,lam,source))

def gunw_shape(file,path):
    import h5py
    with h5py.File(file,'r') as f:return _hard(f,path).shape

def _tiff(obj):
    import rasterio
    from rasterio.io import MemoryFile
    if isinstance(obj,(bytes,bytearray)):
        if len(obj)>MAX_UPLOAD:raise ValueError('File too large for browser upload')
        with MemoryFile(obj) as mem,mem.open() as ds:
            return _read_tiff(ds)
    with rasterio.open(obj) as ds:return _read_tiff(ds)

def _read_tiff(ds):
    if ds.driver!='GTiff' or ds.count!=1 or ds.width*ds.height>MAX_PIXELS or ds.width<2 or ds.height<2:raise ValueError('Provide a single-band GeoTIFF subset (≤4 million pixels)')
    if not ds.crs or not ds.crs.to_epsg():raise ValueError('A recognized EPSG CRS is required')
    t=ds.transform
    if t.b!=0 or t.d!=0 or t.a<=0 or t.e>=0:raise ValueError('Only north-up nonrotated GeoTIFFs supported')
    arr=ds.read(1,masked=True).astype('float64').filled(np.nan)
    return arr,t,ds.crs.to_epsg()

def read_tiffs(phase,coherence,components,source='User-supplied aligned GeoTIFF layers'):
    p,t,epsg=_tiff(phase);c,tc,ec=_tiff(coherence);k,tk,ek=_tiff(components)
    if p.shape!=c.shape or p.shape!=k.shape or t!=tc or t!=tk or epsg!=ec or epsg!=ek:raise ValueError('All rasters must have identical grid, CRS and affine transform')
    valid=np.isfinite(k)
    if np.any(k[valid]!=np.floor(k[valid])) or np.any(k[valid]<0) or np.any(k[valid]>2**31-1):raise ValueError('Invalid connected-component IDs')
    k=np.where(valid,k,0).astype('int64')
    x=t.c+t.a*(np.arange(p.shape[1])+0.5);y=t.f+t.e*(np.arange(p.shape[0])+0.5)
    return validate(Grid(p,c,k,x,y,epsg,None,source))

def optical_compare(before,after,scale_before=1.0,scale_after=1.0,offset_before=0.0,offset_after=0.0):
    a,t,epsg=_tiff(before);b,tb,eb=_tiff(after)
    if a.shape!=b.shape or t!=tb or epsg!=eb:raise ValueError('Optical inputs must be same-band, aligned same-grid rasters')
    if not all(np.isfinite([scale_before,scale_after,offset_before,offset_after])) or min(scale_before,scale_after)<=0:raise ValueError('Invalid calibration')
    a=a*scale_before+offset_before;b=b*scale_after+offset_after
    valid=np.isfinite(a)&np.isfinite(b)
    if not valid.any():raise ValueError('No overlapping valid pixels')
    return np.where(valid,a,np.nan),np.where(valid,b,np.nan),np.where(valid,b-a,np.nan)
