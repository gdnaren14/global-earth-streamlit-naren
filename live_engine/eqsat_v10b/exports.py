"""Georeferenced raster export, KML station contrasts and KMZ overlay."""
import io,zipfile,json
from xml.etree import ElementTree as ET
import numpy as np
from .insar import validate
NS='http://www.opengis.net/kml/2.2'
ET.register_namespace('',NS)
def tag(n):return '{'+NS+'}'+n
def add(p,n,v=None):
    e=ET.SubElement(p,tag(n))
    if v is not None:e.text=str(v)
    return e
def doc(name,desc):
    r=ET.Element(tag('kml'));d=add(r,'Document');add(d,'name',name);add(d,'description',desc);return r,d
def xml(r):return ET.tostring(r,encoding='utf-8',xml_declaration=True)
def northup(grid,arr):
    from rasterio.transform import from_origin
    validate(grid)
    a=np.asarray(arr,dtype='float32')
    if a.shape!=grid.phase.shape:raise ValueError('Shape mismatch')
    x=grid.x;y=grid.y
    if x[0]>x[-1]:x=x[::-1];a=a[:,::-1]
    if y[0]<y[-1]:y=y[::-1];a=a[::-1]
    dx=x[1]-x[0];dy=y[0]-y[1]
    return a,from_origin(x[0]-dx/2,y[0]+dy/2,dx,dy)
def geotiff(grid,arr,meta):
    from rasterio.io import MemoryFile
    a,t=northup(grid,arr)
    with MemoryFile() as mem:
        with mem.open(driver='GTiff',height=a.shape[0],width=a.shape[1],count=1,dtype='float32',crs=f'EPSG:{grid.epsg}',transform=t,nodata=float('nan'),compress='deflate') as d:
            d.write(a,1);d.update_tags(UNIT='metre',DISCLAIMER='Relative LOS, no causal attribution',PROVENANCE=json.dumps(meta))
        return mem.read()
def kmz(grid,arr,meta,limit_mm):
    from rasterio.warp import calculate_default_transform,reproject,Resampling,transform_bounds
    from rasterio.transform import array_bounds
    from PIL import Image
    from matplotlib import colormaps
    if not np.isfinite(limit_mm) or limit_mm<=0:raise ValueError('Positive colour scale required')
    a,t=northup(grid,arr);h,w=a.shape;src=f'EPSG:{grid.epsg}'
    bounds=array_bounds(h,w,t)
    west,south,east,north=transform_bounds(src,'EPSG:4326',*bounds,densify_pts=21)
    if not -180<=west<east<=180 or not -90<=south<north<=90 or east-west>90:raise ValueError('Overlay outside supported non-antimeridian bounds')
    tr,ww,hh=calculate_default_transform(src,'EPSG:4326',w,h,*bounds,dst_width=min(w,1500),dst_height=min(h,1500))
    if min(ww,hh)<1 or ww*hh>4_000_000:raise ValueError('Overlay size exceeds bound')
    dst=np.full((hh,ww),np.nan,dtype='float32')
    reproject(a,dst,src_transform=t,src_crs=src,src_nodata=np.nan,dst_transform=tr,dst_crs='EPSG:4326',dst_nodata=np.nan,resampling=Resampling.nearest)
    west,south,east,north=array_bounds(hh,ww,tr)
    if not -180<=west<east<=180 or not -90<=south<north<=90 or east-west>90:raise ValueError('Invalid output geographic bounds')
    valid=np.isfinite(dst)
    if not valid.any():raise ValueError('No valid reprojected observations')
    color=colormaps['RdBu_r'](np.clip(np.where(valid,dst*1000/limit_mm,0)*.5+.5,0,1),bytes=True);color[:,:,3]=np.where(valid,235,0).astype('uint8')
    png=io.BytesIO();Image.fromarray(color).save(png,format='PNG')
    r,d=doc('Relative radar LOS displacement',json.dumps(meta)+' | mm colour scale ±'+str(limit_mm)+' | Uncorrected residual, not earthquake attribution')
    o=add(d,'GroundOverlay');add(o,'name','Relative LOS (red positive, blue negative)')
    add(add(o,'Icon'),'href','los.png');box=add(o,'LatLonBox')
    for name,val in [('north',north),('south',south),('east',east),('west',west)]:add(box,name,val)
    out=io.BytesIO()
    with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:z.writestr('doc.kml',xml(r));z.writestr('los.png',png.getvalue());z.writestr('provenance.json',json.dumps(meta,indent=2))
    return out.getvalue()
def stations_kml(stations,results=None):
    r,d=doc('GNSS stations','Station locations; window contrasts only if actual or explicitly labelled supplied data are available.')
    results=results or {}
    for code,info in stations.items():
        p=add(d,'Placemark');add(p,'name',code+' — '+info['name'])
        add(p,'description',json.dumps(results[code]) if code in results else 'Verified station location only; no displacement measurement')
        add(add(p,'Point'),'coordinates',str(info['lon'])+','+str(info['lat'])+',0')
    return xml(r)
def gnss_network():
    r,d=doc('GNSS daily station status — EQSAT-LIVE-V1.0B','Public GitHub snapshot link. Daily GNSS final solutions are not a real-time earthquake warning.')
    l=add(d,'NetworkLink');add(l,'name','Daily GNSS station status')
    link=add(l,'Link');add(link,'href','https://raw.githubusercontent.com/gdnaren14/global-earth-streamlit-naren/main/google_earth/eqsat_v10b/gnss_stations.kml')
    add(link,'refreshMode','onInterval');add(link,'refreshInterval','3600')
    return xml(r)
