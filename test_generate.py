import unittest,zipfile
from global_circulation_top import build
from kml_core import NS
from atmospheric_streamline import loop
from altitude_controller import scale_height
class Tests(unittest.TestCase):
 def test_folders(self):self.assertEqual(len(build().findall('.//{'+NS+'}Folder')),9)
 def test_times(self):self.assertEqual(len(build().findall('.//{'+NS+'}TimeSpan')),12)
 def test_coordinates(self):
  for n in build().findall('.//{'+NS+'}coordinates'):
   for p in n.text.split():
    x,y,z=map(float,p.split(',')); self.assertTrue(-180<=x<=180 and -90<=y<=90 and z>=0)
 def test_loop(self):
  p=loop(0,0,30,15000); self.assertAlmostEqual(p[0][1],p[-1][1]); self.assertGreater(p[30][2],p[90][2])
 def test_scale(self):
  with self.assertRaises(ValueError):scale_height(10,0)
 def test_archive(self):
  with zipfile.ZipFile('circulation.kmz') as z:self.assertIsNone(z.testzip()); self.assertEqual(z.namelist(),['doc.kml'])
