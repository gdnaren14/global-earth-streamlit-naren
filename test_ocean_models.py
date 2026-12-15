import unittest,io,zipfile,xml.etree.ElementTree as ET
from ocean_models import currents,temperature,exports
class TestOcean(unittest.TestCase):
 def test_reversal(self): self.assertEqual(currents(1)['Somali'][1],currents(7)['Somali'][1][::-1])
 def test_coordinates(self):
  for _,p in currents(1).values():
   for x,y in p: self.assertTrue(-180<=x<=180 and -90<=y<=90)
 def test_temperature(self):
  self.assertEqual(temperature(0,1),28)
  self.assertGreater(temperature(60,8),temperature(60,2))
 def test_export(self):
  k,z=exports(1); self.assertEqual(zipfile.ZipFile(io.BytesIO(z)).read('doc.kml'),k)
  self.assertEqual(len(ET.fromstring(k).findall('.//{http://www.opengis.net/kml/2.2}Placemark')),14)
if __name__=='__main__': unittest.main()
