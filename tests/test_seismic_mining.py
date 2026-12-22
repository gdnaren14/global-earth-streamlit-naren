import io,unittest,zipfile,xml.etree.ElementTree as ET
import numpy as np
from live_engine.seismic_mining.records import *
from live_engine.seismic_mining.signals import *
from live_engine.seismic_mining.review import *
from live_engine.seismic_mining.exports import NS,user_sites_kml,NOTES,MODULES
def csv_record(row="R1,TEST,12,75,2025-01-01T00:00:00Z,2025-01-01T00:01:00Z,TEST-ONLY"):
    return (",".join(HEADER)+"\n"+row+"\n").encode()
class Records(unittest.TestCase):
    def test_bulletin(self):self.assertTrue(all("Not independently" in x["verification"] for x in bulletin()))
    def test_bulletin_invalid(self):
        with self.assertRaises(ValueError):bulletin(b"[]")
    def test_activity(self):self.assertEqual(mining_records(csv_record())[0]["record_id"],"R1")
    def test_activity_empty(self):
        with self.assertRaises(ValueError):mining_records((",".join(HEADER)+"\n").encode())
    def test_activity_bad_header(self):
        with self.assertRaises(ValueError):mining_records(b"site,time\na,b")
    def test_activity_shape(self):
        with self.assertRaises(ValueError):mining_records(csv_record("R1,TEST"))
    def test_activity_duplicate(self):
        raw=csv_record()
        with self.assertRaises(ValueError):mining_records(raw+raw.splitlines()[1]+b"\n")
    def test_activity_coordinates(self):
        with self.assertRaises(ValueError):mining_records(csv_record("R1,TEST,91,75,2025-01-01T00:00:00Z,2025-01-01T00:01:00Z,REF"))
    def test_activity_nonfinite(self):
        with self.assertRaises(ValueError):mining_records(csv_record("R1,TEST,nan,75,2025-01-01T00:00:00Z,2025-01-01T00:01:00Z,REF"))
    def test_activity_timezone(self):
        with self.assertRaises(ValueError):mining_records(csv_record("R1,TEST,12,75,2025-01-01T00:00:00,2025-01-01T00:01:00Z,REF"))
    def test_activity_order(self):
        with self.assertRaises(ValueError):mining_records(csv_record("R1,TEST,12,75,2025-01-01T00:01:00Z,2025-01-01T00:00:00Z,REF"))
    def test_activity_size(self):
        with self.assertRaises(ValueError):mining_records(b"x"*1000001)
    def test_points(self):self.assertNotIn("record_reference",site_points(mining_records(csv_record()))[0])
    def test_history(self):self.assertEqual(len(historical()[1]),8)
    def test_time_overlap(self):
        a=correlations(dict(origin_utc="2025-01-01T00:00:30Z",latitude=12,longitude=75),mining_records(csv_record()))[0]
        self.assertEqual(a["seconds_to_interval"],0);self.assertTrue(a["time_interval_contains_origin"]);self.assertAlmostEqual(a["distance_km"],0)
    def test_time_before(self):
        a=correlations(dict(origin_utc="2024-12-31T23:59:45Z",latitude=12,longitude=75),mining_records(csv_record()))[0]
        self.assertEqual(a["seconds_to_interval"],15);self.assertFalse(a["time_interval_contains_origin"])
    def test_time_after(self):
        a=correlations(dict(origin_utc="2025-01-01T00:01:15Z",latitude=12,longitude=75),mining_records(csv_record()))[0]
        self.assertEqual(a["seconds_to_interval"],15)
    def test_empty_correlations(self):self.assertEqual(correlations(bulletin()[0],[]),[])
    def test_depth_unknown(self):self.assertIsNone(depth_interval(5)["lower_km"])
    def test_depth_interval(self):self.assertEqual(depth_interval(5,2)["upper_km"],7)
    def test_depth_negative(self):self.assertEqual(depth_interval(5,10)["lower_km"],-5)
    def test_depth_invalid(self):
        with self.assertRaises(ValueError):depth_interval(5,-1)
    def test_depth_nan(self):
        with self.assertRaises(ValueError):depth_interval(float("nan"))

