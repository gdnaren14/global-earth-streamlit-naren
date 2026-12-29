"""Explicit local archive inventory. Provider links are not live imagery or coverage guarantees."""
import hashlib,json,os
from pathlib import Path
from datetime import datetime,timezone
from . import DATA
PROVIDERS=[
 {'provider':'COMET LiCSAR','type':'Sentinel-1 geocoded interferogram products','url':'https://comet.nerc.ac.uk/comet-lics-portal/','status':'External portal; manual frame selection'},
 {'provider':'NASA ASF DAAC','type':'SAR and NISAR catalogue / products','url':'https://search.asf.alaska.edu/','status':'External portal; data access may require Earthdata login'},
 {'provider':'Copernicus Data Space','type':'Sentinel-1 products','url':'https://dataspace.copernicus.eu/','status':'External portal; account may be required'},
 {'provider':'MintPy','type':'Local processing and import documentation','url':'https://mintpy.readthedocs.io/en/stable/','status':'External engine; not a satellite data server'},
 {'provider':'LiCSBAS','type':'Local time series processing','url':'https://github.com/yumorishita/LiCSBAS2','status':'External engine; not executed'}]
def index(root,manifest):
    root=Path(root).resolve();rows=[]
    if len(manifest)>500:raise ValueError('At most 500 archive entries')
    seen=set()
    for r in manifest:
        path=(root/r['file']).resolve()
        if not path.is_relative_to(root) or not path.is_file() or path in seen:raise ValueError('Invalid, duplicate or missing relative archive file')
        if r['data_class'] not in ('SYNTHETIC','USER_SUPPLIED_UNVERIFIED') or not r['source'].strip() or not r['region'].strip():raise ValueError('Explicit archive classification and provenance required')
        if path.stat().st_size>250_000_000:raise ValueError('Archive file exceeds bound')
        with path.open('rb') as f:sha=hashlib.file_digest(f,'sha256').hexdigest()
        rows.append({**r,'file':str(path.relative_to(root)),'sha256':sha,'bytes':path.stat().st_size})
    return {'indexed_utc':datetime.now(timezone.utc).isoformat(timespec='seconds'),'status':'Local file index — no remote image ingestion or validation','providers':PROVIDERS,'files':rows}
def write_index(root,manifest,out):
    d=index(root,manifest);out=Path(out);out.parent.mkdir(parents=True,exist_ok=True);tmp=out.with_suffix('.tmp');tmp.write_text(json.dumps(d,indent=2));os.replace(tmp,out);return d
