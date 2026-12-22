import copy
import io
import json
import tempfile
import unittest
from datetime import datetime,timezone,timedelta
from pathlib import Path
from xml.etree import ElementTree as ET
from unittest.mock import Mock,patch
from live_engine.seismic_v10k.catalogue import *
from live_engine.seismic_v10k.waveforms import *
from live_engine.seismic_v10k.exports import archive_kml,latest_kml,NS

END=datetime(2025,1,31,tzinfo=timezone.utc)
PARAMS=query_params(END)
def ms(d):return int(d.timestamp()*1000)
def feature():
    return dict(type="Feature",id="TEST-ONLY",geometry=dict(type="Point",coordinates=[75.5,13,8]),
                properties=dict(type="earthquake",time=ms(END-timedelta(days=1)),updated=ms(END),mag=3,
                magType="ml",place="Synthetic test fixture",status="reviewed"))
def body(features=None,count=True):
    arr=[feature()] if features is None else features
    meta=dict(generated=ms(END),status=200)
    if count:meta["count"]=len(arr)
    return json.dumps(dict(type="FeatureCollection",metadata=meta,features=arr)).encode()
def snap(raw=None):return make_snapshot(body() if raw is None else raw,200,PARAMS,END)
class CatalogueTests(unittest.TestCase):
    def test_query(self):
        self.assertEqual(PARAMS["starttime"],"2025-01-01T00:00:00Z")
        self.assertEqual(PARAMS["eventtype"],"earthquake")
    def test_naive_end(self):
        with self.assertRaises(ValueError):query_params(datetime(2025,1,1))
    def test_parse(self):
        rows,g=parse_geojson(body(),PARAMS);self.assertEqual(rows[0]["id"],"TEST-ONLY");self.assertEqual(g,iso(END))
    def test_missing_count(self):self.assertEqual(len(parse_geojson(body(count=False),PARAMS)[0]),1)
    def test_empty(self):self.assertEqual(parse_geojson(body([]),PARAMS)[0],[])
    def test_empty_no_count(self):self.assertEqual(parse_geojson(body([],False),PARAMS)[0],[])
    def test_empty_204(self):self.assertEqual(make_snapshot(b"",204,PARAMS,END)["events"],[])
    def test_204_body(self):
        with self.assertRaises(ValueError):make_snapshot(b"x",204,PARAMS,END)
    def test_500(self):
        with self.assertRaises(ValueError):make_snapshot(b"",500,PARAMS,END)
    def test_count_mismatch(self):
        x=json.loads(body());x["metadata"]["count"]=99
        with self.assertRaises(ValueError):parse_geojson(json.dumps(x).encode(),PARAMS)
    def test_metadata_status(self):
        x=json.loads(body());x["metadata"]["status"]=500
        with self.assertRaises(ValueError):parse_geojson(json.dumps(x).encode(),PARAMS)
    def test_geojson_not_feature(self):
        with self.assertRaises(ValueError):parse_geojson(b"{}",PARAMS)
    def test_bad_time(self):
        f=feature();f["properties"]["time"]=ms(END+timedelta(days=1))
        with self.assertRaises(ValueError):parse_geojson(body([f]),PARAMS)
    def test_out_of_region(self):
        f=feature();f["geometry"]["coordinates"][0]=100
        with self.assertRaises(ValueError):parse_geojson(body([f]),PARAMS)
    def test_invalid_depth(self):
        f=feature();f["geometry"]["coordinates"][2]=1000
        with self.assertRaises(ValueError):parse_geojson(body([f]),PARAMS)
    def test_invalid_mag(self):
        f=feature();f["properties"]["mag"]="3"
        with self.assertRaises(ValueError):parse_geojson(body([f]),PARAMS)
    def test_null_mag(self):
        f=feature();f["properties"]["mag"]=None
        self.assertIsNone(parse_geojson(body([f]),PARAMS)[0][0]["mag"])
    def test_wrong_type(self):
        f=feature();f["properties"]["type"]="other"
        with self.assertRaises(ValueError):parse_geojson(body([f]),PARAMS)
    def test_duplicate_id(self):
        with self.assertRaises(ValueError):parse_geojson(body([feature(),feature()]),PARAMS)
    def test_too_many_features(self):
        with self.assertRaises(ValueError):parse_geojson(body([feature()]*(LIMIT+1)),PARAMS)
    def test_body_cap(self):
        with self.assertRaises(ValueError):parse_geojson(b"x"*(MAX_BODY+1),PARAMS)
    def test_snapshot_roundtrip(self):self.assertEqual(validate_snapshot(snap()),snap())
    def test_tampered_digest(self):
        s=snap();s["raw_sha256"]="x"
        with self.assertRaises(ValueError):validate_snapshot(s)
    def test_tampered_rows(self):
        s=snap();s["events"][0]["mag"]=5
        with self.assertRaises(ValueError):validate_snapshot(s)
    def test_tampered_params(self):
        s=snap();s["params"]["minlatitude"]=0
        with self.assertRaises(ValueError):validate_snapshot(s)
    def test_invalid_base64(self):
        s=snap();s["raw_base64"]="!?"
        with self.assertRaises(ValueError):validate_snapshot(s)
    def test_atomic_roundtrip(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"latest.json";publish(snap(),p);self.assertEqual(read_latest(p),snap())
    def test_missing_snapshot(self):
        with tempfile.TemporaryDirectory() as d:self.assertIsNone(read_latest(Path(d)/"missing"))
    def test_invalid_preserves_previous(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"latest.json";publish(snap(),p);old=p.read_bytes()
            s=snap();s["raw_sha256"]="x"
            with self.assertRaises(ValueError):publish(s,p)
            self.assertEqual(p.read_bytes(),old)
    def test_fresh(self):self.assertIn("within",freshness(snap(),END))
    def test_stale(self):self.assertIn("Stale",freshness(snap(),END+timedelta(hours=13)))
    def test_future(self):self.assertIn("Clock",freshness(snap(),END-timedelta(hours=1)))
    def test_no_snapshot(self):self.assertIn("No V1.0K",freshness(None,END))
    def test_fetch_mock(self):
        r=Mock();r.status_code=200;r.iter_content.return_value=[body()]
        c=Mock();c.get.return_value.__enter__=Mock(return_value=r);c.get.return_value.__exit__=Mock(return_value=False)
        s=fetch(c,END);self.assertEqual(len(s["events"]),1)
        c.get.assert_called_once();self.assertFalse(c.get.call_args.kwargs["allow_redirects"])
    def test_fetch_error(self):
        r=Mock();r.status_code=503
        c=Mock();c.get.return_value.__enter__=Mock(return_value=r);c.get.return_value.__exit__=Mock(return_value=False)
        with self.assertRaises(ValueError):fetch(c,END)
    def test_archive(self):
        m,r=archive();self.assertIn("retrieved_utc",m);self.assertEqual(len(r),8)
    def test_kml_public_archive(self):
        self.assertEqual(len(ET.fromstring(archive_kml()).findall(f".//{{{NS}}}Placemark")),8)
    def test_kml_empty(self):
        k=latest_kml(make_snapshot(b"",204,PARAMS,END))
        self.assertEqual(len(ET.fromstring(k).findall(f".//{{{NS}}}Placemark")),0)
    def test_kml_fixture(self):
        e=ET.fromstring(latest_kml(snap()));self.assertEqual(e.find(f".//{{{NS}}}coordinates").text,"75.5,13.0,0")

    def test_refresh_command_writes_public_outputs(self):
        from scripts import refresh_seismic_v10k as m
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);sp=root/"snapshot.json"
            with patch.object(m,"ROOT",root),patch.object(m,"fetch",return_value=snap()),patch.object(m,"publish",side_effect=lambda x:publish(x,sp)):
                m.main()
            self.assertEqual(read_latest(sp),snap())
            self.assertTrue((root/"google_earth/seismic_v10k/usgs_regional_latest_snapshot.kml").is_file())
    def test_refresh_command_failure_leaves_outputs(self):
        from scripts import refresh_seismic_v10k as m
        with patch.object(m,"fetch",side_effect=ValueError("bad provider")),patch.object(m,"publish") as p,patch.object(m,"atomic_write") as a:
            with self.assertRaises(ValueError):m.main()
            p.assert_not_called();a.assert_not_called()

class WaveTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        p=ROOT/"data/seismic_v10d/snapshots"
        cls.raw=(p/"anmo_historical.mseed").read_bytes();cls.xml=(p/"anmo_station.xml").read_bytes()
    def test_mseed(self):
        s=parse_mseed(self.raw);self.assertEqual(len(s),1);self.assertEqual(s[0].stats.npts,4800)
    def test_header(self):
        with self.assertRaises(ValueError):parse_mseed(b"X"*100)
    def test_empty_mseed(self):
        with self.assertRaises(ValueError):parse_mseed(b"")
    def test_mseed_limit(self):
        with self.assertRaises(ValueError):parse_mseed(b"x"*(MAX_MSEED+1))
    def test_stationxml(self):self.assertEqual(len(channel_rows(parse_stationxml(self.xml))),1)
    def test_wrong_xml(self):
        with self.assertRaises(ValueError):parse_stationxml(b"<hi/>")
    def test_dtd(self):
        with self.assertRaises(ValueError):parse_stationxml(b'<!DOCTYPE x [<!ENTITY a "b">]><x>&a;</x>')
    def test_xml_cap(self):
        with self.assertRaises(ValueError):parse_stationxml(b"x"*(MAX_XML+1))
    def test_match(self):
        r=metadata_match(parse_mseed(self.raw),parse_stationxml(self.xml))[0]
        self.assertEqual(r["covering_channel_epochs"],1);self.assertTrue(r["declared_rate_matches"]);self.assertTrue(r["response_present"])
    def test_channel_mismatch(self):
        s=parse_mseed(self.raw);s[0].stats.channel="BHN"
        self.assertEqual(metadata_match(s,parse_stationxml(self.xml))[0]["covering_channel_epochs"],0)
    def test_epoch_mismatch(self):
        s=parse_mseed(self.raw);s[0].stats.starttime=UTCDateTime("2010-01-01")
        self.assertEqual(metadata_match(s,parse_stationxml(self.xml))[0]["covering_channel_epochs"],0)
    def test_rate_mismatch(self):
        s=parse_mseed(self.raw);s[0].stats.sampling_rate=20
        self.assertFalse(metadata_match(s,parse_stationxml(self.xml))[0]["declared_rate_matches"])
    def test_raw_unconfirmed(self):
        self.assertIn("unconfirmed",trace_rows(parse_mseed(self.raw))[0]["units"])
    def test_historical_not_case(self):
        self.assertTrue(trace_rows(parse_mseed(self.raw))[0]["start_utc"].startswith("2025-01-01"))
if __name__=="__main__":unittest.main()
