import json,unittest,tempfile
from io import BytesIO
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile
from xml.etree import ElementTree as ET
import numpy as np
from shapely.geometry import Point
from live_engine.glacier_live_v10d import ARCH,LATEST,GE,basins as b,providers as p,export as e
class BasinTest(unittest.TestCase):
 @classmethod
 def setUpClass(cls):cls.refs=b.references();cls.ids=list(cls.refs)
 def test_reference_count(self):self.assertEqual(len(self.refs),14)
 def test_groups(self):self.assertEqual(len(b.GROUPS),9);self.assertEqual(set(sum(b.GROUPS.values(),[])),set(self.ids))
 def test_routing(self):self.assertEqual(b.upstream({1:{'NEXT_DOWN':2},2:{'NEXT_DOWN':0},3:{'NEXT_DOWN':2,'ENDO':2},4:{'NEXT_DOWN':3}},2),[1,2])
 def test_internal_sink(self):self.assertEqual(b.upstream({1:{'NEXT_DOWN':2},2:{'NEXT_DOWN':9,'ENDO':2}},2),[1,2])
 def test_unknown(self):
  with self.assertRaises(ValueError):b.upstream({},42)
 def test_geometry(self):
  for k,(prop,g) in self.refs.items():self.assertTrue(g.is_valid);self.assertTrue(g.covers(Point(prop['lon'],prop['lat'])))
 def test_area(self):
  for k,(prop,g) in self.refs.items():self.assertLess(abs(prop['up_area_km2']-prop['summed_sub_area_km2']),max(10,.005*prop['up_area_km2']))
 def test_nested(self):
  for parent,child in [('indus','sutlej'),('indus','chenab'),('indus','jhelum'),('ganga','yamuna'),('ganga','koshi'),('brahmaputra','yarlung')]:
   self.assertTrue(set(self.refs[child][0]['upstream_ids']).issubset(self.refs[parent][0]['upstream_ids']))
 def test_dedup(self):
  frame=b.inventory(self.ids);self.assertFalse(frame.rgi_id.duplicated().any());self.assertGreater(len(frame),20000);self.assertTrue((frame.area_km2>0).all())
 def test_inventory_area(self):
  data=b.summary(self.ids);self.assertEqual(len(data),14);self.assertTrue((data.source_upstream_km2>0).all());self.assertTrue((data.rgi_glaciers>0).all())
 def test_namco(self):self.assertEqual(self.refs['namco'][0]['endo'],2)
 def test_union(self):self.assertTrue(b.union(['indus','sutlej']).equals(self.refs['indus'][1]))
 def test_selection(self):
  self.assertEqual(len(p.SELECTION['selected']),13)
  for k,d in p.SELECTION['selected'].items():
   y,x=d['returned_grid'];self.assertTrue(self.refs[k][1].covers(Point(x,y)));self.assertEqual(len(d['candidates']),25)
 def test_selection_objective(self):
  for k,d in p.SELECTION['selected'].items():
   viable=[c[0] for c in d['candidates'] if c[0]>=0 and self.refs[k][1].covers(Point(c[4],c[3]))]
   self.assertAlmostEqual(max(viable),d['historical_mean_m3s'])
