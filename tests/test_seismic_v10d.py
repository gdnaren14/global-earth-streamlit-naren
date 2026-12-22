import unittest
import json
from datetime import datetime,timezone
from unittest.mock import patch
import xml.etree.ElementTree as ET
import numpy as np
from live_engine.seismic_v10d.sources import *
from live_engine.seismic_v10d.waveforms import *
from live_engine.seismic_v10d.catalogue import *
from live_engine.seismic_v10d.exports import kml_points
S=DATA/"snapshots"
def ev(i=1,source="USGS",t="2025-01-01T00:00:00Z",lat=13,lon=76,dep=10):
    return dict(id=str(i),source=source,time_utc=t,lat=lat,lon=lon,depth_km=dep,mag=3,mag_type="ml")
class TestSources(unittest.TestCase):
    def test_station_text(self):
        a=station_rows(b'#Network | Station | Latitude | Longitude | Elevation | SiteName | StartTime | EndTime\nIN|ABC|13|76|50|Example|2020-01-01|\n')
        self.assertEqual(a[0]["start_utc"],"2020-01-01T00:00:00Z")
    def test_station_synthetic(self):
        self.assertEqual(station_rows(b'#Network\nSY|ABC|13|76|0|Synthetic|2020-01-01|\n')[0]["kind"],"synthetic-labelled")
    def test_station_bad_header(self):
        with self.assertRaises(ValueError):station_rows(b"<html>")
    def test_station_range(self):
        with self.assertRaises(ValueError):station_rows(b'#Network\nIN|ABC|95|76|0|A|2020-01-01|\n')
    def test_station_epoch(self):
        with self.assertRaises(ValueError):station_rows(b'#Network\nIN|ABC|13|76|0|A|2020-01-01|2010-01-01\n')
    def test_station_length(self):
        with self.assertRaises(ValueError):station_rows(b'#Network\nIN|ABC|13\n')
    def test_no_station_data(self):self.assertEqual(station_rows(b""),[])
    def test_wave_query(self):
        p=query_params("IU","ANMO","","BHZ","2025-01-01","2025-01-01T00:01:00Z")
        self.assertEqual(p["location"],"--")
    def test_wildcard(self):
        with self.assertRaises(ValueError):query_params("IU","*","00","BHZ","2025-01-01","2025-01-01T00:01:00Z")
    def test_large_window(self):
        with self.assertRaises(ValueError):query_params("IU","ANMO","00","BHZ","2025-01-01","2025-01-02")
    def test_reversed_window(self):
        with self.assertRaises(ValueError):query_params("IU","ANMO","00","BHZ","2025-01-02","2025-01-01")
    def test_future_window(self):
        with self.assertRaises(ValueError):query_params("IU","ANMO","00","BHZ","2150-01-01","2150-01-01T00:00:02Z")
    def test_unsupported_url(self):
        with self.assertRaises(ValueError):get("https://example.org",{})
    def test_stationxml(self):
        a=stationxml((S/"anmo_station.xml").read_bytes());self.assertEqual(a[0]["sample_rate_hz"],40);self.assertGreater(a[0]["response_stages"],0)
    def test_untrusted_xml(self):
        with self.assertRaises(ValueError):stationxml(b'<!DOCTYPE r [<!ENTITY e "bad">]><FDSNStationXML>&e;</FDSNStationXML>')
    def test_wrong_xml(self):
        with self.assertRaises(ValueError):stationxml(b"<wrong/>")
    def test_empty_xml(self):self.assertEqual(stationxml(b""),[])
    def test_event_window_too_long(self):
        with self.assertRaises(ValueError):event_query("1900-01-01","2025-01-01")
    def test_no_events(self):
        with patch("live_engine.seismic_v10d.sources.get",return_value=(b"",{"http_status":204})):
            a,b=event_query();self.assertEqual(a,[]);self.assertFalse(b["partial"])
    def test_bad_wave_format(self):
        with self.assertRaises(ValueError):request_wave({},"exe")
