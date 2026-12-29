import unittest, json, tempfile, zipfile, io
from pathlib import Path
from unittest.mock import patch
from xml.etree import ElementTree as ET
import numpy as np
import pandas as pd
from live_engine.coastal_v10f import providers as p,analysis as a,exports as e
class ScientificTests(unittest.TestCase):
    def test_north_wind(self):self.assertAlmostEqual(a.vectors(10,0)[1],-10)
    def test_east_wind(self):self.assertAlmostEqual(a.vectors(10,90)[0],-10)
    def test_direction_invalid(self):
        with self.assertRaises(ValueError):a.vectors(10,400)
    def test_distance(self):self.assertAlmostEqual(a.distance_km(0,0,0,1),111.195,places=2)
    def test_evap_positive(self):self.assertGreater(a.bulk_evaporation(29,26,65,1010,8),0)
    def test_condensation(self):self.assertLess(a.bulk_evaporation(20,28,100,1010,8),0)
    def test_no_wind(self):self.assertEqual(a.bulk_evaporation(29,26,65,1010,0),0)
    def test_bad_rh(self):
        with self.assertRaises(ValueError):a.bulk_evaporation(29,26,120,1010,3)
    def test_constant_heat(self):self.assertAlmostEqual(a.heat_profile([0,25,50],[20]*3,50,10),1025*3990*50*10)
    def test_linear_heat(self):self.assertAlmostEqual(a.heat_profile([0,50,100],[30,20,10],75,0),1025*3990*75*22.5)
    def test_gap_reject(self):
        with self.assertRaises(ValueError):a.heat_profile([0,100],[30,10],50)
    def test_extrapolation_reject(self):
        with self.assertRaises(ValueError):a.heat_profile([5,30],[30,10],20)
    def test_duplicate_reject(self):
        with self.assertRaises(ValueError):a.heat_profile([0,10,10],[30,10,12],10)
    def test_profile_template_example(self):
        d=a.profile_csv((p.DATA/"synthetic_profile.csv").read_bytes());self.assertEqual(len(d),7);self.assertTrue(d.source.str.contains("Synthetic").all())
    def test_rain_month_coverage(self):
        r=p.load("rain_history")[0]["rows"];d=a.monthly_rain(r);self.assertEqual(len(d),72)
    def test_incomplete_rain_month_excluded(self):
        r=p.load("rain_history")[0]["rows"];d=a.monthly_rain(r[1:]);self.assertEqual(len(d),71)
    def test_lag_alignment(self):
        s=p.load("ersst_history")[0]["rows"];r=p.load("rain_history")[0]["rows"];d,c=a.match_months(s,r,list(p.PAIR_POINTS)[0],1);self.assertEqual(len(d),35);self.assertEqual(d.month.iloc[0],"2023-02");self.assertTrue(-1<=c<=1)
    def test_complete_correlation(self):
        s=p.load("ersst_history")[0]["rows"];r=p.load("rain_history")[0]["rows"];d,c=a.match_months(s,r,list(p.PAIR_POINTS)[1],0,True);self.assertEqual(len(d),36);self.assertAlmostEqual(d.x.mean(),0,places=8)
    def test_climatology(self):
        s=p.load("ersst_history")[0]["rows"];r=p.load("rain_history")[0]["rows"];d=a.climatology(s,r,list(p.PAIR_POINTS)[0]);self.assertEqual(len(d),12);self.assertTrue((d.count_sst==3).all());self.assertTrue((d.count_rain==3).all())
    def test_coupled(self):
        w=p.load("weather")[0]["rows"];m=p.load("marine")[0]["rows"];d=a.coupled(w,m);self.assertGreater(len(d),0);self.assertTrue(d.separation_km.le(75).all());self.assertTrue(d.offset_km.le(75).all());self.assertTrue(np.isfinite(d.evap_mm_day).all())
    def test_no_cross_time_match(self):
        w=p.load("weather")[0]["rows"][:1];m=p.load("marine")[0]["rows"][:1];m[0]["time"]="2000-01-01T00:00";self.assertTrue(a.coupled(w,m).empty)
class ProviderTests(unittest.TestCase):
    def test_nino_parse(self):
        x=p.parse_nino(b"YR MON N\n2020 1 0 0 0 0 0 0 27.1 -0.45");self.assertEqual(x["rows"][0]["nino34_C"],-.45)
    def test_dmi_missing(self):
        x=p.parse_dmi(b"2020 2020\n2020 0 1 2 -9999 -9999 -9999 -9999 -9999 -9999 -9999 -9999 -9999\n-9999");self.assertEqual(len(x["rows"]),3)
    def test_rmm_missing_and_valid(self):
        x=p.parse_rmm(b"2020 1 1 0 1 4 1\n2020 1 2 999 999 999 999");self.assertEqual(len(x["rows"]),1)
    def test_rmm_consistency(self):
        with self.assertRaises(ValueError):p.parse_rmm(b"2020 1 1 0 1 4 6")
    def test_times(self):
        with self.assertRaises(ValueError):p.check_times([{"time":"2020"},{"time":"2020"}])
    def test_all_archives(self):
        for name in p.NAMES:
            x,where=p.load(name);self.assertTrue(x["source"]);self.assertGreater(len(x["rows"]),0);self.assertIn(where,("archive","latest"))
    def test_no_rollback(self):
        with tempfile.TemporaryDirectory() as t,patch.object(p,"DATA",Path(t)),patch.object(p,"jobs",return_value={"nino":lambda:{"rows":[{"time":"2000"}]}}):
            p.save("nino",{"rows":[{"time":"2020"}]},Path(t)/"archive")
            result=p.refresh();self.assertIn("failed",result["nino"]["state"]);self.assertEqual(p.load("nino")[0]["rows"][0]["time"],"2020")
    def test_checksum(self):
        with tempfile.TemporaryDirectory() as t,patch.object(p,"DATA",Path(t)):
            p.save("nino",{"rows":[{"time":"2020"}]},Path(t)/"archive")
            (Path(t)/"archive/nino.json").write_text("{}")
            with self.assertRaises(ValueError):p.load("nino")
    def test_failure_retains(self):
        def fail():raise OSError("provider offline")
        with tempfile.TemporaryDirectory() as t,patch.object(p,"DATA",Path(t)),patch.object(p,"jobs",return_value={"nino":fail}):
            p.save("nino",{"rows":[{"time":"2020"}]},Path(t)/"archive");self.assertIn("failed",p.refresh()["nino"]["state"]);self.assertEqual(p.load("nino")[0]["rows"][0]["time"],"2020")
    def test_fengal_match_limit(self):
        d=pd.DataFrame(p.load("fengal_sst")[0]["rows"]);self.assertTrue(d.distance_km.le(75).all());self.assertEqual(len(d),4)
    def test_kmz(self):
        b=e.build("Test","source",[{"lat":1,"lon":2,"time":"2025-01-01","v":3}],"v","unit")
        with zipfile.ZipFile(io.BytesIO(b)) as z:
            self.assertIsNone(z.testzip());root=ET.fromstring(z.read("doc.kml"));self.assertEqual(len(root.findall(".//{"+e.K+"}Placemark")),1)
    def test_vector_kmz(self):
        b=e.build("Test","source",[{"lat":1,"lon":2,"time":"2025-01-01","u":2,"v":1,"speed":3}],"speed","m/s",True)
        with zipfile.ZipFile(io.BytesIO(b)) as z:self.assertIsNotNone(ET.fromstring(z.read("doc.kml")).find(".//{"+e.K+"}LineString"))
if __name__=="__main__":unittest.main()
