"""Read small geocoded MintPy HDF5 and compatible LiCSAR pair rasters."""
from dataclasses import dataclass
from io import BytesIO
import re
from datetime import datetime
import numpy as np
from .timeseries import dates,MAX_ELEMENTS,MAX_EPOCHS
@dataclass
class Cube:
    dates:list
    values:np.ndarray
    x:np.ndarray
    y:np.ndarray
    source:str
    notes:str

def validate(c):
    dates(c.dates);a=np.asarray(c.values);x=np.asarray(c.x);y=np.asarray(c.y)
    if a.ndim!=3 or a.shape!=(len(c.dates),len(y),len(x)) or a.size>MAX_ELEMENTS or min(len(x),len(y))<2:raise ValueError('Invalid/big cube geometry')
    for v,bound in ((x,180),(y,90)):
        if v.ndim!=1 or not np.isfinite(v).all() or np.max(abs(v))>bound or not np.allclose(np.diff(v),v[1]-v[0],rtol=1e-6,atol=1e-9) or v[1]==v[0]:raise ValueError('Regular geographic WGS84 axes required (no antimeridian)')
    return c

def text(v):
    if isinstance(v,bytes):return v.decode()
    return str(v)

def _dataset(f,name):
    import h5py
    if not isinstance(f.get(name,getlink=True),h5py.HardLink):raise ValueError('Expected root hard-linked dataset '+name)
    d=f[name]
    if not isinstance(d,h5py.Dataset) or d.is_virtual or d.external:raise ValueError('Unsupported HDF5 storage')
    return d

def mintpy(file,source='User supplied MintPy HDF5'):
    import h5py
    with h5py.File(file,'r') as f:
        m=f.attrs;ds=_dataset(f,'timeseries');dd=_dataset(f,'date')
        if ds.ndim!=3 or ds.size>MAX_ELEMENTS or not 2<=ds.shape[0]<=MAX_EPOCHS or dd.shape!=(ds.shape[0],) or not np.issubdtype(ds.dtype,np.floating):raise ValueError('Unsupported or oversized time-series dataset')
        if text(m.get('UNIT','')).lower() not in ('m','meter','metre','meters','metres'):raise ValueError('Explicit metre unit required')
        if text(m.get('X_UNIT','')).lower() not in ('degrees','degree') or text(m.get('Y_UNIT','')).lower() not in ('degrees','degree'):raise ValueError('Geocoded WGS84 degree coordinates required')
        if 'EPSG' in m and text(m['EPSG']) not in ('4326','EPSG:4326'):raise ValueError('Only WGS84 supported')
        d=[datetime.strptime(text(v),'%Y%m%d').date().isoformat() for v in dd[()]]
        # MintPy first coordinate is top-left corner; convert to pixel centres.
        dx,dy=float(m['X_STEP']),float(m['Y_STEP']);x=float(m['X_FIRST'])+dx*(np.arange(ds.shape[2])+.5);y=float(m['Y_FIRST'])+dy*(np.arange(ds.shape[1])+.5)
        arr=np.asarray(ds[()],float)
        for key in ('_FillValue','missing_value'):
            if key in ds.attrs and np.asarray(ds.attrs[key]).size==1:arr[arr==float(np.asarray(ds.attrs[key]).item())]=np.nan
        if 'synthetic' in text(m.get('DISCLAIMER','')).lower():source='SYNTHETIC MintPy-format fixture — NOT observed deformation'
        # MintPy standard displacement positive toward satellite; project convention positive away.
        return validate(Cube(d,-arr,x,y,source,'MintPy metre displacement sign inverted (standard positive toward → positive away); original reference retained. Verify provider metadata and mask.'))

def licsar_pair(phase,coh,wavelength,sign,scale=255,zero_phase_nodata=True):
    """Local raster bytes; chronological pair orientation and sign explicitly confirmed by analyst."""
    import rasterio
    from rasterio.io import MemoryFile
    if not np.isfinite(wavelength) or not .01<=wavelength<=1 or sign not in (-1,1) or scale not in (1,255):raise ValueError('Explicit wavelength, sign and coherence scale required')
    def read(b):
        if len(b)>80_000_000:raise ValueError('GeoTIFF file exceeds limit')
        with MemoryFile(b) as mem,mem.open() as ds:
            if ds.driver!='GTiff' or ds.count!=1 or ds.width*ds.height>MAX_ELEMENTS or ds.crs is None or ds.crs.to_epsg()!=4326 or ds.transform.b!=0 or ds.transform.d!=0:raise ValueError('Bounded single-band north-up WGS84 GeoTIFF required')
            a=ds.read(1,masked=True).astype(float).filled(np.nan);return a,ds.transform,ds.crs
    p,t,cr=read(phase);q,u,cr2=read(coh)
    if p.shape!=q.shape or t!=u or cr!=cr2:raise ValueError('Grid mismatch')
    q=q/scale
    if np.any((q[np.isfinite(q)]<0)|(q[np.isfinite(q)]>1)):raise ValueError('Coherence scale mismatch')
    if zero_phase_nodata:p[p==0]=np.nan
    # Additional connected-component, unwrapping and stable reference validation is an external prerequisite.
    x=t.c+t.a*(np.arange(p.shape[1])+.5);y=t.f+t.e*(np.arange(p.shape[0])+.5)
    if not np.isfinite(x).all() or not np.isfinite(y).all() or max(abs(x))>180 or max(abs(y))>90:raise ValueError('Invalid geographic coordinates')
    return sign*wavelength/(4*np.pi)*p,q,x,y

def load_npz(file,keys):
    """Bound decompressed data before allowing NumPy to load non-pickle arrays."""
    import zipfile
    with zipfile.ZipFile(file) as z:
        infos=z.infolist()
        if len(infos)>16 or sum(i.file_size for i in infos)>32_000_000 or any('/' in i.filename or not i.filename.endswith('.npy') for i in infos):raise ValueError('Invalid or oversized NPZ')
    if hasattr(file,'seek'):file.seek(0)
    with np.load(file,allow_pickle=False) as f:
        if not set(keys).issubset(f.files):raise ValueError('Required arrays absent: '+str(keys))
        return {k:f[k] for k in keys}