class Signals(unittest.TestCase):
    def test_archive(self):self.assertEqual(len(archived_trace()["values"]),4800)
    def test_demo(self):self.assertIn("no physical source",demo_trace()["provenance"])
    def test_invalid(self):
        with self.assertRaises(ValueError):validated([0]*7,40)
    def test_nan(self):
        with self.assertRaises(ValueError):validated([float("nan")]*10,40)
    def test_fs(self):
        with self.assertRaises(ValueError):validated(range(10),0)
    def test_fft_peak(self):
        d=demo_trace();f,a=spectrum(d["values"],d["fs"]);self.assertAlmostEqual(f[np.argmax(a)],2.)
    def test_fft_unit_amplitude(self):
        t=np.arange(400)/40;f,a=spectrum(np.sin(2*np.pi*2*t),40);self.assertAlmostEqual(a[np.argmax(a)],1,places=3)
    def test_fft_constant(self):
        f,a=spectrum(np.ones(100),40);self.assertTrue(np.allclose(a,0))
    def test_spectrogram(self):
        d=demo_trace();f,t,p=time_frequency(d["values"],d["fs"]);self.assertEqual(p.shape,(len(f),len(t)));self.assertTrue(np.all(p>=0))
    def test_spectrogram_bound(self):
        with self.assertRaises(ValueError):time_frequency(np.ones(16),40,0)
    def test_window_ratio(self):
        a=phase_windows([0,2,0,2,0,4,0,4],4,(0,4),(4,8));self.assertAlmostEqual(a["p_over_s"],.5)
    def test_window_zero(self):self.assertIsNone(phase_windows([0,2,0,2,1,1,1,1],4,(0,4),(4,8))["p_over_s"])
    def test_window_overlap(self):
        with self.assertRaises(ValueError):phase_windows(np.ones(16),4,(0,10),(9,16))
    def test_window_invalid(self):
        with self.assertRaises(ValueError):phase_windows(np.ones(16),4,(0,1),(9,16))
    def test_trace_rows(self):self.assertEqual(station_comparison([archived_trace()])[0]["samples"],4800)
    def test_mseed(self):
        t=import_traces((ROOT/"data/seismic_v10d/snapshots/anmo_historical.mseed").read_bytes(),"MiniSEED 2");self.assertEqual(len(t),1)
    def test_csv(self):
        h="station_id,channel,timestamp_utc,value,unit\n"
        raw=(h+"".join(f"TEST,BHZ,2025-01-01T00:00:{i:02d}Z,{i},counts\n" for i in range(8))).encode()
        self.assertEqual(import_traces(raw,"CSV")[0]["fs"],1)
    def test_csv_irregular(self):
        h="station_id,channel,timestamp_utc,value,unit\n"
        raw=(h+"".join(f"TEST,BHZ,2025-01-01T00:00:{i:02d}Z,{i},counts\n" for i in [0,1,2,3,4,5,6,8])).encode()
        with self.assertRaises(ValueError):import_traces(raw,"CSV")
    def test_unsupported(self):
        with self.assertRaises(ValueError):import_traces(b"abc","PDF")
class Review(unittest.TestCase):
    def test_tensor(self):np.testing.assert_allclose(tensor_components([2,-2,0,0,0,0]),[1,-1,0,0,0,0])
    def test_tensor_zero(self):
        with self.assertRaises(ValueError):tensor_components([0]*6)
    def test_tensor_shape(self):
        with self.assertRaises(ValueError):tensor_components([1,2])
    def test_tensor_nan(self):
        with self.assertRaises(ValueError):tensor_components([1,2,3,4,5,float("nan")])
    def test_checklist_empty(self):self.assertEqual(assessment({k:STATES[0] for k,_ in CHECKS})["documents_reported"],0)
    def test_checklist_all(self):self.assertEqual(assessment({k:STATES[-1] for k,_ in CHECKS})["physical_source"],"Not independently established")
    def test_checklist_bad(self):
        with self.assertRaises(ValueError):assessment({})
    def test_module_ids(self):self.assertEqual([x[0] for x in MODULES],[f"SM{i:03d}" for i in range(1,16)])
    def test_kmz(self):
        with zipfile.ZipFile(ROOT/"google_earth/seismic_mining/mining_evidence_review.kmz") as f:
            self.assertIsNone(f.testzip());r=ET.fromstring(f.read("doc.kml"))
            self.assertEqual(len(r.findall(f".//{{{NS}}}Folder")),15)
            self.assertEqual(len(r.findall(f".//{{{NS}}}ScreenOverlay")),4)
            self.assertTrue(all(i.text in f.namelist() for i in r.findall(f".//{{{NS}}}href")))
    def test_kml_sites(self):
        r=ET.fromstring(user_sites_kml(bulletin()[0],site_points(mining_records(csv_record()))))
        self.assertEqual(len(r.findall(f".//{{{NS}}}Placemark")),2)
    def test_kmz_no_private_data(self):
        with zipfile.ZipFile(ROOT/"google_earth/seismic_mining/mining_evidence_review.kmz") as f:self.assertNotIn(b"TEST-ONLY",f.read("doc.kml"))
if __name__=="__main__":unittest.main()
