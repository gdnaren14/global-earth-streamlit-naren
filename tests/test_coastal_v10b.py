import io,json,unittest,zipfile
from unittest.mock import patch
import pandas as pd
import numpy as np
from shapely.geometry import box
from live_engine.coastal_v10b import engine as e,exports as x
from live_engine.coastal_v10a import coastline
class TestCoastal(unittest.TestCase):
 def test_bounds(self):
  for b in ((1,2,0,3),(-181,0,180,30),(0,-91,30,30)):
   with self.assertRaises(ValueError):e.bbox(b)
 def test_grid(self):
  df=e.numeric_csv(b"lat,lon,rain_mm\n0,0,2\n0,1,4\n1,0,6\n1,1,8\n","rain_mm")
  r=e.basin_mean(df,"rain_mm",box(-1,-1,2,2))
  self.assertAlmostEqual(r["mean"],5,places=3);self.assertEqual(r["valid_count"],4)
 def test_missing_coverage(self):
  df=e.numeric_csv(b"lat,lon,rain_mm\n0,0,2\n0,1,\n1,0,6\n1,1,8\n","rain_mm")
  r=e.basin_mean(df,"rain_mm",box(-1,-1,2,2));self.assertEqual(r["valid_count"],3);self.assertAlmostEqual(r["weighted_availability"],.75,places=3)
 def test_duplicate(self):
  with self.assertRaises(ValueError):e.numeric_csv(b"lat,lon,rain_mm\n0,0,2\n0,0,4\n","rain_mm")
 def test_incomplete(self):
  df=e.numeric_csv(b"lat,lon,rain_mm\n0,0,2\n0,1,4\n1,0,6\n","rain_mm")
  with self.assertRaises(ValueError):e.basin_mean(df,"rain_mm",box(-1,-1,2,2))
 def test_surge(self):
  raw=b"time_utc,lat,lon,surge_m,source,vertical_reference\n2025-01-01T00:00:00Z,12,74,-0.2,TEST,model MSL\n"
  self.assertEqual(len(e.surge_import(raw)),1)
  with self.assertRaises(ValueError):e.surge_import(raw.replace(b"00:00:00Z",b"00:00:00"))
 def test_polygon(self):
  from shapely.geometry import mapping
  f={"type":"FeatureCollection","features":[{"type":"Feature","properties":{"name":"TEST"},"geometry":mapping(box(1,1,2,2))}]}
  self.assertEqual(len(e.geometries(json.dumps(f).encode())),1)
  with self.assertRaises(ValueError):e.geometries(b'{"type":"FeatureCollection","features":[]}')
 def test_overlay(self):
  from xml.etree import ElementTree as ET
  a=x.overlay((e.DATA/"imerg_2025-08-15.png").read_bytes(),(65,5,100,30),"TEST","source","2025-08-15")
  with zipfile.ZipFile(io.BytesIO(a)) as z:
   self.assertEqual(set(z.namelist()),{"doc.kml","overlay.png"})
   self.assertEqual(ET.fromstring(z.read("doc.kml")).find(".//{*}west").text,"65.0")
 def test_wms_reject_nonimage(self):
  with patch.object(e,"download",return_value=b"<html>ERROR</html>"):
   with self.assertRaises(Exception):e.wms("rain","2025-08-15",(65,5,100,30))
 def test_wms_good(self):
  with patch.object(e,"download",return_value=(e.DATA/"imerg_2025-08-15.png").read_bytes()):
   image,url=e.wms("rain","2025-08-15",(65,5,100,30));self.assertIn("IMERG_Precipitation_Rate",url)
 def test_archive(self):
  tracks,rejected=e.track_data((e.DATA/"ibtracs_NI_2015_2024.csv").read_bytes());self.assertGreater(len(tracks),20)
 def test_real_districts(self):
  f=e.geometries((e.DATA/"india_adm2_simplified.geojson").read_bytes());self.assertGreater(len(f),700)
 def test_etopo(self):
  df=e.numeric_csv((e.ROOT/"data/seismic_v10l/fixtures/etopo_2022_region.csv").read_bytes(),"elevation_m",True)
  self.assertEqual(len(df),8181);self.assertLess(df.elevation_m.min(),0);self.assertGreater(df.elevation_m.max(),0)
if __name__=="__main__":unittest.main()
