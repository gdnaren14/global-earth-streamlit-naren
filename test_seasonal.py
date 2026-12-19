import unittest
from datetime import date
from cyclone_coriolis import coriolis,acceleration
from solar_declination import declination
from earth_axial_tilt import elevation
from winter_solstice import daylight,daily_radiation
from itcz_migration import idealized_latitude
from hadley_circulation import idealized_streamfunction
from walker_circulation import pressure_gradient
from cyclone_monsoon import season
from northeast_monsoon import northeast_component
from southwest_monsoon import southwest_component
from december_seasonal_digital_twin import snapshot
class Tests(unittest.TestCase):
 def test_coriolis(self): self.assertEqual(coriolis(0),0); self.assertAlmostEqual(coriolis(30),-coriolis(-30))
 def test_acceleration(self): self.assertEqual(acceleration(0,2,3),(0,0))
 def test_declination(self): self.assertAlmostEqual(declination(355),-23.44,places=1)
 def test_elevation(self): self.assertAlmostEqual(elevation(0,0),90)
 def test_daylight(self): self.assertAlmostEqual(daylight(0),12); self.assertEqual(daylight(90),0)
 def test_radiation(self): self.assertEqual(daily_radiation(90,-23.44),0)
 def test_itcz(self): self.assertLess(idealized_latitude(355),0)
 def test_hadley(self): self.assertEqual(idealized_streamfunction(40),0)
 def test_walker(self): self.assertAlmostEqual(pressure_gradient(1000,1010,1000),.001)
 def test_season(self): self.assertEqual(season(12),'northeast_monsoon_season')
 def test_winds(self): self.assertGreater(northeast_component(-2,-2),0); self.assertGreater(southwest_component(2,2),0)
 def test_snapshot(self): self.assertLess(snapshot(date(2025,12,21),13)['daylight_hours'],12)
