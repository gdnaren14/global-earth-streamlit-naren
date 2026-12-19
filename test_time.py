import unittest, importlib.util
from astronomy.gregorian_calendar import days
from astronomy.leap_year import is_leap
class Calendar(unittest.TestCase):
    def test_common(self): self.assertEqual(len(list(days(2023))),365)
    def test_leap(self): self.assertEqual(len(list(days(2024))),366)
    def test_century(self): self.assertFalse(is_leap(1900)); self.assertTrue(is_leap(2000))
    def test_boundary(self): self.assertEqual(str(list(days(2024))[-1]),'2024-12-31')
@unittest.skipUnless(importlib.util.find_spec('astropy'),'Astropy unavailable')
class Reference(unittest.TestCase):
    def test_j2000(self):
        from astronomy.utc_time import utc
        from astronomy.julian_date import julian_date
        self.assertEqual(julian_date(utc('2000-01-01T12:00:00')),2451545.0)
    def test_mjd(self):
        from astronomy.utc_time import utc
        from astronomy.modified_julian_date import modified_julian_date
        self.assertEqual(modified_julian_date(utc('2000-01-01T12:00:00')),51544.5)
    def test_leap_second(self):
        from astronomy.utc_time import utc
        self.assertAlmostEqual((utc('2017-01-01T00:00:00')-utc('2016-12-31T23:59:59')).sec,2,places=6)
    def test_annual(self):
        from annual_simulator import rows
        data=list(rows(2024)); self.assertEqual(len(data),366); self.assertTrue(60<data[0]['delta_t_seconds']<80)
