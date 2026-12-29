import io,json,unittest
from pathlib import Path
from zipfile import ZipFile
from xml.etree import ElementTree as ET
import h5py,numpy as np,pandas as pd
from live_engine.glacier_live_v10b import optical,lakes,altimetry,publication,ARCH,GE
from live_engine.glacier_live_v10b.export import overlays
class Archive(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.a,cls.m=optical.load();cls.r=[optical.classify(cls.a,cls.m,i) for i in (0,1)];cls.mask=optical.refmask(cls.m,'optical');cls.l,cls.lm=lakes.load()
 def test_sentinel_actual(self):self.assertEqual(self.m['scenes'][0]['id'],'S2A_44RLV_20201018_1_L2A')
 def test_landsat_actual(self):self.assertEqual(optical.load('landsat')[1]['scenes'][1]['id'],'LC09_L2SP_146038_20250927_02_T1')
 def test_landsat_valid(self):
  a,m=optical.load('landsat');self.assertGreater(optical.classify(a,m,0)['valid'].sum(),0)
 def test_ndsi_range(self):
  for r in self.r:self.assertTrue(np.all(np.abs(r['ndsi'][r['valid']])<=1))
 def test_invalid_nan(self):
  for r in self.r:self.assertTrue(np.isnan(r['ndsi'][~r['valid']]).all())
 def test_snow_subset(self):
  for r in self.r:self.assertFalse((r['snow']&~r['valid']).any())
 def test_threshold(self):self.assertLessEqual(optical.classify(self.a,self.m,1,.7)['snow'].sum(),self.r[1]['snow'].sum())
 def test_invalid_threshold(self):
  with self.assertRaises(ValueError):optical.classify(self.a,self.m,0,1.1)
 def test_reference(self):self.assertTrue(self.mask.any());self.assertTrue((~self.mask).any())
 def test_common(self):
  c=optical.compare(*self.r,self.mask,20);self.assertEqual(c['common_valid_pixels'],int((self.mask&self.r[0]['valid']&self.r[1]['valid']).sum()));self.assertAlmostEqual(c['candidate_delta_km2'],(c['gain_pixels']-c['loss_pixels'])*.0004)
 def test_dem(self):
  d,m=optical.dem();self.assertEqual(d.shape,self.mask.shape);self.assertEqual(m['vertical_reference'],'EGM2008 orthometric elevation');self.assertGreater(np.isfinite(d).sum(),0)
 def test_snowline(self):
  d,_=optical.dem();b,p=optical.snowline(self.r[1],d,self.mask);self.assertGreater(len(b),0);self.assertTrue(b.snow_fraction.dropna().between(0,1).all())
 def test_snowline_no_crossing(self):
  d=np.arange(100).reshape(10,10)+500;v=np.ones(d.shape,bool);a,p=optical.snowline({'valid':v,'snow':v},d,v,25,1);self.assertIsNone(p)
 def test_velocity(self):
  d,m,v,_=optical.velocity_mask();self.assertGreater(v.sum(),0);self.assertFalse((v&~m).any());self.assertFalse((v&~d['valid']).any())
 def test_lakes_count(self):self.assertEqual(len(self.l),137505)
 def test_lake_annual(self):self.assertEqual(int((self.l.year==2017).sum()),15348);self.assertEqual(len(lakes.select(self.l,2017)),15224)
 def test_lake_pair(self):
  x=lakes.matches(self.l);self.assertGreater(len(x),0);self.assertFalse(x.lake_id.duplicated().any());self.assertTrue((x.centroid_shift_m<=300).all())
 def test_review(self):
  x=lakes.review(lakes.matches(self.l));self.assertGreater(len(x),0);self.assertTrue((x.area_m2_last>=100000).all());self.assertTrue((x.area_change_m2>=20000).all());self.assertTrue((x.change_pct>=20).all())
 def test_match_invalid(self):
  with self.assertRaises(ValueError):lakes.matches(self.l,2017,2008)
 def test_empty_select(self):self.assertEqual(len(lakes.select(self.l,2017,'unknown')),0)
 def test_publication(self):
  p=publication.status();self.assertEqual(p['products']['ATL06']['status'],'local_upload_required');self.assertIn('published_utc',p)
 def test_ge_xml(self):
  for p in GE.glob('*.kmz'):
   with ZipFile(p) as z:self.assertIsNone(z.testzip());ET.fromstring(z.read('doc.kml'))
 def test_overlay_reprojection(self):
  raw=overlays([('test',np.array([[1,np.nan],[0,1]]),'Blues',0,1)],{'crs':'EPSG:32644','shape':[2,2],'bounds':[320000,3415000,320040,3415040]},'test')
  with ZipFile(io.BytesIO(raw)) as f:
   from PIL import Image
   a=np.array(Image.open(io.BytesIO(f.read('overlay_0.png'))));self.assertEqual(a.shape,(2,2,4));self.assertEqual(a[:,:,3].min(),0)
def fixture(shift=0):
 b=io.BytesIO()
 with h5py.File(b,'w') as h:
  g=h.create_group('gt1l/land_ice_segments')
  for k,v in {'latitude':[30,30.001,30.002,30.003],'longitude':[79]*4,'h_li':[4200+shift,4210+shift,4220,1e30],'h_li_sigma':[1,1,1,1],'atl06_quality_summary':[0,0,1,0],'segment_id':[1,2,3,4],'delta_time':[100,101,102,103]}.items():g[k]=v
 return b.getvalue()
class Altimetry(unittest.TestCase):
 def test_quality(self):self.assertEqual(len(altimetry.read(fixture())),2)
 def test_track_id(self):self.assertEqual(altimetry.track_id('ATL06_20200101000000_12340102_006_01.h5'),1234)
 def test_match(self):
  x=altimetry.compare(altimetry.read(fixture()),altimetry.read(fixture(3)),1234,1234,'2020-01-01','2021-01-01');self.assertEqual(len(x),2);self.assertTrue(np.allclose(x.dh_m,3))
 def test_mismatch_rgt(self):
  with self.assertRaises(ValueError):altimetry.compare(altimetry.read(fixture()),altimetry.read(fixture(3)),1,2,'2020-01-01','2021-01-01')
 def test_mismatch_distance(self):
  a=altimetry.read(fixture());b=a.copy();b.longitude+=1
  self.assertEqual(len(altimetry.compare(a,b,1,1,'2020-01-01','2021-01-01')),0)
 def test_duplicate_segments(self):
  a=altimetry.read(fixture());b=pd.concat([a,a]);self.assertEqual(len(altimetry.compare(a,b,1,1,'2020-01-01','2021-01-01')),0)
 def test_external_link(self):
  b=io.BytesIO()
  with h5py.File(b,'w') as f:f['gt1l']=h5py.ExternalLink('/tmp/other.h5','/')
  with self.assertRaises(ValueError):altimetry.read(b.getvalue())
 def test_invalid_hdf(self):
  with self.assertRaises(OSError):altimetry.read(b'not hdf')
if __name__=='__main__':unittest.main()
