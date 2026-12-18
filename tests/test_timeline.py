import unittest,tempfile,copy,json,io,zipfile
from pathlib import Path
import xml.etree.ElementTree as ET
from unittest.mock import patch
from datetime import timedelta
import numpy as np
from live_engine import timeline_archive as T,timeline_exporter as E,timeline_acquire as A,timeline_remote as R
from live_engine._core.grid import Snapshot,iso
from scripts.build_timeline_demo import weather_frames,ocean_frames
ROOT=Path(__file__).resolve().parents[1]
class Timeline(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.weather=weather_frames();cls.ocean=ocean_frames()
    def setUp(self):self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name)
    def tearDown(self):self.tmp.cleanup()
    def write(self,fs=None):return T.write_series(self.root,self.weather if fs is None else fs,"forecast",6,"synthetic")
    def test_forecast_roundtrip(self):
        idx=self.write();actual,frames=T.load_series(self.root)
        self.assertEqual(idx,actual);self.assertEqual(len(frames),6)
        self.assertTrue(np.array_equal(frames[2]["temperature"].values,self.weather[2]["temperature"].values))
    def test_gap(self):
        idx=self.write();self.assertEqual(T.gaps(idx)[0]["missing"],1)
        self.assertLess(T.intervals(idx)[2][1],T.intervals(idx)[3][0])
    def test_ocean(self):
        idx=T.write_series(self.root,self.ocean,"ocean_daily",24,"synthetic")
        self.assertEqual(len(idx["fields"]),16);self.assertEqual(T.intervals(idx)[0][0],"2000-01-02T00:00:00Z")
        self.assertTrue(np.isnan(T.load_frame(self.root,idx,0)["ocean_speed"].values).any())
    def test_mixed_provider(self):
        f=copy.deepcopy(self.weather);f[1]["wave"].meta["source"]="different"
        with self.assertRaises(ValueError):self.write(f)
    def test_mixed_times(self):
        f=copy.deepcopy(self.weather);f[1]["wave"].meta["valid_time"]="2000-01-01T07:00:00Z"
        with self.assertRaises(ValueError):self.write(f)
    def test_mixed_runs(self):
        f=copy.deepcopy(self.weather)
        for s in f[1].values():s.meta["run_time"]="1999-12-31T18:00:00Z"
        with self.assertRaises(ValueError):self.write(f)
    def test_duplicate(self):
        with self.assertRaises(ValueError):self.write([self.weather[0],self.weather[0]])
    def test_unsorted(self):
        with self.assertRaises(ValueError):self.write(self.weather[::-1])
    def test_bad_cadence(self):
        with self.assertRaises(ValueError):T.write_series(self.root,self.weather,"forecast",5,"synthetic")
    def test_history_reject_nonzero_lead(self):
        with self.assertRaises(ValueError):T.write_series(self.root,self.weather,"history",6,"synthetic")
    def test_model_reject_demo(self):
        with self.assertRaises(ValueError):T.write_series(self.root,self.weather,"forecast",6)
    def test_atomic_failure(self):
        idx=self.write();f=copy.deepcopy(self.weather);f[-1]["wave"].meta["source"]="wrong"
        with self.assertRaises(ValueError):self.write(f)
        self.assertEqual(T.read_index(self.root),idx)
    def test_old_reader(self):
        idx=self.write();self.write(self.weather[:2])
        self.assertEqual(T.load_frame(self.root,idx,5)["temperature"].meta["valid_time"],idx["frames"][5]["valid"])
    def test_tamper_manifest(self):
        idx=self.write();p=self.root/idx["frames"][0]["manifest"];p.write_bytes(p.read_bytes()+b" ")
        with self.assertRaises(ValueError):T.load_frame(self.root,idx,0)
    def test_path_traversal(self):
        idx=self.write();idx["frames"][0]["manifest"]="../manifest.json"
        with self.assertRaises(ValueError):T.validate_index(idx)
    def test_tamper_npz(self):
        idx=self.write();p=self.root/idx["frames"][0]["manifest"];m=json.loads(p.read_text())
        f=p.parent/m["layers"]["wave"]["file"];f.write_bytes(f.read_bytes()+b" ")
        with self.assertRaises(ValueError):T.load_frame(self.root,idx,0)
    def test_missing_vector(self):
        f=copy.deepcopy(self.weather);del f[1]["u10"]
        with self.assertRaises(ValueError):self.write(f)
    def test_payload(self):
        idx=self.write();p=json.loads(E.payload_bytes(idx,self.weather,"wind"));self.assertEqual(p["kind"],"synthetic")
        self.assertEqual(set(p["frames"][0]["fields"]),{"wind","u10","v10"})
        self.assertEqual(p["frames"][0]["fields"]["wind"]["scale"],p["frames"][1]["fields"]["wind"]["scale"])
    def test_kmz_spans(self):
        idx=self.write();ns={"k":"http://www.opengis.net/kml/2.2"}
        with zipfile.ZipFile(io.BytesIO(E.kmz(idx,self.weather,"wind",True))) as z:
            self.assertIsNone(z.testzip());d=ET.fromstring(z.read("doc.kml"));over=d.findall(".//k:GroundOverlay",ns)
            self.assertEqual(len(over),12)
            for i,o in enumerate(over):
                span=o.find("k:TimeSpan",ns);self.assertEqual(span.find("k:begin",ns).text,T.intervals(idx)[i//2][0])
                self.assertIn(o.find("k:Icon/k:href",ns).text,z.namelist())
            self.assertIn("SYNTHETIC",d.find(".//k:Document/k:name",ns).text)
    def test_synthetic_export_guard(self):
        idx=self.write()
        with self.assertRaises(ValueError):E.kmz(idx,self.weather,"wind")
        with self.assertRaises(ValueError):E.write(idx,self.weather,"wind",self.root/"export")
    def test_real_archive(self):
        idx,fs=T.load_series(ROOT/"data/timeline/archived_noaa_single")
        self.assertEqual(idx["kind"],"model");self.assertEqual(len(fs),1)
        self.assertEqual(idx["frames"][0]["valid"],"2026-12-14T00:00:00Z")
    def test_fetch_failure_atomic(self):
        calls=[]
        def f(c,p,h,r):
            calls.append(h);raise OSError("mock provider failure")
        with self.assertRaises(OSError):A.forecast(self.root,"2026121400",[0,6],fetcher=f)
        self.assertFalse((self.root/"index.json").exists());self.assertEqual(calls,[0])
    def test_leads(self):
        self.assertEqual(A.leads("0,6,12"),[0,6,12])
        for v in ("6,0","0,0","121","-1"):
            with self.assertRaises(ValueError):A.leads(v)
    def test_remote_synthetic_reject(self):
        idx=self.write()
        with patch("live_engine.timeline_remote._fetch",return_value=T.canonical(idx)):
            with self.assertRaises(ValueError):R.read_remote_index("https://example.test/index.json")
    def test_remote_manifest_checksum(self):
        idx,_=T.load_series(ROOT/"data/timeline/archived_noaa_single")
        with patch("live_engine.timeline_remote._fetch",return_value=b"{}"):
            with self.assertRaises(ValueError):R.load_remote_frame("https://example.test/index.json",idx,0)
    def test_real_forecast_fixture(self):
        from live_engine._core.grid import sha256
        from live_engine._core.noaa import object_url
        from live_engine._core.decode import decode_grib
        source=ROOT/"fixtures/noaa_timeline/2026121400_006_atmos.grib2"
        self.assertEqual(sha256(source),"8041521799fbc2bdb97218e8245771eabe6e6f0cfa3b5539a9b7a829aeae2515")
        idx,frames=T.load_series(ROOT/"data/timeline/noaa_atmos_forecast_2026121400")
        self.assertEqual([r["valid"] for r in idx["frames"]],["2026-12-14T00:00:00Z","2026-12-14T06:00:00Z"])
        self.assertEqual(set(idx["fields"]),A.ATMOS_FIELDS)
        f=decode_grib(source,"atmos",1,object_url("2026121400",6,"atmos"),"2026-12-14T00:00:00Z","2026-12-14T06:00:00Z")
        self.assertTrue(np.array_equal(f["wind"].values,frames[1]["wind"].values))
        self.assertFalse(np.array_equal(frames[0]["temperature"].values,frames[1]["temperature"].values))
    def test_mock_forecast_success_and_wrong_lead(self):
        idx,frames=T.load_series(ROOT/"data/timeline/noaa_atmos_forecast_2026121400")
        def actual(c,w,h,r):return frames[h//6]
        acquired=A.forecast(self.root,"2026121400",[0,6],fetcher=actual,atmos_only=True)
        self.assertEqual([r["valid"] for r in acquired["frames"]],[r["valid"] for r in idx["frames"]])
        with self.assertRaises(ValueError):A.forecast(self.root,"2026121400",[0,6],fetcher=lambda *a:frames[0],atmos_only=True)
        self.assertEqual(T.read_index(self.root),acquired)
    def test_remote_model_frame(self):
        base=ROOT/"data/timeline/noaa_atmos_forecast_2026121400";idx=T.read_index(base)
        def fake_fetch(url,limit,opener):
            rel=url.removeprefix("https://example.test/");return (base/rel).read_bytes()
        from unittest.mock import patch
        with patch("live_engine.timeline_remote._fetch",side_effect=fake_fetch),patch("live_engine._core.remote._fetch",side_effect=fake_fetch):
            read=R.read_remote_index("https://example.test/index.json")
            f=R.load_remote_frame("https://example.test/index.json",read,1)
            self.assertEqual(f["wind"].meta["valid_time"],idx["frames"][1]["valid"])
if __name__=="__main__":unittest.main()
