import unittest,io,tempfile,json,zipfile,hashlib,os
from pathlib import Path
from unittest.mock import patch
from datetime import date
import numpy as np
from live_engine.eqsat_v10b import insar,products,demo,gnss,exports,acquisition,DATA
from xml.etree import ElementTree as ET

class TestScientific(unittest.TestCase):
 def setUp(self):self.g=demo.grid()
 def test_01_valid_grid(self):self.assertIs(insar.validate(self.g),self.g)
 def test_02_wavelength(self):self.assertAlmostEqual(insar.wavelength(1.25e9),.2398339664)
 def test_03_freq_invalid(self):
  with self.assertRaises(ValueError):insar.wavelength(0)
 def test_04_mask_nan(self):self.assertFalse(insar.valid_mask(self.g,.4)[:3].any())
 def test_05_mask_component(self):self.assertTrue(np.all(~insar.valid_mask(self.g,1)))
 def test_06_coherence_range(self):
  self.g.coherence[4,4]=1.1
  with self.assertRaises(ValueError):insar.validate(self.g)
 def test_07_shape(self):
  self.g.components=self.g.components[:2,:]
  with self.assertRaises(ValueError):insar.validate(self.g)
 def test_08_axis(self):
  self.g.x[1]+=1
  with self.assertRaises(ValueError):insar.validate(self.g)
 def test_09_reference(self):
  a,m=insar.displacement(self.g,.4,(10,10),.24,1,0)
  self.assertAlmostEqual(a[10,10],0)
 def test_10_component_isolation(self):
  a,m=insar.displacement(self.g,.4,(10,10),.24,1,2)
  self.assertTrue(np.isnan(a[:,85:]).all())
 def test_11_sign(self):
  a,_=insar.displacement(self.g,.4,(10,10),.24,1,2);b,_=insar.displacement(self.g,.4,(10,10),.24,-1,2)
  np.testing.assert_allclose(a,-b,equal_nan=True)
 def test_12_phase_cycle(self):
  self.g.phase[10,10]=0;self.g.phase[11,10]=2*np.pi
  a,_=insar.displacement(self.g,.4,(10,10),.24,1,0)
  self.assertAlmostEqual(a[11,10],.12)
 def test_13_bad_ref(self):
  with self.assertRaises(ValueError):insar.displacement(self.g,.4,(0,0),.24,1)
 def test_14_bad_sign(self):
  with self.assertRaises(ValueError):insar.displacement(self.g,.4,(10,10),.24,0)
 def test_15_quality(self):
  q=insar.quality(self.g,.4);self.assertEqual(q['total_pixels'],8000);self.assertEqual(q['valid_components'],2)
 def test_16_threshold(self):self.assertLessEqual(insar.quality(self.g,.8)['coherent_pixels'],insar.quality(self.g,.3)['coherent_pixels'])
 def test_17_bad_lambda(self):
  with self.assertRaises(ValueError):insar.displacement(self.g,.4,(10,10),0,1)
 def test_18_hdf_inventory(self):
  p=products.hdf_inventory(DATA/'fixtures/SYNTHETIC_GUNW.h5');self.assertEqual(len(p),1);self.assertTrue(p[0].endswith('/HH/unwrappedPhase'))
 def test_19_hdf_read(self):
  f=DATA/'fixtures/SYNTHETIC_GUNW.h5';g=products.read_gunw(f,products.hdf_inventory(f)[0]);np.testing.assert_allclose(g.phase,self.g.phase,equal_nan=True);self.assertAlmostEqual(g.wavelength,.24);self.assertIn('SYNTHETIC',g.source)
 def test_20_hdf_subset(self):
  f=DATA/'fixtures/SYNTHETIC_GUNW.h5';g=products.read_gunw(f,products.hdf_inventory(f)[0],window=(5,15,10,30));self.assertEqual(g.phase.shape,(10,20));np.testing.assert_array_equal(g.x,self.g.x[10:30])
 def test_21_hdf_wrong_path(self):
  with self.assertRaises(ValueError):products.read_gunw(DATA/'fixtures/SYNTHETIC_GUNW.h5','/secret')
 def test_22_outside_subset(self):
  f=DATA/'fixtures/SYNTHETIC_GUNW.h5'
  with self.assertRaises(ValueError):products.read_gunw(f,products.hdf_inventory(f)[0],window=(0,100,0,100))
 def test_23_external_link(self):
  import h5py
  with tempfile.TemporaryDirectory() as tmp:
   f=Path(tmp)/'x.h5'
   with h5py.File(f,'w') as h:h['external']=h5py.ExternalLink('/etc/passwd','/foo')
   with h5py.File(f) as h:
    with self.assertRaises(ValueError):products._hard(h,'/external')
 def test_24_export_geotiff(self):
  from rasterio.io import MemoryFile
  a,m=insar.displacement(self.g,.4,(10,10),.24,1)
  with MemoryFile(exports.geotiff(self.g,a,m)) as mem,mem.open() as d:
   self.assertEqual(d.crs.to_epsg(),32643);np.testing.assert_allclose(d.read(1),a,atol=1e-7,equal_nan=True);self.assertEqual(d.tags()['UNIT'],'metre')
 def test_25_export_kmz(self):
  from PIL import Image
  a,m=insar.displacement(self.g,.4,(10,10),.24,1);m['data_class']='SYNTHETIC'
  with zipfile.ZipFile(io.BytesIO(exports.kmz(self.g,a,m,100))) as z:
   self.assertEqual(set(z.namelist()),{'doc.kml','los.png','provenance.json'});k=ET.fromstring(z.read('doc.kml'));self.assertIn('SYNTHETIC',k.find('.//'+exports.tag('description')).text)
   im=np.array(Image.open(io.BytesIO(z.read('los.png'))));self.assertEqual(im.shape[-1],4);self.assertTrue((im[:,:,3]==0).any())
 def test_26_kmz_bounds(self):
  a,m=insar.displacement(self.g,.4,(10,10),.24,1)
  with zipfile.ZipFile(io.BytesIO(exports.kmz(self.g,a,m,100))) as z:
   k=ET.fromstring(z.read('doc.kml'));v={i:float(k.find('.//'+exports.tag(i)).text) for i in ['north','south','east','west']};self.assertTrue(v['north']>v['south'] and v['east']>v['west']);self.assertTrue(70<v['west']<80)
 def test_27_ascending_axes(self):
  g=self.g;g.x=g.x[::-1];g.y=g.y[::-1];g.phase=g.phase[::-1,::-1];g.coherence=g.coherence[::-1,::-1];g.components=g.components[::-1,::-1]
  a,t=exports.northup(g,g.phase);np.testing.assert_allclose(a,demo.grid().phase,equal_nan=True)
 def test_28_tiff_alignment(self):
  g=self.g;p=exports.geotiff(g,g.phase,{});c=exports.geotiff(g,g.coherence,{});k=exports.geotiff(g,g.components,{})
  q=products.read_tiffs(p,c,k);np.testing.assert_allclose(q.phase,g.phase,atol=1e-6,equal_nan=True)
 def test_29_tiff_mismatch(self):
  p=exports.geotiff(self.g,self.g.phase,{});self.g.x+=100;c=exports.geotiff(self.g,self.g.coherence,{});k=exports.geotiff(self.g,self.g.components,{})
  with self.assertRaises(ValueError):products.read_tiffs(p,c,k)
 def test_30_optical(self):
  p=exports.geotiff(self.g,self.g.phase,{});b=exports.geotiff(self.g,self.g.phase+2,{})
  a,z,d=products.optical_compare(p,b);np.testing.assert_allclose(d[np.isfinite(d)],2,atol=1e-6)
 def test_31_gnss_csv(self):self.assertEqual(gnss.parse_csv(gnss.csv_bytes(demo.positions())),demo.positions())
 def test_32_gnss_step(self):
  a=gnss.contrast(demo.positions(),'2025-01-15',14);self.assertAlmostEqual(a['east_mm'],12,delta=.7);self.assertAlmostEqual(a['north_mm'],-6,delta=.7);self.assertAlmostEqual(a['up_mm'],3,delta=1.5);self.assertEqual(a['n_pre'],14);self.assertEqual(a['n_post'],14)
 def test_33_short_window(self):
  with self.assertRaises(ValueError):gnss.contrast(demo.positions(),'2025-01-01',14)
 def test_34_duplicate(self):
  r=demo.positions()
  with self.assertRaises(ValueError):gnss.check_rows(r+[r[0]])
 def test_35_sigma(self):
  r=demo.positions();r[0]['sigma_e_m']=0
  with self.assertRaises(ValueError):gnss.check_rows(r)
 def test_36_tenv3_offset(self):
  raw=b'site YYMMMDD e0(m) __east(m) n0(m) _north(m) u0(m) ____up(m) sig_e(m) sig_n(m) sig_u(m)\nIISC 25JAN01 10 0.125 20 -.25 30 .50 .002 .003 .006\n'
  r=gnss.parse_tenv3(raw,'IISC')[0];self.assertEqual(r['east_m'],10.125);self.assertEqual(r['north_m'],19.75);self.assertEqual(r['up_m'],30.5)
 def test_37_tenv_schema(self):
  with self.assertRaises(ValueError):gnss.parse_tenv3(b'bad header\n1 2','IISC')
 def test_38_station_kml(self):
  root=ET.fromstring(exports.stations_kml(gnss.STATIONS));self.assertEqual(len(root.findall('.//'+exports.tag('Placemark'))),2)
 def test_39_url(self):
  self.assertEqual(acquisition.checked_url('https://datapool.asf.alaska.edu/SLC/SD/S1.zip'),'S1.zip')
 def test_40_url_reject(self):
  for u in ['http://datapool.asf.alaska.edu/S1.zip','https://evil.com/S1.zip','https://datapool.asf.alaska.edu/S1.zip?a=token','https://datapool.asf.alaska.edu.evil.com/S1.zip','https://x@datapool.asf.alaska.edu/S1.zip','https://datapool.asf.alaska.edu/S1.exe']:
   with self.assertRaises(ValueError):acquisition.checked_url(u)
 def test_41_mock_download(self):
  payload=b'PK\x03\x04test'
  class R:
   headers={'Content-Length':str(len(payload)),'Content-Type':'application/zip'}
   def __enter__(s):return s
   def __exit__(s,*a):pass
   def raise_for_status(s):pass
   def iter_content(s,*a):yield payload
  class S:
   def get(s,*a,**k):return R()
  with tempfile.TemporaryDirectory() as tmp:
   meta=acquisition.download('https://datapool.asf.alaska.edu/SLC/SD/S1.zip',tmp,100,S())
   self.assertEqual(meta['sha256'],hashlib.sha256(payload).hexdigest());self.assertEqual((Path(tmp)/'S1.zip').read_bytes(),payload)
 def test_42_mock_cap(self):
  class R:
   headers={'Content-Length':'1000'}
   def __enter__(s):return s
   def __exit__(s,*a):pass
   def raise_for_status(s):pass
  class S:
   def get(s,*a,**k):return R()
  with tempfile.TemporaryDirectory() as tmp:
   with self.assertRaises(ValueError):acquisition.download('https://datapool.asf.alaska.edu/SLC/SD/S1.zip',tmp,100,S())
   self.assertFalse(list(Path(tmp).iterdir()))
 def test_43_gnss_fetch_failure(self):
  with tempfile.TemporaryDirectory() as tmp,patch.object(gnss,'DATA',Path(tmp)),patch.object(gnss,'fetch',side_effect=OSError):
   r=gnss.publish();self.assertTrue(all(a['status']=='unavailable' for a in r));self.assertTrue((Path(tmp)/'gnss/status.json').exists())
 def test_44_gnss_last_good(self):
  rows=[dict(r,station='IISC') for r in demo.positions()];p={'schema':'eqsat-gnss-1','station':'IISC','frame':'IGS20','source_url':gnss.BASE+'IISC.tenv3','retrieved_utc':'2025-01-30T00:00:00+00:00','source_sha256':'a'*64,'first_source_date':rows[0]['date'],'last_source_date':rows[-1]['date'],'rows':rows}
  with tempfile.TemporaryDirectory() as tmp,patch.object(gnss,'DATA',Path(tmp)),patch.object(gnss,'fetch',side_effect=OSError):
   f=Path(tmp)/'gnss/IISC.json';gnss.atomic(f,json.dumps(p).encode());old=f.read_bytes();r=gnss.publish();self.assertEqual(r[0]['status'],'retained');self.assertEqual(f.read_bytes(),old)
 def test_45_fixture_label(self):
  m=json.loads((DATA/'fixtures/SYNTHETIC_provenance.json').read_text());self.assertEqual(m['data_class'],'SYNTHETIC')
if __name__=='__main__':unittest.main()

class TestMaskAndNetwork(unittest.TestCase):
 def test_provider_mask(self):
  import h5py,shutil
  with tempfile.TemporaryDirectory() as tmp:
   f=Path(tmp)/'x.h5';shutil.copy2(DATA/'fixtures/SYNTHETIC_GUNW.h5',f)
   with h5py.File(f,'r+') as h:
    m=h['science/LSAR/GUNW/grids/frequencyA/unwrappedInterferogram/mask'];m[10,11]=10;m[10,12]=111;m[10,13]=267
   g=products.read_gunw(f,products.hdf_inventory(f)[0]);self.assertTrue(np.all(g.components[10,11:14]==0));self.assertEqual(g.components[10,14],1)
 def test_network(self):
  r=ET.fromstring(exports.gnss_network());self.assertIn('gnss_stations.kml',r.find('.//'+exports.tag('href')).text)
