import unittest, json, tempfile
from pathlib import Path
from datetime import date
from xml.etree import ElementTree as ET
from zipfile import ZipFile
from io import BytesIO
from unittest.mock import patch
import numpy as np,pandas as pd
from live_engine.glacier_live_v10a import inventory as i,catalog as c,velocity as v,science as s,kml as k,ARCH
def poly(x=77,y=30,w=.02,h=.02):
 return {'type':'Polygon','coordinates':[[[x,y],[x+w,y],[x+w,y+h],[x,y+h],[x,y]]]}
class Inventory(unittest.TestCase):
 @classmethod
 def setUpClass(cls):cls.d,cls.m=i.load();cls.h=cls.d[cls.d.o1region.isin(i.HMA)]
 def test_global_count(self):self.assertEqual(len(self.d),274531);self.assertEqual(len(i.REGIONS),19)
 def test_hma_count(self):self.assertEqual(len(self.h),131762)
 def test_unique(self):self.assertTrue(self.d.rgi_id.is_unique)
 def test_count_sum(self):self.assertEqual(sum(self.m['counts'].values()),len(self.d))
 def test_india(self):self.assertEqual(len(i.select(self.h,scope='India')),16596)
 def test_ladakh(self):self.assertEqual(len(i.select(self.h,scope='India',province='Ladakh')),7729)
 def test_bangladesh(self):self.assertEqual(len(i.select(self.h,scope='Bangladesh')),0)
 def test_pok(self):self.assertEqual(len(i.select(self.h,scope='Pakistan-administered Kashmir (PoK)')),8855)
 def test_cok(self):self.assertEqual(len(i.select(self.h,scope='China-administered disputed areas (CoK)')),3490)
 def test_tibet(self):self.assertEqual(len(i.select(self.h,scope='Tibet (Xizang)')),27045)
 def test_search_id(self):self.assertEqual(len(i.select(self.d,query=self.d.iloc[0].rgi_id)),1)
 def test_no_regex(self):self.assertEqual(len(i.select(self.d,query='.*')),0)
 def test_empty_region(self):self.assertEqual(len(i.select(self.d,regions=[])),0)
 def test_size_filter(self):
  d=i.select(self.h,area_min=1,area_max=10);self.assertTrue(d.area_km2.between(1,10).all())
 def test_nearby(self):
  row=self.d.iloc[0];d=i.nearby(self.d,row.cenlat,row.cenlon,5);self.assertIn(row.rgi_id,set(d.rgi_id));self.assertTrue((d.centroid_distance_km<=5).all())
 def test_nearby_invalid(self):
  with self.assertRaises(ValueError):i.nearby(self.d,91,0,5)
 def test_mass_latest(self):self.assertEqual(int(i.mass_series().year.iloc[-1]),2025)
 def test_mass_value(self):self.assertAlmostEqual(float(i.mass_series()['gt'].iloc[-1]),-408.101)
 def test_mass_grid(self):self.assertGreater(len(i.mass_grid(2025)),0)
 def test_mass_window(self):
  d=i.mass_grid(2025,(76,30,80,33.5));self.assertTrue(d.longitude.between(76,80).all() and d.latitude.between(30,33.5).all())
 def test_kmz(self):
  z=ZipFile(BytesIO(k.inventory(self.d.head(3),'three')))
  r=ET.fromstring(z.read('doc.kml'));self.assertEqual(len(r.findall('.//{'+k.NS+'}Placemark')),3)
class Catalogue(unittest.TestCase):
 def test_live_packet(self):
  x=c.load(); self.assertEqual(len(x['packets']),60);self.assertTrue(all(p['status']=='fetched' for p in x['packets']))
 def test_query_bounds(self):
  u,p=c.query('Sentinel-2 L2A','Western Himalaya','2026-01-01T00:00:00Z','2026-02-01T00:00:00Z');self.assertIn('POLYGON',p['$filter']);self.assertEqual(p['$top'],8)
 def test_cmr_version(self):self.assertEqual(c.query('Landsat HLS L30','Alaska','a','b')[1]['version'],'2.0')
 def test_stac(self):self.assertEqual(c.query('ITS_LIVE velocity','Alaska','a','b')[1]['collections'],'itslive-granules')
 def test_invalid_geo(self):self.assertIsNone(c.validate_geo(poly(200,3)))
 def test_cmr_polygon(self):
  g=c.cmr_geo({'polygons':[['30 77 30 78 31 78 31 77 30 77']]});self.assertEqual(g['coordinates'][0][0][0],[77.,30.])
 def test_url(self):self.assertIsNone(c.safe_url('https://x.y/f?a=b'));self.assertEqual(c.safe_url('https://x.y/f'),'https://x.y/f')
 def test_empty(self):self.assertEqual(c.normalize('Sentinel-2 L2A',{'value':[]}),[])
 def test_invalid_response(self):
  with self.assertRaises(KeyError):c.normalize('Sentinel-2 L2A',{})
 def test_retention(self):
  import requests
  prior=c.load()
  with patch.object(c.requests,'get',side_effect=requests.Timeout):out=c.refresh(prior)
  self.assertTrue(all(p['status']=='retained' for p in out['packets']));self.assertEqual(out['packets'][0]['retrieved'],prior['packets'][0]['retrieved'])
 def test_unavailable(self):
  import requests
  with patch.object(c.requests,'get',side_effect=requests.Timeout):out=c.refresh()
  self.assertTrue(all(p['status']=='unavailable' for p in out['packets']))
 def test_packet_save(self):
  with tempfile.TemporaryDirectory() as t:
   p=Path(t)/'x.json';c.save({'a':1},p);x=json.loads(p.read_text());self.assertEqual(x['sha256'],c.digest(x['payload']))
 def test_metadata_kml(self):self.assertEqual(ET.fromstring(k.catalogue(c.load())).tag,'{'+k.NS+'}kml')