class ProviderTest(unittest.TestCase):
 def test_archive_snow(self):
  r=p.validate_snow(p.unpack(ARCH/'snow.json'));self.assertEqual(r['resolution_deg'],.25);self.assertEqual(r['valid_date'],'2026-12-25')
 def test_snow_stats(self):
  r,_=p.load_snow();stats=p.snow_stats(['indus','namco'],r);self.assertEqual(len(stats),2);self.assertTrue((stats.swe_mm>=0).all())
 def test_bad_snow(self):
  r=p.unpack(ARCH/'snow.json');r['fields']['swe'][0][0]=-1
  with self.assertRaises(ValueError):p.validate_snow(r)
 def test_snow_grid(self):
  r=p.unpack(ARCH/'snow.json');r['lon'][0]=99
  with self.assertRaises(ValueError):p.validate_snow(r)
 def test_rain_dates(self):self.assertTrue({'2025-07-14','2025-07-15','2025-07-16'}.issubset(p.available_precip()))
 def test_rain_grid(self):
  for day,f in p.available_precip().items():
   m,x,y,a=p.load_precip_file(f);self.assertEqual(a.shape,(500,1000));self.assertGreater(np.nanmax(a),0);self.assertTrue(np.all(a[np.isfinite(a)]>=0))
 def test_rain_stats(self):
  df=p.rain_stats(['indus','ganga','brahmaputra'],['2025-07-14','2025-07-15','2025-07-16']);self.assertEqual(len(df),9);self.assertTrue(df.valid_area_fraction.between(0,1).all());self.assertTrue((df.precip_mm_day>=0).all())
 def test_bad_rain(self):
  with self.assertRaises(ValueError):p.load_precip_file(BytesIO(b'bad'))
 def test_glofas_historical(self):
  r,_=p.load_river(True);self.assertEqual(len(r['grids']),13);self.assertEqual(r['grids'][0]['dates'],['2025-07-14','2025-07-15','2025-07-16'])
 def test_glofas_current(self):
  r=p.validate_river(p.unpack(ARCH/'river.json'));self.assertEqual(len(r['grids'][0]['dates']),21)
 def test_rain_river_join(self):
  r,_=p.load_river(True);a=p.rain_stats(['indus','ganga','brahmaputra'],['2025-07-14','2025-07-15','2025-07-16']);merged=a.merge(p.river_history(['indus','ganga','brahmaputra'],r),on=['basin_id','date']);self.assertEqual(len(merged),9)
 def test_no_lake_grid(self):
  r,_=p.load_river();self.assertTrue(p.river_history(['namco'],r).empty)
 def test_bad_river(self):
  r=p.unpack(ARCH/'river.json');r['grids'][0]['discharge_m3s'][0]=-5
  with self.assertRaises(ValueError):p.validate_river(r)
 def test_wrong_grid(self):
  r=p.unpack(ARCH/'river.json');r['grids'][0]['lat']+=.01
  with self.assertRaises(ValueError):p.validate_river(r)
 def test_bad_digest(self):
  with tempfile.TemporaryDirectory() as t:
   f=Path(t)/'a';p.atomic(f,p.pack({'x':1}));self.assertEqual(p.unpack(f),{'x':1});obj=json.loads(f.read_text());obj['record']['x']=2;f.write_text(json.dumps(obj))
   with self.assertRaises(ValueError):p.unpack(f)
 def test_last_good(self):
  with tempfile.TemporaryDirectory() as t,patch.object(p,'LATEST',Path(t)):
   (Path(t)/'river.json').write_text('bad');r,where=p.load_river();self.assertEqual(where,'archive')
 def test_refresh_failed_preserves(self):
  with tempfile.TemporaryDirectory() as t,patch.object(p,'LATEST',Path(t)),patch.object(p,'fetch',side_effect=OSError('network down')):
   r=p.refresh();self.assertIn('failed',r['river']['status']);self.assertIn('failed',r['rainfall']['status']);self.assertTrue((Path(t)/'status.json').exists())
class ExportTest(unittest.TestCase):
 def parse(self,content):return ET.fromstring(content)
 def test_basin_kmz(self):
  with ZipFile(BytesIO(e.basin_kmz(['indus','sutlej']))) as z:
   self.assertIsNone(z.testzip());r=self.parse(z.read('doc.kml'));self.assertGreater(len(r.findall('.//{'+e.NS+'}Polygon')),0)
 def test_rain_kmz(self):
  with ZipFile(BytesIO(e.rain_kmz('2025-07-14'))) as z:
   self.assertIsNone(z.testzip());self.assertIn('overlay.png',z.namelist());self.assertIsNotNone(self.parse(z.read('doc.kml')).find('.//{'+e.NS+'}GroundOverlay'))
 def test_snow_kmz(self):
  r,_=p.load_snow()
  with ZipFile(BytesIO(e.snow_kmz(r))) as z:self.assertIn('overlay.png',z.namelist());self.parse(z.read('doc.kml'))
 def test_river_kml(self):
  r,_=p.load_river();self.assertEqual(len(self.parse(e.river_kml(r)).findall('.//{'+e.NS+'}Placemark')),13)
 def test_network(self):
  for remote in [True,False]:
   root=self.parse(e.network(remote));hrefs=[x.text for x in root.findall('.//{'+e.NS+'}href')];self.assertEqual(len(hrefs),4);self.assertTrue(all(x.startswith('https://raw.githubusercontent.com/') for x in hrefs) if remote else all('/' not in x for x in hrefs))
if __name__=='__main__':unittest.main()
