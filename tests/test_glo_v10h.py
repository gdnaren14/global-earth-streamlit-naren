import unittest,io,zipfile,xml.etree.ElementTree as ET
import pandas as pd,numpy as np
from datetime import datetime,timezone
from live_engine.glo_live_v10h import science as s
from live_engine.glo_live_v10h.acquire import SITES,WEATHER,grid_rows,Q
from live_engine.glo_live_v10h.io import get
from live_engine.glo_live_v10h.official import parse,links
from live_engine.glo_live_v10h.private_teesta import extract
from live_engine.glo_live_v10h.export import kmz
class Verify(unittest.TestCase):
 def test_basins(self):self.assertEqual(len(s.basins()),14)
 def test_basins_valid(self):self.assertTrue(all(g.is_valid for _,g in s.basins().values()))
 def test_inventory(self):self.assertGreater(s.basin_inventory(['indus']).glacier_count.iloc[0],0)
 def test_teesta_missing(self):self.assertFalse(s.basin_inventory(['teesta']).boundary_available.iloc[0])
 def test_inventory_no_duplicates(self):
  d=s.glaciers();self.assertEqual(len(d[d.basin_id=='indus'].drop_duplicates('rgi_id')),s.basin_inventory(['indus']).glacier_count.iloc[0])
 def test_model_points(self):self.assertEqual(len(s.point_table()),8)
 def test_model_distinct(self):self.assertEqual(s.point_table().basin_id.nunique(),8)
 def test_reference_discharge(self):
  p=s.reference('discharge_reference');self.assertEqual(len(p['rows']),8);self.assertEqual(len(p['rows'][0]['dates']),7305)
 def test_reference_weather(self):
  p=s.reference('weather_reference');self.assertEqual(len(p['rows']),4);self.assertEqual(len(p['rows'][0]['dates']),7305)
 def test_discharge_nonnegative(self):
  for id,*_ in SITES:self.assertTrue((s.discharge_table(id).river_discharge.dropna()>=0).all())
 def test_percentile_range(self):
  for id,*_ in SITES:self.assertTrue(s.discharge_table(id).percentile.dropna().between(0,100).all())
 def test_reference_coverage(self):
  for id,*_ in SITES:self.assertGreater(s.discharge_table(id).percentile.notna().sum(),0)
 def test_reference_grid_mismatch(self):
  p=get('discharge');q=s.reference('discharge_reference');q['rows'][0]['grid_lat']+=.01
  d=s.season_percentile(p,q,'indus','river_discharge');self.assertTrue(d.percentile.isna().all())
 def test_no_reference(self):self.assertTrue(s.season_percentile(get('discharge'),None,'indus','river_discharge').percentile.isna().all())
 def test_window(self):
  with self.assertRaises(ValueError):s.season_percentile(get('discharge'),None,'indus','river_discharge',window=80)
 def test_rain_range(self):
  for id,*_ in WEATHER:self.assertTrue(s.rain_table(id).percentile.dropna().between(0,100).all())
 def test_runoff_conservation(self):
  for id,*_ in WEATHER:self.assertLess(s.runoff(id).mass_residual_mm.abs().max(),1e-8)
 def test_runoff_swe(self):
  for id,*_ in WEATHER:self.assertTrue((s.runoff(id).SWE_end_mm.dropna()>=0).all())
 def test_runoff_coefficient(self):self.assertEqual(s.runoff('koshi_hma',coefficient=0).runoff_index_mm.fillna(0).sum(),0)
 def test_runoff_no_melt(self):self.assertEqual(s.runoff('koshi_hma',factor=0).melt_mm_we.fillna(0).sum(),0)
 def test_runoff_invalid(self):
  with self.assertRaises(ValueError):s.runoff('koshi_hma',coefficient=2)
 def test_image_integrity(self):
  a,m=s.viirs();self.assertTrue(a.startswith(b'\x89PNG'));self.assertEqual(m['width'],960)
 def test_image_coverage(self):self.assertLessEqual(s.viirs()[1]['nontransparent_pixels'],960*390)
 def test_history(self):
  a,b=s.historical_events();self.assertGreaterEqual(len(b),3);self.assertTrue(a.event_id.is_unique)
 def test_history_coords(self):
  a,b=s.historical_events();self.assertTrue(a.longitude.between(66,98).all())
 def test_import_good(self):
  t=b'event_id,start_date,end_date,name,source_url,longitude,latitude,source\n1,2024-01-01,2024-01-02,test,https://example.org,85,27,archive\n';self.assertEqual(len(s.import_catalogue(t)),1)
 def test_import_invalid(self):
  with self.assertRaises(ValueError):s.import_catalogue(b'a,b\n1,2\n')
 def test_import_date(self):
  t=b'event_id,start_date,end_date,name,source_url,longitude,latitude,source\n1,2024-01-03,2024-01-02,test,https://example.org,85,27,archive\n'
  with self.assertRaises(ValueError):s.import_catalogue(t)
 def test_cap_empty(self):self.assertTrue(s.warning_rows({'rows':[]}).empty)
 def test_cap_actual(self):
  d={'rows':[dict(status='Actual',msg_type='Alert',sent='2024-01-01T00:00:00Z',expires='2024-01-02T00:00:00Z')]}
  self.assertTrue(s.warning_rows(d,'2024-01-01T12:00:00Z').review_status.iloc[0].startswith('candidate'))
 def test_cap_expired(self):
  d={'rows':[dict(status='Actual',msg_type='Alert',sent='2024-01-01T00:00:00Z',expires='2024-01-02T00:00:00Z')]}
  self.assertTrue(s.warning_rows(d,'2024-01-03T12:00:00Z').review_status.iloc[0].startswith('expired'))
 def test_cap_test(self):
  d={'rows':[dict(status='Test',msg_type='Alert',sent='2024-01-01T00:00:00Z',expires='2024-01-02T00:00:00Z')]}
  self.assertTrue(s.warning_rows(d,'2024-01-01T12:00:00Z').review_status.iloc[0].startswith('expired'))
 def test_cap_parser(self):
  b=b'<alert xmlns="urn:oasis:names:tc:emergency:cap:1.2"><identifier>test</identifier><sender>test</sender><sent>2024-01-01T00:00:00Z</sent><status>Actual</status><msgType>Alert</msgType><info><event>Flood</event><expires>2024-01-02T00:00:00Z</expires></info></alert>'
  self.assertEqual(len(parse(b,'https://sachet.ndma.gov.in/cap_public_website/FetchXMLFile?identifier=1')),1)
 def test_cap_untrusted(self):
  with self.assertRaises(ValueError):parse(b'<alert/>','https://example.com/alert')
 def test_cap_index(self):
  b=b'<rss><channel><item><link>https://sachet.ndma.gov.in/cap_public_website/FetchXMLFile?identifier=11</link></item></channel></rss>';self.assertEqual(len(links(b)),1)
 def test_private_license_gate(self):
  with self.assertRaises(ValueError):extract(accept=False)
 def test_raster_import(self):
  from rasterio.io import MemoryFile
  from rasterio.transform import from_origin
  with MemoryFile() as mem:
   with mem.open(driver='GTiff',width=2,height=2,count=1,dtype='uint8',crs='EPSG:6933',transform=from_origin(0,2000,1000,1000),nodata=255) as ds:ds.write(np.array([[0,1],[2,255]],dtype='uint8'),1)
   out=s.flood_mask(mem.read(),'synthetic test')
  self.assertAlmostEqual(out['mapped_flood_km2'],1);self.assertAlmostEqual(out['valid_coverage_km2'],3)
 def test_mask_source(self):
  with self.assertRaises(ValueError):s.flood_mask(b'abc','')
 def test_kmz(self):
  z=zipfile.ZipFile(io.BytesIO(kmz()));self.assertIn('viirs.png',z.namelist())
  r=ET.fromstring(z.read('doc.kml'));self.assertEqual(len(r.findall('.//{http://www.opengis.net/kml/2.2}GroundOverlay')),1)
 def test_status(self):self.assertEqual(len(get('status')['providers']),4)
if __name__=='__main__':unittest.main()
