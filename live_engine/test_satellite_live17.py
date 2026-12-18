import csv,io,json,tempfile,unittest,zipfile
from datetime import datetime,timedelta,timezone
from pathlib import Path
from xml.etree import ElementTree as ET
from live_engine import satellite_live_catalog as C
from live_engine import satellite_live_orbit as O
from live_engine import satellite_live_export as E

# Historical ISS-derived test fixture, not current provider data.
ROW=dict(zip(C.FIELDS,("ISS TEST","1998-067A","2014-01-20T22:23:04.001","15.49815350","0.0003572","51.6498","109.4756","55.9686","274.8005","0","U","25544","508","86847","0.000182",".00009878","0")))
def raw(*rows):
    s=io.StringIO();w=csv.DictWriter(s,fieldnames=C.FIELDS);w.writeheader();w.writerows(rows or [ROW]);return s.getvalue().encode()
T=datetime(2026,12,17,0,tzinfo=timezone.utc)

class CatalogueTests(unittest.TestCase):
    def test_valid_and_six_digit(self):
        rows=C.parse_csv(raw(ROW,{**ROW,"OBJECT_NAME":"NVS-TEST","NORAD_CAT_ID":"100001"}))
        self.assertEqual(len(rows),2);self.assertEqual(len(C.navic(rows)),1)
        self.assertEqual(O.from_omm(rows[1])[0].model.satnum,100001)
    def test_rejects_invalid(self):
        for bad in [{"ECCENTRICITY":"1"},{"BSTAR":"nan"},{"INCLINATION":"181"},{"EPOCH":"not time"},{"NORAD_CAT_ID":"0"},{"OBJECT_NAME":""},{"MEAN_MOTION":"0"}]:
            with self.subTest(bad=bad),self.assertRaises(ValueError):C.parse_csv(raw({**ROW,**bad}))
        with self.assertRaises(ValueError):C.parse_csv(raw(ROW,ROW))
        with self.assertRaises(ValueError):C.parse_csv(b"header\nhtml response")
    def test_cache_throttle_and_checksum(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);attempts=[]
            def call(g):attempts.append(g);return raw()
            C.refresh(p,"stations",call,T);C.refresh(p,"stations",call,T+timedelta(minutes=30))
            self.assertEqual(attempts,["stations"])
            C.refresh(p,"stations",call,T+timedelta(hours=2));self.assertEqual(len(attempts),2)
            cache=p/"stations.json";obj=json.loads(cache.read_text());obj["csv"]+="\n";cache.write_text(json.dumps(obj))
            with self.assertRaises(ValueError):C.read_cache(p,"stations")
    def test_failed_fetch_preserves_data_and_global_stop(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);C.refresh(p,"stations",lambda g:raw(),T)
            old=(p/"stations.json").read_bytes()
            def fail(g):raise RuntimeError("HTTP 503")
            with self.assertRaises(RuntimeError):C.refresh(p,"stations",fail,T+timedelta(hours=2))
            self.assertEqual((p/"stations.json").read_bytes(),old)
            with self.assertRaises(RuntimeError):C.refresh(p,"galileo",lambda g:raw(),T+timedelta(hours=2))
            C.resume_provider(p)
            out=C.refresh(p,"stations",lambda g:self.fail("throttle bypassed"),T+timedelta(hours=2,minutes=1))
            self.assertIn("Reused",out["refresh_status"])
    def test_failed_validation_stops(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)
            with self.assertRaises(RuntimeError):C.refresh(p,"stations",lambda g:b"invalid",T)
            self.assertTrue(C.state(p)["stopped"])
            self.assertFalse((p/"stations.json").exists())

class OrbitTests(unittest.TestCase):
    def setUp(self):
        self.obj,self.ts=O.from_tle(O.SAMPLE_LINE1,O.SAMPLE_LINE2,O.SAMPLE_NAME)
        self.track=O.propagate(self.obj,self.ts,O.SAMPLE_TIME,100,120,O.SAMPLE_SOURCE,"historical_sample")
    def test_tle_and_historical_position(self):
        self.assertTrue(O.checksum(O.SAMPLE_LINE1))
        with self.assertRaises(ValueError):O.from_tle(O.SAMPLE_LINE1[:-1]+"0",O.SAMPLE_LINE2,"bad")
        p=self.track["points"][0]
        self.assertAlmostEqual(p["alt_km"],423.37585,places=2)
        self.assertAlmostEqual(p["lat"],-22.73596,places=2)
        self.assertEqual(len(self.track["points"]),51)
    def test_omm_epoch_and_track(self):
        row=C.parse_csv(raw())[0];s,t=O.from_omm(row);r=O.propagate(s,t,row["EPOCH"],11,120)
        self.assertEqual(r["catalog_number"],25544)
        self.assertEqual(len(r["points"]),7)
    def test_bounds(self):
        with self.assertRaises(ValueError):O.propagate(self.obj,self.ts,"2026-12-17T00:00:00Z")
        with self.assertRaises(ValueError):O.propagate(self.obj,self.ts,O.SAMPLE_TIME,1441)
        with self.assertRaises(ValueError):O.propagate(self.obj,self.ts,O.SAMPLE_TIME,10,0)
    def test_dateline(self):
        seg=O.segments([{"lon":179},{"lon":-179},{"lon":-177}]);self.assertEqual([len(x) for x in seg],[1,2])
    def test_kml_kmz(self):
        ns={"k":E.K,"gx":E.GX}
        root=ET.fromstring(E.kml(self.track))
        coords=root.findall(".//gx:coord",ns);when=root.findall(".//k:when",ns)
        self.assertEqual(len(coords),len(when));self.assertEqual(len(when),51)
        self.assertGreater(float(coords[0].text.split()[2]),400000)
        with zipfile.ZipFile(io.BytesIO(E.kmz(self.track))) as z:
            self.assertIsNone(z.testzip());self.assertEqual(z.read("doc.kml"),E.kml(self.track))
            self.assertEqual(json.loads(z.read("metadata.json"))["kind"],"historical_sample")
    def test_network_link(self):
        d=ET.fromstring(E.network_link("https://example.org/iss.kmz"))
        self.assertEqual(d.find(".//{"+E.K+"}refreshInterval").text,"7200")
        with self.assertRaises(ValueError):E.network_link("http://example.org/iss.kmz")

if __name__=="__main__":unittest.main()