class Science(unittest.TestCase):
 def test_identical(self):self.assertAlmostEqual(s.compare_area(poly(),poly(),'2020-01-01','2025-01-01')['net_km2'],0,places=7)
 def test_retreat(self):
  r=s.compare_area(poly(),poly(w=.01),'2020-01-01','2025-01-01');self.assertAlmostEqual(r['percent'],-50,delta=.1);self.assertGreater(r['lost_km2'],0)
 def test_growth(self):self.assertGreater(s.compare_area(poly(),poly(w=.03),'2020-01-01','2025-01-01')['gained_km2'],0)
 def test_disjoint(self):
  with self.assertRaises(ValueError):s.compare_area(poly(),poly(x=79),'2020-01-01','2025-01-01')
 def test_bad_date(self):
  with self.assertRaises(ValueError):s.compare_area(poly(),poly(),'2025-01-01','2020-01-01')
 def test_large(self):
  with self.assertRaises(ValueError):s.polygons(poly(w=20))
 def test_crs(self):
  with self.assertRaises(ValueError):s.polygons(dict(poly(),crs='EPSG:32644'))
 def test_matched_elevation(self):
  d=pd.DataFrame([['A','2020-01-01',100,'ellipsoid'],['A','2025-01-01',98,'ellipsoid'],['B','2020-01-01',200,'ellipsoid'],['B','2025-01-01',196,'ellipsoid']],columns=['site_id','date','height_m','datum'])
  _,r=s.elevations(d,'2020-01-01','2025-01-01');self.assertEqual(r['median_m'],-3);self.assertEqual(r['count'],2)
  d.loc[1,'datum']='geoid';
  with self.assertRaises(ValueError):s.elevations(d,'2020-01-01','2025-01-01')
 def test_duplicate(self):
  d=pd.DataFrame([['A','2020-01-01',100,'ellipsoid']]*2,columns=['site_id','date','height_m','datum'])
  with self.assertRaises(ValueError):s.elevations(d,'2020-01-01','2025-01-01')
class Velocity(unittest.TestCase):
 @classmethod
 def setUpClass(cls):cls.p,cls.m=v.bundled();cls.d=v.read(cls.p,stride=4,max_error=200)
 def test_real_data(self):self.assertEqual(self.d['speed'].shape,(384,384));self.assertEqual(int(self.d['valid'].sum()),26876)
 def test_actual_dates(self):self.assertTrue(self.d['date1'].startswith('20261219'));self.assertTrue(self.d['date2'].startswith('20261224'))
 def test_quality(self):self.assertTrue((self.d['error'][self.d['valid']]<=200).all())
 def test_stricter(self):self.assertLess(int(v.read(self.p,4,50)['valid'].sum()),int(self.d['valid'].sum()))
 def test_points(self):
  p=v.points(self.d,101);self.assertEqual(len(p),101);self.assertTrue(all(75<x['lon']<83 and 30<x['lat']<36 for x in p))
 def test_limit(self):
  with self.assertRaises(ValueError):v.points(self.d,1000000)
 def test_stride(self):
  with self.assertRaises(ValueError):v.read(self.p,0)
 def test_reject_url(self):
  with self.assertRaises(ValueError):v.download({'link':'https://other.com/test.nc','id':'bad'},'/tmp')
 def test_velocity_export(self):
  z=ZipFile(BytesIO(k.velocity_sample(v.points(self.d,5),self.m)));r=ET.fromstring(z.read('doc.kml'));self.assertEqual(len(r.findall('.//{'+k.NS+'}Placemark')),5)
if __name__=='__main__':unittest.main()
