import json,unittest,zipfile,xml.etree.ElementTree as ET
from pathlib import Path
import numpy as np
from live_engine.seismic_mining_v10b.evidence import *
from live_engine.seismic_mining_v10b.response import *
from live_engine.seismic_mining.exports import NS
def enc(d):return json.dumps(d).encode()
def report(**kw):
    return dict(report_id="TEST",issuer="TEST ISSUER",event_reference="TEST CASE",issued_utc="2025-01-01T00:00:00Z",reported_source="undetermined",method="Test only",uncertainty="Unknown",reference="test-document")|kw
def manifest_record(name,kind,raw,**kw):
    return dict(file=name,kind=kind,sha256=digest(raw),issuer="TEST ISSUER",record_reference="TEST-DOC",event_reference="TEST CASE",received_utc="2025-01-01T00:00:00Z")|kw
def manifest(*records,case="TEST CASE"):return enc(dict(case_reference=case,records=list(records)))
def source_bundle(**kw):
    p=enc(report(**kw));return attach(manifest(manifest_record("r.json","source_report",p)),{"r.json":p})
class EvidenceTests(unittest.TestCase):
    def test_template(self):self.assertEqual(parse_manifest((FIXTURES/"manifest_template.json").read_bytes())["records"][0]["kind"],"source_report")
    def test_source_template(self):self.assertEqual(parse_source((FIXTURES/"source_report_template.json").read_bytes())["reported_source"],"undetermined")
    def test_source(self):self.assertEqual(parse_source(enc(report()))["report_id"],"TEST")
    def test_empty_records(self):
        with self.assertRaises(ValueError):parse_manifest(manifest())
    def test_duplicate_key(self):
        with self.assertRaises(ValueError):parse_manifest(b'{"case_reference":"a","case_reference":"b","records":[]}')
    def test_basename(self):
        with self.assertRaises(ValueError):parse_manifest(manifest(manifest_record("../x.json","source_report",b"hi")))
    def test_kind(self):
        with self.assertRaises(ValueError):parse_manifest(manifest(manifest_record("a.xml","source_report",b"hi")))
    def test_hash(self):
        with self.assertRaises(ValueError):parse_manifest(manifest(manifest_record("r.json","source_report",b"hi",sha256="bad")))
    def test_duplicate_file(self):
        x=manifest_record("a.json","source_report",b"a")
        with self.assertRaises(ValueError):parse_manifest(manifest(x,x))
    def test_duplicate_waveforms(self):
        a=manifest_record("a.mseed","waveform",b"a");b=manifest_record("b.mseed","waveform",b"b")
        with self.assertRaises(ValueError):parse_manifest(manifest(a,b))
    def test_timezone(self):
        with self.assertRaises(ValueError):parse_manifest(manifest(manifest_record("a.json","source_report",b"a",received_utc="2025-01-01T00:00:00")))
    def test_source_label(self):
        with self.assertRaises(ValueError):parse_source(enc(report(reported_source="unknown labels")))
    def test_source_bad_date(self):
        with self.assertRaises(ValueError):parse_source(enc(report(issued_utc="yesterday")))
    def test_attach_source(self):self.assertEqual(summary(source_bundle())["source_statement_count"],1)
    def test_blank(self):self.assertEqual(summary(None)["registered_files"],0)
    def test_hash_mismatch(self):
        p=enc(report())
        with self.assertRaises(ValueError):attach(manifest(manifest_record("r.json","source_report",b"other")),{"r.json":p})
    def test_file_missing(self):
        p=enc(report())
        with self.assertRaises(ValueError):attach(manifest(manifest_record("r.json","source_report",p)),{})
    def test_file_extra(self):
        p=enc(report())
        with self.assertRaises(ValueError):attach(manifest(manifest_record("r.json","source_report",p)),{"r.json":p,"extra.json":b"abc"})
    def test_source_ref_mismatch(self):self.assertEqual(summary(source_bundle(event_reference="other"))["source_report_reference_or_issuer_mismatches"],1)
    def test_source_issuer_mismatch(self):self.assertEqual(summary(source_bundle(issuer="other"))["source_report_reference_or_issuer_mismatches"],1)
    def test_case_ref_mismatch(self):
        p=enc(report());r=manifest_record("r.json","source_report",p,event_reference="another")
        self.assertEqual(summary(attach(manifest(r),{"r.json":p}))["declared_event_reference_mismatches"],1)
    def test_disagreement(self):
        a=enc(report(reported_source="natural earthquake"));b=enc(report(report_id="TEST2",reported_source="direct industrial blast"))
        x=attach(manifest(manifest_record("a.json","source_report",a),manifest_record("b.json","source_report",b)),{"a.json":a,"b.json":b})
        self.assertTrue(summary(x)["source_statement_disagreement"]);self.assertEqual(summary(x)["physical_source"],"Not independently established")
    def test_duplicate_report_id(self):
        a=enc(report());m=manifest(manifest_record("a.json","source_report",a),manifest_record("b.json","source_report",a))
        with self.assertRaises(ValueError):attach(m,{"a.json":a,"b.json":a})
    def test_historical_pair_attach(self):
        a=(ARCHIVE/"anmo_historical.mseed").read_bytes();b=(ARCHIVE/"anmo_station.xml").read_bytes()
        m=manifest(manifest_record("a.mseed","waveform",a),manifest_record("b.xml","station_metadata",b))
        x=attach(m,{"a.mseed":a,"b.xml":b});self.assertEqual(summary(x)["registered_files"],2);self.assertEqual(len(entries(x,"waveform")[0][1]),1)
    def test_mining_csv_attach(self):
        a=b"record_id,site_label,latitude,longitude,start_utc,end_utc,record_reference\nSYNTHETIC,TEST,0,0,2025-01-01T00:00:00Z,2025-01-01T00:01:00Z,TEST\n"
        x=attach(manifest(manifest_record("a.csv","mining_activity",a)),{"a.csv":a})
        self.assertEqual(len(entries(x,"mining_activity")[0][1]),1)
    def test_redacted_summary(self):
        x=json.dumps(summary(source_bundle()))
        self.assertNotIn("TEST CASE",x);self.assertNotIn("TEST ISSUER",x);self.assertNotIn("test-document",x)
