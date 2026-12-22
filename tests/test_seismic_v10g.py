import unittest,tempfile,sqlite3,shutil,xml.etree.ElementTree as ET
from pathlib import Path
import numpy as np
from live_engine.seismic_v10g.quality import continuity,receipt_order,health,waveform_spectrum,timed_read
from live_engine.seismic_v10g.evidence import clock_rows,calibration_rows,stamp
from live_engine.seismic_v10g.archive import audit,backup,restore,preview,prune
from live_engine.seismic_v10g.demo import demo_client,FIX,NOW
from live_engine.seismic_v10g.exports import quality_kml,metrics_csv
from live_engine.seismic_v10f.store import Store
from live_engine.seismic_v10f.schema import iso

def packet(t,x=None,rate=1.):
    return dict(stream_id="XX.TEST.00.HNZ",source_kind="synthetic_acceleration",units="m/s²",rate_hz=rate,t=list(t),x=list(t if x is None else x))

class QualityTests(unittest.TestCase):
    def test_complete(self):
        q=continuity([packet([1000,1001,1002])]);self.assertEqual(q["coverage_pct"],100);self.assertEqual(q["missing_samples"],0)
    def test_one_gap(self):
        q=continuity([packet([1000,1001,1004])]);self.assertEqual(q["missing_samples"],2);self.assertEqual(q["gap_count"],1);self.assertEqual(q["gaps"][0]["end_utc_epoch"],1003)
    def test_between_windows(self):
        q=continuity([packet([1,2]),packet([5,6])]);self.assertEqual(q["expected_samples"],6);self.assertEqual(q["missing_samples"],2)
    def test_overlap_dedup(self):
        q=continuity([packet([1,2,3]),packet([2,3,4])]);self.assertEqual(q["overlap_samples"],2);self.assertEqual(q["unique_samples"],4);self.assertEqual(q["missing_samples"],0)
    def test_overlap_conflict(self):
        q=continuity([packet([1,2,3]),packet([2,3,4],[8,3,4])]);self.assertEqual(q["conflict_ticks"],1)
    def test_gaps_recovered(self):
        q=continuity([packet([1,2,5,6]),packet([3,4])]);self.assertEqual(q["missing_samples"],0)
    def test_wrong_rate(self):
        with self.assertRaises(ValueError):continuity([packet([1,2]),packet([1,2],rate=2)])
    def test_wrong_stream(self):
        with self.assertRaises(ValueError):continuity([packet([1,2]),dict(packet([2,3]),stream_id="XX.ABC.00.HNZ")])
    def test_wrong_units(self):
        with self.assertRaises(ValueError):continuity([packet([1,2]),dict(packet([1,2]),units="counts")])
    def test_off_grid(self):
        with self.assertRaises(ValueError):continuity([packet([1,2]),packet([2.2,3.2])])
    def test_empty(self):
        with self.assertRaises(ValueError):continuity([])
    def test_invalid_times(self):
        with self.assertRaises(ValueError):continuity([packet([1,1])])
    def test_invalid_values(self):
        with self.assertRaises(ValueError):continuity([packet([1,2],[1,float("nan")])])
    def test_window_limit(self):
        with self.assertRaises(ValueError):continuity([packet([1,2])]*9)
    def test_demo_chik(self):
        d=demo_client();q=continuity([d.waveform("DEMO-CHIKKAMAGALURU",r["packet_id"])["packet"] for r in d.history("DEMO-CHIKKAMAGALURU")])
        self.assertEqual((q["missing_samples"],q["overlap_samples"],q["unique_samples"]),(20,100,1180))
    def test_receipt_order(self):
        d=demo_client();q=receipt_order(d.history("DEMO-CHIKKAMAGALURU"));self.assertEqual(sum(r["archive_out_of_order"] is True for r in q),1)
    def test_receipt_ties(self):
        q=receipt_order([dict(packet_id="a",received=50,sample_start=4,sample_end=5),dict(packet_id="b",received=50,sample_start=1,sample_end=2)])
        self.assertTrue(all(r["receipt_tie"] and r["archive_out_of_order"] is None for r in q))
    def test_spectrum_peak(self):
        t=np.arange(512)/64;w=packet((t+1000).tolist(),np.sin(2*np.pi*8*t).tolist(),64.)
        p=waveform_spectrum(w);self.assertAlmostEqual(p["frequency_hz"][np.argmax(p["psd"])],8.)
    def test_spectrum_gap(self):
        t=np.r_[np.arange(40),np.arange(50,130)];p=waveform_spectrum(packet(t.tolist(),np.sin(t).tolist()))
        self.assertEqual((p["segment_samples"],p["excluded_samples"]),(80,40))
    def test_spectrum_short(self):
        with self.assertRaises(ValueError):waveform_spectrum(packet([1,2,3]))
    def test_health_demo(self):
        r=demo_client().stations()["stations"][0];self.assertEqual(health(r)["overall"],"demonstration / historical")
    def test_health_clock(self):
        r=dict(station_id="X",source_kind="seedlink_capture",enabled=True,heartbeat_age_s=-1,sample_age_s=5,receipt_age_s=0)
        self.assertEqual(health(r)["heartbeat_status"],"clock inconsistency")
    def test_health_unknown(self):
        r=dict(station_id="X",source_kind="seedlink_capture",enabled=True,heartbeat_age_s=None,sample_age_s=None,receipt_age_s=None)
        self.assertEqual(health(r)["overall"],"review required")
    def test_health_recent(self):
        r=dict(station_id="X",source_kind="seedlink_capture",enabled=True,heartbeat_age_s=1,sample_age_s=5,receipt_age_s=0)
        self.assertIn("unverified",health(r)["overall"])
    def test_health_disabled(self):
        r=dict(station_id="X",source_kind="seedlink_capture",enabled=False,heartbeat_age_s=1,sample_age_s=5,receipt_age_s=0)
        self.assertEqual(health(r)["overall"],"disabled")
    def test_rtt(self):
        self.assertTrue(all(r["ok"] for r in timed_read(demo_client(),2)))
    def test_rtt_error(self):
        self.assertFalse(timed_read(None,1)[0]["ok"])
    def test_rtt_limit(self):
        with self.assertRaises(ValueError):timed_read(None,6)

