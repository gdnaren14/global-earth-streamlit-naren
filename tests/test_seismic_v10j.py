import copy
import json
import unittest
from datetime import datetime,timezone
from xml.etree import ElementTree as ET
from live_engine.seismic_v10j.evidence import *
from live_engine.seismic_v10j.exports import public_case_kml,NS

def raw(rows): return json.dumps(rows).encode()
class TestReports(unittest.TestCase):
    def setUp(self):self.a,self.b=bundled_reports()
    def test_bulletin_values(self):
        self.assertEqual((self.a["magnitude"],self.a["depth_km"],self.a["latitude"],self.a["longitude"],self.a["review_status"]),(4,5,12.926,75.550,"Reviewed"))
    def test_ist(self):self.assertEqual(report_rows([self.a])[0]["origin_ist"],"2026-12-22T07:20:21+05:30")
    def test_delta_time(self):self.assertEqual(compare(self.a,self.b)["absolute_origin_delta_s"],12)
    def test_delta_mag(self):self.assertEqual(compare(self.a,self.b)["absolute_reported_magnitude_delta"],.1)
    def test_delta_depth(self):self.assertEqual(compare(self.a,self.b)["absolute_reported_depth_delta_km"],0)
    def test_delta_coords(self):self.assertEqual(compare(self.a,self.b)["epicentre_separation_km"],0)
    def test_no_association(self):self.assertEqual(compare(self.a,self.b)["association"],"Not independently established")
    def test_no_mag_comparability(self):self.assertFalse(compare(self.a,self.b)["magnitude_type_comparable"])
    def test_mag_comparability(self):
        self.a["magnitude_type"]=self.b["magnitude_type"]="ML"
        self.assertTrue(compare(self.a,self.b)["magnitude_type_comparable"])
    def test_reviewed_not_classified(self):
        self.assertEqual(summary([self.a])["verified_classification"],"Unestablished")
        self.assertFalse(summary([self.a])["independently_verified"])
    def test_media_claim(self):self.assertIn("Earthquake reported",summary([self.b])["reported_summary"])
    def test_non_earthquake_claim(self):
        self.a["reported_type"]="non-earthquake";self.assertIn("Non-earthquake reported",summary([self.a])["reported_summary"])
    def test_conflict(self):
        self.a["reported_type"]="non-earthquake";self.assertIn("Conflicting",summary([self.a,self.b])["reported_summary"])
    def test_synthetic_exclusion(self):
        self.b["source_kind"]="synthetic";self.assertIn("not specified",summary([self.a,self.b])["reported_summary"])
    def test_authority_upload_unverified(self):
        self.a.update(source_kind="operator_transcribed_authority",reported_type="earthquake")
        self.assertFalse(summary(read_uploaded_reports(raw([self.a])))["independently_verified"])
    def test_user_upload_not_bundled(self):self.assertEqual(read_uploaded_reports(raw([self.a]))[0]["source_kind"],"operator_report")
    def test_duplicate_ids(self):
        with self.assertRaises(ValueError):reports_from_bytes(raw([self.a,self.a]))
    def test_extra_field(self):
        self.a["verified"]=True
        with self.assertRaises(ValueError):reports_from_bytes(raw([self.a]))
    def test_missing_field(self):
        del self.a["notes"]
        with self.assertRaises(ValueError):reports_from_bytes(raw([self.a]))
    def test_duplicate_json_keys(self):
        with self.assertRaises(ValueError):reports_from_bytes(b'[{"id":1,"id":2}]')
    def test_empty(self):
        with self.assertRaises(ValueError):reports_from_bytes(b"[]")
    def test_max_reports(self):
        with self.assertRaises(ValueError):reports_from_bytes(raw([self.a]*21))
    def test_max_bytes(self):
        with self.assertRaises(ValueError):reports_from_bytes(b"x"*(MAX_REPORT_BYTES+1))
    def test_bad_type(self):
        self.a["reported_type"]="verified blast"
        with self.assertRaises(ValueError):validate_report(self.a)
    def test_bad_source_kind(self):
        self.a["source_kind"]="authenticated_authority"
        with self.assertRaises(ValueError):validate_report(self.a)
    def test_bad_url(self):
        for url in ["http://example.com","https://name:secret@example.com","file:///tmp/file"]:
            with self.subTest(url=url):
                self.a["source_url"]=url
                with self.assertRaises(ValueError):validate_report(self.a)
    def test_bounds(self):
        for k,v in [("latitude",91),("longitude",-181),("depth_km",-1),("magnitude",float("nan")),("magnitude",True),("latitude",10**400)]:
            with self.subTest(k=k,v=str(v)[:10]):
                r={**self.a,k:v}
                with self.assertRaises(ValueError):validate_report(r)
    def test_bad_timezone(self):
        for t in ["2026-12-22T01:50:21","2026-02-30T00:00:00Z","2026-12-22"]:
            with self.subTest(t=t):
                with self.assertRaises(ValueError):utc(t)
    def test_utc_conversion(self):self.assertEqual(iso(utc("2026-12-22T07:20:21+05:30")),self.a["origin_utc"])
    def test_hash(self):self.assertEqual(digest(b"abc"),"ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad")
    def test_template(self):self.assertEqual(reports_from_bytes((FIXTURES/"report_template.json").read_bytes())[0]["source_kind"],"synthetic")

