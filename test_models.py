import unittest, numpy as np, zipfile, io
from earth_models import orbit,insolation,terminator,exports
class Tests(unittest.TestCase):
 def test_orbit(self):
  self.assertLess(orbit(0)[2],orbit(365.256/2)[2]); self.assertAlmostEqual(orbit(0)[2],orbit(365.256)[2],places=4)
 def test_solar(self):
  self.assertAlmostEqual(insolation(0,0),1361/np.pi); self.assertAlmostEqual(insolation(90,-23),0)
 def test_terminator(self):
  y,x=terminator(23,42); p,l=np.radians(y),np.radians(x); self.assertLess(np.max(np.abs(np.sin(p)*np.sin(np.radians(23))+np.cos(p)*np.cos(np.radians(23))*np.cos(l-np.radians(42)))),1e-12)
 def test_export(self):
  k,z=exports('test',[('p','Point',[(0,0)])]); self.assertEqual(zipfile.ZipFile(io.BytesIO(z)).read('doc.kml'),k)
if __name__=='__main__':unittest.main()
