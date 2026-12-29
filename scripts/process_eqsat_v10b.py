"""Local full-product access with bounded pixel windows; explicit wavelength, sign and reference."""
import argparse,sys,hashlib,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from live_engine.eqsat_v10b import products,insar,exports
p=argparse.ArgumentParser()
p.add_argument('input',type=Path)
p.add_argument('--list',action='store_true',help='Show supported GUNW phase layers and dimensions')
p.add_argument('--dataset')
p.add_argument('--window',nargs=4,type=int,metavar=('R0','R1','C0','C1'))
p.add_argument('--reference',nargs=2,type=int,metavar=('ROW','COL'),help='Subset-local reference index')
p.add_argument('--sign',choices=['+','-'])
p.add_argument('--wavelength',type=float)
p.add_argument('--threshold',type=float,default=.4)
p.add_argument('--radius',type=int,default=2)
p.add_argument('--acquisitions',help='Reference and secondary dates + metadata')
p.add_argument('--limit-mm',type=float,default=100)
p.add_argument('--output',type=Path,default=Path('local_products/los'))
a=p.parse_args()
if a.list:
    for path in products.hdf_inventory(a.input):print(path,products.gunw_shape(a.input,path))
    sys.exit(0)
if not all((a.dataset,a.window,a.reference,a.sign,a.acquisitions)):p.error('Explicit dataset, pixel window, reference, sign and acquisition context required')
grid=products.read_gunw(a.input,a.dataset,'User-supplied '+a.input.name,tuple(a.window))
lam=a.wavelength if a.wavelength is not None else grid.wavelength
if lam is None:p.error('No product frequency found; verify and provide --wavelength')
arr,meta=insar.displacement(grid,a.threshold,tuple(a.reference),lam,1 if a.sign=='+' else -1,a.radius)
h=hashlib.sha256()
with a.input.open('rb') as f:
    for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
meta.update(data_class='SYNTHETIC' if grid.source.startswith('SYNTHETIC') else 'USER-SUPPLIED, provenance not independently authenticated',source=grid.source,input_sha256=h.hexdigest(),dataset=a.dataset,window=a.window,acquisitions=a.acquisitions,epsg=int(grid.epsg),interpretation='Relative LOS; corrections not applied; no earthquake attribution')
a.output.parent.mkdir(parents=True,exist_ok=True)
a.output.with_suffix('.tif').write_bytes(exports.geotiff(grid,arr,meta))
a.output.with_suffix('.kmz').write_bytes(exports.kmz(grid,arr,meta,a.limit_mm))
a.output.with_suffix('.json').write_text(json.dumps(meta,indent=2))
print('Written relative LOS raster, overlay and provenance to',a.output)