class TestWave(unittest.TestCase):
    h="station_id,channel,timestamp_utc,value,unit\n"
    r="A,Z,2025-01-01T00:00:00Z,2,counts\n"
    def parse(self,s):return waveform_from_bytes((self.h+s).encode())
    def test_synthetic_trace_count(self):self.assertEqual(len(waveform_from_bytes((FIXTURES/"synthetic_waveform_schema.csv").read_bytes())),3)
    def test_synthetic_sample_count(self):self.assertEqual(sum(coverage(t)["samples"] for t in waveform_from_bytes((FIXTURES/"synthetic_waveform_schema.csv").read_bytes())),235)
    def test_synthetic_gap(self):
        t=waveform_from_bytes((FIXTURES/"synthetic_waveform_schema.csv").read_bytes())[1]
        self.assertEqual(coverage(t)["intervals_over_1_5x_median"],1)
    def test_single_sample(self):self.assertIsNone(coverage(self.parse(self.r)[0])["median_interval_s"])
    def test_sorted(self):
        t=self.parse(self.r.replace("00:00:00","00:00:01")+self.r)[0]
        self.assertEqual(t["samples"][0][0],utc("2025-01-01T00:00:00Z"))
    def test_duplicates(self):
        with self.assertRaises(ValueError):self.parse(self.r+self.r)
    def test_inconsistent_units(self):
        with self.assertRaises(ValueError):self.parse(self.r+self.r.replace("00:00:00","00:00:01").replace("counts","m"))
    def test_nonfinite(self):
        with self.assertRaises(ValueError):self.parse(self.r.replace(",2,",",nan,"))
    def test_missing_timezone(self):
        with self.assertRaises(ValueError):self.parse(self.r.replace("Z,2"," ,2"))
    def test_invalid_unit(self):
        with self.assertRaises(ValueError):self.parse(self.r.replace("counts","unknown"))
    def test_extra_columns(self):
        with self.assertRaises(ValueError):self.parse(self.r.strip()+",extra\n")
    def test_empty_csv(self):
        with self.assertRaises(ValueError):self.parse("")
    def test_header(self):
        with self.assertRaises(ValueError):waveform_from_bytes(b"a,b,c\n1,2,3\n")
    def test_trace_cap(self):
        with self.assertRaises(ValueError):self.parse("".join(self.r.replace("A,",f"{i},") for i in range(13)))
    def test_byte_cap(self):
        with self.assertRaises(ValueError):waveform_from_bytes(b"x"*(MAX_WAVE_BYTES+1))
    def test_no_event_in_synthetic(self):
        for t in waveform_from_bytes((FIXTURES/"synthetic_waveform_schema.csv").read_bytes()):
            self.assertEqual(t["samples"][0][0].year,2025)
            self.assertTrue(t["station_id"].startswith("DEMO"))

class TestExport(unittest.TestCase):
    def test_kml_coords(self):
        root=ET.fromstring(public_case_kml());self.assertEqual(root.find(f".//{{{NS}}}coordinates").text,"75.55,12.926,0")
    def test_kml_zero_altitude(self):self.assertTrue(ET.fromstring(public_case_kml()).find(f".//{{{NS}}}coordinates").text.endswith(",0"))
    def test_kml_provenance(self):self.assertIn(b"independent verification pending",public_case_kml())
    def test_kml_time(self):self.assertEqual(ET.fromstring(public_case_kml()).find(f".//{{{NS}}}when").text,"2026-12-22T01:50:21Z")
    def test_kml_one_point(self):self.assertEqual(len(ET.fromstring(public_case_kml()).findall(f".//{{{NS}}}Placemark")),1)
    def test_kml_matches(self):self.assertEqual(public_case_kml(),(ROOT/"google_earth/seismic_v10j/dakshina_kannada_reported_event.kml").read_bytes())

if __name__=="__main__":unittest.main()
