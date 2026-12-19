import unittest
from datetime import datetime,timezone,timedelta
from cyclone_track import Point,track,distance
from cyclone_intensity import classify_imd
from cyclone_velocity import velocities
from cyclone_landfall import crossing_windows
from cyclone_pressure import pressure_rates
from cyclone_lifetime import summary
class Tests(unittest.TestCase):
    def setUp(self):
        t=datetime(2025,12,1,tzinfo=timezone.utc)
        self.a=Point(t,0,179,1000,False)
        self.b=Point(t+timedelta(hours=6),0,-179,988,True)
    def test_intensity(self):
        for w,s in [(17,'depression'),(28,'deep depression'),(34,'cyclonic storm'),(48,'severe cyclonic storm'),(64,'very severe cyclonic storm'),(90,'extremely severe cyclonic storm'),(120,'super cyclonic storm'),(None,'unknown')]: self.assertEqual(classify_imd(w),s)
    def test_track(self): self.assertEqual(track([self.b,self.a]),[self.a,self.b]); self.assertAlmostEqual(distance(self.a,self.b),222.39,places=1)
    def test_duplicate(self):
        with self.assertRaises(ValueError): track([self.a,self.a])
    def test_velocity(self): self.assertAlmostEqual(velocities([self.a,self.b])[0][1],37.065,places=2)
    def test_landfall(self): self.assertEqual(crossing_windows([self.a,self.b]),[(self.a.time,self.b.time)])
    def test_pressure(self): self.assertEqual(pressure_rates([self.a,self.b])[0][1],-2)
    def test_lifetime(self): self.assertEqual(summary([self.a,self.b])['observed_hours'],6)
    def test_empty(self): self.assertIsNone(summary([])['observed_hours'])
if __name__=='__main__': unittest.main()
