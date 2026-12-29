import unittest,tempfile,json,zipfile
from pathlib import Path
import numpy as np,pandas as pd
from xml.etree import ElementTree as E
from live_engine.coastal_v10s import providers as p,analysis as a,regions as r,exports as e
class CoastalS(unittest.TestCase):
 @classmethod
 def setUpClass(cls):cls.o={k:p.read(p.ARCH/(k+'.json')) for k in ('atmos','wave','sst','currents','cyclones')}
 def test_regions(self):self.assertEqual(len(r.REGIONS),13);self.assertEqual(len(r.TITLES),12)
 def test_geo(self):self.assertEqual(set(a.geography()),set(r.REGIONS)|{r.ALL});self.assertTrue(all(g.is_valid for g in a.geography().values()))
 def test_geometry_metadata(self):self.assertIn('CC BY 2.5 IN',json.loads((p.ARCH/'admin1_metadata.json').read_text())['provider']['boundaryLicense'])
 def test_grid(self):
  for key in ('atmos','wave','sst'):
   o=self.o[key];self.assertTrue(np.allclose(np.diff(o['lat']),.25));self.assertTrue(np.allclose(np.diff(o['lon']),.25))
 def test_temperature(self):
  z=np.asarray(self.o['atmos']['frames']['24']['fields']['t2m']);self.assertGreater(np.nanmax(z),20);self.assertLess(np.nanmax(z),65)
 def test_wind(self):
  y,x,z,uv,_=a.field(self.o['atmos'],'wind','Karnataka');np.testing.assert_allclose(z,np.hypot(*uv))
 def test_wave_mask(self):
  z=np.asarray(self.o['wave']['frames']['24']['fields']['hs'],float);self.assertGreater(np.isnan(z).sum(),0);self.assertTrue(np.nanmin(z)>=0)
 def test_sst_mask(self):
  z=np.asarray(self.o['sst']['fields']['sst'],float);self.assertGreater(np.isnan(z).sum(),0);self.assertTrue(np.nanmax(z)<45)
 def test_rain0(self):
  with self.assertRaises(ValueError):a.field(self.o['atmos'],'rain','Karnataka',0)
 def test_rain_f48(self):self.assertGreaterEqual(a.sample_table(self.o['atmos'],'rain','Karnataka',48).value.min(),0)
 def test_window_all(self):
  for region in r.REGIONS:
   self.assertGreater(len(a.sample_table(self.o['atmos'],'wind',region)),0,region)
   self.assertGreater(len(a.sample_table(self.o['wave'],'hs',region)),0,region)
 def test_state_mask(self):
  y,x,z,_,_=a.field(self.o['atmos'],'t2m','Karnataka',24,land_only=True);m=a.state_mask(y,x,'Karnataka');self.assertTrue(m.any());self.assertTrue(np.isnan(z[~m]).all())
 def test_empty_mask_safe(self):
  d=pd.DataFrame({'value':[]});self.assertEqual(a.summary(d)['samples'],0);self.assertIsNone(a.summary(d)['mean'])
 def test_current_positions(self):
  d=a.sample_table(self.o['currents'],'current',r.ALL);self.assertGreater(len(d),100);self.assertTrue(((d.latitude-d.requested_latitude).abs()<=.50001).all());self.assertTrue(((d.longitude-d.requested_longitude).abs()<=.50001).all())
 def test_current_time(self):
  o=self.o['currents'];self.assertEqual(len(o['frames']),4);t=sorted(o['frames'])[-1];self.assertEqual(a.field(o,'current','Karnataka',24,t)[-1],t)
 def test_haversine(self):
  self.assertAlmostEqual(a.distances(0,0,[0],[1])[0],111.195,places=2)
 def test_nearest_no_extrapolation(self):
  d=pd.DataFrame({'latitude':[0.],'longitude':[0.],'value':[1.]});self.assertIsNone(a.nearest(d,10,10,100));self.assertEqual(a.nearest(d,0,0,1)['distance_km'],0)
 def test_site_table(self):
  d=a.site_table(self.o,'Karnataka');self.assertEqual(len(d),42);self.assertEqual(d.site.nunique(),6);self.assertTrue((d.distance_km.dropna()<=160).all());self.assertEqual(len(d[d.field=='Sea surface temperature']),6)
 def test_site_f000(self):
  d=a.site_table(self.o,'Goa',0);self.assertNotIn(a.FIELDS['rain'][0],d.field.values)
 def test_tracks(self):
  d=a.tracks(self.o['cyclones'],'Odisha',2022,2026);w,e,s,n=r.bounds('Odisha');self.assertTrue(d.longitude.between(w,e).all());self.assertTrue(d.latitude.between(s,n).all());self.assertTrue(d.season.between(2022,2026).all())
 def test_checksum(self):
  with tempfile.TemporaryDirectory() as td:
   f=Path(td)/'s.json';p.save(f,{'a':1});self.assertEqual(p.read(f),{'a':1});d=json.loads(f.read_text());d['payload']['a']=2;f.write_text(json.dumps(d))
   with self.assertRaises(ValueError):p.read(f)
 def test_kml(self):
  f=e.ROOT/'karnataka.kmz'
  with zipfile.ZipFile(f) as z:
   self.assertIsNone(z.testzip());d=E.fromstring(z.read('doc.kml'))
   self.assertGreater(len(d.findall('.//'+e.tag('TimeStamp'))),100);self.assertGreater(len(d.findall('.//'+e.tag('Folder'))),10)
 def test_independent_dates(self):
  self.assertIn('init_utc',self.o['atmos']);self.assertNotIn('init_utc',self.o['sst']);self.assertNotIn('init_utc',self.o['currents'])
 def test_provider_urls(self):
  self.assertTrue(all(v['url'].startswith('https://') and len(v['sha256'])==64 for o in self.o.values() for v in o['sources'].values()))
if __name__=='__main__':unittest.main()
