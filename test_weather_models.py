import unittest, io, zipfile
import numpy as np
from weather_models import fields,export
class Tests(unittest.TestCase):
    def test_bounds(self):
        for m in range(1,13):
            d=fields(m)
            for k in ('humidity','cloud'): self.assertTrue(np.all((d[k]>=0)&(d[k]<=100)))
            self.assertTrue(np.all(d['rain']>=0))
    def test_wind(self):
        d=fields(1); np.testing.assert_allclose(d['speed'],np.hypot(d['u'],d['v']))
    def test_season(self):
        a,b=fields(1),fields(7); self.assertTrue(np.all(b['temperature'][b['latitude']>0]>a['temperature'][a['latitude']>0]))
    def test_export(self):
        k,z=export(1,'temperature'); self.assertEqual(zipfile.ZipFile(io.BytesIO(z)).read('doc.kml'),k)
    def test_invalid(self):
        with self.assertRaises(ValueError): fields(13)