class EvidenceTests(unittest.TestCase):
    def setUp(self):self.clock=(FIX/"synthetic_clock_evidence.csv").read_bytes();self.cal=(FIX/"synthetic_calibration_registry.csv").read_bytes()
    def test_clock_fixture(self):
        r=clock_rows(self.clock,NOW,True);self.assertEqual([x["status"] for x in r],["within selected tolerance (declared)","review offset/uncertainty","stale evidence"])
    def test_clock_future(self):self.assertTrue(all(r["status"]=="future timestamp" for r in clock_rows(self.clock,NOW-10000)))
    def test_clock_provenance(self):self.assertTrue(all("unverified" in x["provenance"] for x in clock_rows(self.clock,NOW)))
    def test_clock_nan(self):
        with self.assertRaises(ValueError):clock_rows(self.clock.replace(b",0.5,0.2,",b",nan,0.2,"),NOW)
    def test_clock_bad_header(self):
        with self.assertRaises(ValueError):clock_rows(b"station_id,test\nA,B",NOW)
    def test_clock_bad_lock(self):
        with self.assertRaises(ValueError):clock_rows(self.clock.replace(b",locked,",b",nope,",1),NOW)
    def test_clock_no_timezone(self):
        with self.assertRaises(ValueError):stamp("2025-01-01T01:00:00")
    def test_clock_timezone(self):self.assertEqual(stamp("2025-01-01T05:30:00+05:30"),stamp("2025-01-01T00:00:00Z"))
    def test_calibration_fixture(self):self.assertEqual([r["status"] for r in calibration_rows(self.cal,NOW,True)],["within declared interval","expired","within declared interval"])
    def test_calibration_future(self):self.assertEqual(calibration_rows(self.cal,NOW-100000)[0]["status"],"not yet valid")
    def test_calibration_bad_unit(self):
        with self.assertRaises(ValueError):calibration_rows(self.cal.replace("m/s²".encode(),b"bad"),NOW)
    def test_calibration_empty(self):
        with self.assertRaises(ValueError):calibration_rows(b"",NOW)

class ArchiveTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.d=Path(self.tmp.name);self.src=self.d/"source.sqlite";shutil.copyfile(FIX/"quality_demo.sqlite",self.src)
    def tearDown(self):self.tmp.cleanup()
    def test_audit(self):self.assertEqual(audit(self.src)["packets"],8)
    def test_backup(self):
        b=self.d/"backup.sqlite";self.assertEqual(backup(self.src,b),audit(self.src));self.assertTrue(b.is_file())
    def test_backup_no_overwrite(self):
        b=self.d/"backup.sqlite";b.write_bytes(b"old")
        with self.assertRaises(FileExistsError):backup(self.src,b)
        self.assertEqual(b.read_bytes(),b"old")
    def test_sidecars(self):
        b=self.d/"backup.sqlite";p=Path(str(b)+"-wal");p.write_bytes(b"unrelated")
        with self.assertRaises(FileExistsError):backup(self.src,b)
        self.assertEqual(p.read_bytes(),b"unrelated")
    def test_missing_source(self):
        with self.assertRaises(FileNotFoundError):audit(self.d/"missing.sqlite")
    def test_restore_disables(self):
        b=self.d/"restore.sqlite"
        with sqlite3.connect(self.src) as c:c.execute("UPDATE stations SET enabled=1")
        self.assertTrue(restore(self.src,b)["stations_disabled"])
        with sqlite3.connect(b) as c:self.assertEqual(c.execute("SELECT sum(enabled) FROM stations").fetchone()[0],0)
    def test_preview_no_mutation(self):
        q=preview(self.src,NOW+1);self.assertEqual(q["candidates"],4);self.assertEqual(audit(self.src)["packets"],8)
    def test_prune_needs_confirm(self):
        with self.assertRaises(ValueError):prune(self.src,NOW+1,self.d/"backup.sqlite")
    def test_prune_latest(self):
        b=self.d/"backup.sqlite";q=prune(self.src,NOW+1,b,True);self.assertEqual((q["deleted"],q["remaining"]),(4,4));self.assertEqual(audit(b)["packets"],8)
        with sqlite3.connect(self.src) as c:self.assertEqual(c.execute("SELECT count(DISTINCT station_id) FROM packets").fetchone()[0],4)
    def test_prune_backup_fail_rollback(self):
        b=self.d/"backup.sqlite";b.write_bytes(b"already")
        with self.assertRaises(FileExistsError):prune(self.src,NOW+1,b,True)
        self.assertEqual(audit(self.src)["packets"],8)
    def test_tampered_hash(self):
        with sqlite3.connect(self.src) as c:c.execute("UPDATE packets SET summary='{}' WHERE rowid=(SELECT min(rowid) FROM packets)")
        with self.assertRaises(ValueError):audit(self.src)
    def test_wrong_database(self):
        b=self.d/"other.sqlite"
        with sqlite3.connect(b) as c:c.execute("CREATE TABLE foo(x)")
        with self.assertRaises(ValueError):audit(b)
    def test_negative_cutoff(self):
        with self.assertRaises(ValueError):preview(self.src,-1)
    def test_backup_wal(self):
        store=Store(self.src);b=self.d/"copy.sqlite";self.assertEqual(backup(store.path,b)["packets"],8)

class ExportTests(unittest.TestCase):
    def test_kml_optin(self):
        d=demo_client().stations();d["stations"][0]["publish_kml"]=False
        z=ET.fromstring(quality_kml(d["stations"],d["server_time"]));self.assertEqual(len(z.findall(".//{*}Placemark")),3)
    def test_kml_no_credentials(self):
        d=demo_client().stations();data=quality_kml(d["stations"],d["server_time"])
        self.assertNotIn(b"token",data);self.assertIn(b"synthetic_acceleration",data)
    def test_metrics(self):self.assertIn("station_id",metrics_csv([{"station_id":"X","q":1}]))
if __name__=="__main__":unittest.main()