class ResponseTests(unittest.TestCase):
    def setUp(self):self.s,self.i=historical_pair();self.t=self.s[0]
    def test_match(self):
        r=match(self.s,self.i)[0];self.assertTrue(r["response_present"]);self.assertTrue(r["declared_rate_matches"]);self.assertEqual(r["covering_channel_epochs"],1)
    def test_trace_id(self):self.assertEqual(self.t.id,"IU.ANMO.00.BHZ")
    def test_filter(self):self.assertEqual(validate_filter([.03,.05,7,9],40,4800),(.03,.05,7.,9.))
    def test_filter_nyquist(self):
        with self.assertRaises(ValueError):validate_filter([.03,.05,7,20],40,4800)
    def test_filter_order(self):
        with self.assertRaises(ValueError):validate_filter([.05,.03,7,9],40,4800)
    def test_filter_resolution(self):
        with self.assertRaises(ValueError):validate_filter([.0001,.001,7,9],40,4800)
    def test_filter_nan(self):
        with self.assertRaises(ValueError):validate_filter([.03,float("nan"),7,9],40,4800)
    def test_wrong_channel(self):
        self.t.stats.channel="BHN"
        with self.assertRaises(ValueError):checked_channel(self.t,self.i)
    def test_wrong_rate(self):
        self.t.stats.sampling_rate=20
        with self.assertRaises(ValueError):checked_channel(self.t,self.i)
    def test_epoch(self):
        from obspy import UTCDateTime
        self.i[0][0][0].end_date=UTCDateTime("2024-01-01")
        with self.assertRaises(ValueError):checked_channel(self.t,self.i)
    def test_sensitivity_units(self):
        self.i[0][0][0].response.instrument_sensitivity.input_units="PA"
        with self.assertRaises(ValueError):checked_channel(self.t,self.i)
    def test_missing_stages(self):
        self.i[0][0][0].response.response_stages=[]
        with self.assertRaises(ValueError):checked_channel(self.t,self.i)
    def test_correction(self):
        x=self.t.data.copy();v,m=corrected_velocity(self.t,self.i,(.03,.05,7,9))
        self.assertEqual(len(v.data),4800);self.assertTrue(np.isfinite(v.data).all());self.assertTrue(np.max(abs(v.data))>0);self.assertIn("nominal",m["unit"]);np.testing.assert_array_equal(self.t.data,x)
    def test_short(self):
        self.t.data=self.t.data[:50]
        with self.assertRaises(ValueError):corrected_velocity(self.t,self.i,(.03,.05,7,9))
class Exports(unittest.TestCase):
    def test_kmz(self):
        with zipfile.ZipFile(ROOT/"google_earth/seismic_mining_v10b/regional_evidence_overview.kmz") as z:
            self.assertIsNone(z.testzip());r=ET.fromstring(z.read("doc.kml"))
            self.assertEqual(len(r.findall(f".//{{{NS}}}Folder")),10);self.assertEqual(len(r.findall(f".//{{{NS}}}ScreenOverlay")),1)
            self.assertIn("charts/response.png",z.namelist())
    def test_no_private(self):
        with zipfile.ZipFile(ROOT/"google_earth/seismic_mining_v10b/regional_evidence_overview.kmz") as z:self.assertNotIn(b"TEST CASE",z.read("doc.kml"))
if __name__=="__main__":unittest.main()