class TestWaveforms(unittest.TestCase):
    def test_reference(self):
        w=geocsv((S/"anmo_historical.csv").read_bytes());self.assertEqual(len(w["x"]),4800);self.assertTrue(quality(w)["timing_contiguous"])
    def test_miniseed_reference(self):
        w=geocsv((S/"anmo_historical.csv").read_bytes());s=assemble_segments(miniseed((S/"anmo_historical.mseed").read_bytes()))
        np.testing.assert_array_equal(w["x"],s["x"]);self.assertLess(np.max(abs(w["t"]-s["t"])),1e-5)
    def test_gap(self):self.assertEqual(quality(trace("X",[0,1,4,5],[1,2,3,4],1))["missing_between_samples"],2)
    def test_duplicate(self):self.assertEqual(quality(trace("X",[0,1,1,2],[1,2,3,4],1))["duplicate_or_reverse_intervals"],1)
    def test_reverse(self):self.assertFalse(quality(trace("X",[0,1,.5,2],[1,2,3,4],1))["timing_contiguous"])
    def test_offgrid(self):self.assertEqual(quality(trace("X",[0,1.2,2.2],[1,2,3],1))["off_grid_intervals"],1)
    def test_flat_run(self):self.assertEqual(quality(trace("X",range(6),[1,1,1,2,2,3],1))["longest_identical_run"],3)
    def test_rms(self):self.assertAlmostEqual(quality(trace("X",[0,1],[-3,3],1))["rms_counts"],3)
    def test_nan(self):
        with self.assertRaises(ValueError):trace("X",[0,1],[1,np.nan],1)
    def test_bad_rate(self):
        with self.assertRaises(ValueError):trace("X",[0,1],[1,2],0)
    def test_short_trace(self):
        with self.assertRaises(ValueError):trace("X",[0],[1],1)
    def test_psd_peak(self):
        f,p=noise_psd(synthetic(),1024);self.assertAlmostEqual(f[np.argmax(p)],1.5,delta=.05)
    def test_psd_gap_rejection(self):
        w=synthetic();w["t"][50:]+=1
        with self.assertRaises(ValueError):noise_psd(w)
    def test_psd_short(self):
        with self.assertRaises(ValueError):noise_psd(trace("X",[0,1],[0,1],1))
    def test_assemble_different(self):
        with self.assertRaises(ValueError):assemble_segments([trace("X",[0,1],[0,1],1),trace("Y",[2,3],[0,1],1)])
    def test_assemble_order(self):
        x=assemble_segments([trace("X",[2,3],[2,3],1),trace("X",[0,1],[0,1],1)])
        np.testing.assert_equal(x["x"],np.arange(4))
    def test_csv_empty(self):
        with self.assertRaises(ValueError):geocsv(b"")
    def test_csv_units(self):
        with self.assertRaises(ValueError):geocsv(b"# field_unit: m/s\nTime,Sample\n")
    def test_csv_multiset(self):
        with self.assertRaises(ValueError):geocsv(b"# SID: X\n# SID: Y\n")
    def test_csv_count(self):
        with self.assertRaises(ValueError):geocsv(b"# SID: X\n# sample_count: 3\n# field_unit: UTC, Counts\nTime,Sample\n2025-01-01T00:00:00Z,1\n")
class TestCatalogue(unittest.TestCase):
    def test_identity(self):self.assertEqual(len(normalize([ev(),ev()])),1)
    def test_updated_revision(self):
        a=ev();b=dict(a,updated_utc="2025-01-02T00:00:00Z",mag=4);self.assertEqual(normalize([b,a])[0]["mag"],4)
    def test_different_source(self):self.assertEqual(len(normalize([ev(),ev(source="NCS")])),2)
    def test_bad_coords(self):
        with self.assertRaises(ValueError):normalize([ev(lat=91)])
    def test_candidate_match(self):self.assertEqual([x["group_size"] for x in candidate_groups([ev(),ev(source="NCS")])],[2,2])
    def test_same_provider_not_merged(self):self.assertEqual(len({x["candidate_group"] for x in candidate_groups([ev(),ev(2)])}),2)
    def test_distinct_depth(self):self.assertEqual(len({x["candidate_group"] for x in candidate_groups([ev(),ev(source="NCS",dep=99)])}),2)
    def test_distinct_time(self):self.assertEqual(len({x["candidate_group"] for x in candidate_groups([ev(),ev(source="NCS",t="2025-01-01T00:02:00Z")])}),2)
    def test_distinct_distance(self):self.assertEqual(len({x["candidate_group"] for x in candidate_groups([ev(),ev(source="NCS",lat=17)])}),2)
    def test_complete_link(self):
        a=ev();b=ev(source="NCS",t="2025-01-01T00:00:30Z");c=ev(source="EMSC",t="2025-01-01T00:01:00Z")
        self.assertEqual(len({x["candidate_group"] for x in candidate_groups([a,b,c])}),2)
    def test_ambiguous(self):
        a=ev(1);b=ev(2);c=ev(source="NCS",t="2025-01-01T00:00:02Z")
        self.assertTrue(any(x["ambiguous"] for x in candidate_groups([a,b,c])))
    def test_clusters_join(self):self.assertEqual([x["cluster_size"] for x in clusters([ev(),ev(2)])],[2,2])
    def test_clusters_separate(self):self.assertEqual(len({x["cluster"] for x in clusters([ev(),ev(2,lat=17)])}),2)
    def test_cross_provider_reject(self):
        with self.assertRaises(ValueError):clusters([ev(),ev(source="NCS")])
    def test_empty_cluster(self):self.assertEqual(clusters([]),[])
    def test_kml_readable(self):
        root=ET.fromstring(kml_points([ev()],"test"));self.assertEqual(len(root.findall(".//{*}Placemark")),1)
        self.assertEqual(root.find(".//{*}altitudeMode").text,"clampToGround")
    def test_kml_synthetic_excluded(self):
        d=archive("stations_regional");root=ET.fromstring(kml_points(d["stations"],"test",True))
        self.assertEqual(len(root.findall(".//{*}Placemark")),sum(x["kind"]=="provider metadata" for x in d["stations"]))
    def test_archive(self):self.assertGreater(len(bundled()[0]),0)
if __name__=="__main__":unittest.main()
