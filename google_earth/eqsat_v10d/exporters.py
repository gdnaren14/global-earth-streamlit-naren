"""WGS84 raster/KMZ with explicit units, sign and provenance; no satellite claim."""
import io,json,zipfile
import numpy as np
from PIL import Image
from xml.etree import ElementTree as ET
from .ingest import validate
NS='http://www.opengis.net/kml/2.2'
ET.register_namespace('',NS)
def el(p,n,t=None):
    v=ET.SubElement(p,'{'+NS+'}'+n)
    if t is not None:v.text=str(t)
    return v
def bounds(c,a):
    validate(c);a=np.asarray(a,float)
    if a.shape!=(len(c.y),len(c.x)):raise ValueError('Raster shape mismatch')
    x=np.asarray(c.x);y=np.asarray(c.y)
    if x[0]>x[-1]:x=x[::-1];a=a[:,::-1]
    if y[0]<y[-1]:y=y[::-1];a=a[::-1]
    dx=x[1]-x[0];dy=y[0]-y[1];b=(x[0]-dx/2,y[-1]-dy/2,x[-1]+dx/2,y[0]+dy/2)
    if not -180<=b[0]<b[2]<=180 or not -90<=b[1]<b[3]<=90 or b[2]-b[0]>90:raise ValueError('Unsupported geographic bounds')
    return a,b,dx,dy
def kmz(c,a,kind='velocity',limit=50):
    if kind not in ('velocity','displacement') or not np.isfinite(limit) or limit<=0:raise ValueError('Invalid export kind or colour scale')
    arr,b,_,_=bounds(c,a)
    from matplotlib import colormaps
    valid=np.isfinite(arr);rgba=colormaps['RdBu_r'](np.clip(np.where(valid,arr*1000/limit,0)*.5+.5,0,1),bytes=True);rgba[:,:,3]=np.where(valid,235,0)
    im=io.BytesIO();Image.fromarray(rgba).save(im,format='PNG')
    unit='mm/year' if kind=='velocity' else 'mm'
    meta={'source':c.source,'notes':c.notes,'kind':kind,'first_date':c.dates[0],'last_date':c.dates[-1],'units':unit,'positive':'away from satellite','colour_limit':limit,'disclaimer':'Line-of-sight relative values, no earthquake prediction or causal attribution.'}
    r=ET.Element('{'+NS+'}kml');d=el(r,'Document');el(d,'name',c.source+' | '+kind);el(d,'description',json.dumps(meta))
    g=el(d,'GroundOverlay');el(g,'name',kind+' (red positive, blue negative; ±'+str(limit)+' '+unit+')');el(el(g,'Icon'),'href','overlay.png');box=el(g,'LatLonBox')
    for n,v in zip(('west','south','east','north'),b):el(box,n,v)
    out=io.BytesIO()
    with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:z.writestr('doc.kml',ET.tostring(r,encoding='utf-8',xml_declaration=True));z.writestr('overlay.png',im.getvalue());z.writestr('provenance.json',json.dumps(meta,indent=2))
    return out.getvalue()
def geotiff(c,a,kind='velocity'):
    from rasterio.io import MemoryFile
    from rasterio.transform import from_origin
    if kind not in ('velocity','displacement'):raise ValueError('Bad kind')
    arr,b,dx,dy=bounds(c,a)
    with MemoryFile() as m:
        with m.open(driver='GTiff',width=arr.shape[1],height=arr.shape[0],count=1,dtype='float32',crs='EPSG:4326',transform=from_origin(b[0],b[3],dx,dy),nodata=np.nan,compress='deflate') as dst:
            dst.write(arr.astype('float32'),1);dst.update_tags(UNIT='m/year' if kind=='velocity' else 'm',SOURCE=c.source,POSITIVE='away from satellite',FIRST_DATE=c.dates[0],LAST_DATE=c.dates[-1],NOTE=c.notes)
        return m.read()
