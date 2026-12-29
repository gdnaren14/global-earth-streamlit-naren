"""Deterministic synthetic fixture generator. All numerical demonstration data are synthetic."""
import sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import h5py,numpy as np
from live_engine.eqsat_v10b import ROOT,DATA,demo,gnss,insar,exports
f=DATA/'fixtures';f.mkdir(parents=True,exist_ok=True);out=ROOT/'google_earth/eqsat_v10b';out.mkdir(parents=True,exist_ok=True)
g=demo.grid()
with h5py.File(f/'SYNTHETIC_GUNW.h5','w') as h:
    h.attrs['disclaimer']='SYNTHETIC training fixture; no actual satellite data'
    q=h.create_group('science/LSAR/GUNW/grids/frequencyA');q['centerFrequency']=insar.C/g.wavelength
    r=q.create_group('unwrappedInterferogram');r['xCoordinates']=g.x;r['yCoordinates']=g.y;r['projection']=g.epsg;r['mask']=np.full(g.phase.shape,11,dtype='uint32')
    p=r.create_group('HH');p['unwrappedPhase']=g.phase;p['coherenceMagnitude']=g.coherence;p['connectedComponents']=g.components
(f/'SYNTHETIC_GNSS.csv').write_bytes(gnss.csv_bytes(demo.positions()))
(f/'station_registry.json').write_text(json.dumps(gnss.STATIONS,indent=2))
a,m=insar.displacement(g,.4,(10,10),g.wavelength,1,2)
m.update(data_class='SYNTHETIC',source=g.source,epsg=g.epsg,interpretation='Training example only; not actual earthquake deformation')
(f/'SYNTHETIC_LOS.tif').write_bytes(exports.geotiff(g,a,m))
(out/'SYNTHETIC_LOS_demo.kmz').write_bytes(exports.kmz(g,a,m,100))
(out/'gnss_stations.kml').write_bytes(exports.stations_kml(gnss.STATIONS))
(f/'SYNTHETIC_provenance.json').write_text(json.dumps(m,indent=2))
print('Synthetic fixtures and real station locations generated.')
