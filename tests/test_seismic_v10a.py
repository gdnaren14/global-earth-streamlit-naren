import unittest, math
from datetime import datetime,timedelta
from unittest.mock import patch
from xml.etree import ElementTree as ET
from live_engine.seismic_v10a.core import *
from live_engine.seismic_v10a.providers import parse_usgs,line_features,fetch_plates,fetch,bundled_plates,parse_manual_catalogue
from live_engine.seismic_v10a.kml import make_kml,NS

T0=datetime(2026,12,20,10,0,tzinfo=UTC)
MS=int(T0.timestamp()*1000)
def feature(id="synthetic",**props):
    p={"type":"earthquake","time":MS,"updated":MS,"mag":3.0,"magType":"ml","place":"SYNTHETIC fixture"}
    p.update(props)
    return {"id":id,"geometry":{"type":"Point","coordinates":[75.8,13.0,5]},"properties":p}
def collection(*fs):return {"type":"FeatureCollection","metadata":{"generated":MS},"features":list(fs)}
class Tests(unittest.TestCase):
    def test_ml(self): self.assertAlmostEqual(magnitude_ml(1,.001),3)
    def test_ml_negative(self): self.assertEqual(magnitude_ml(.01,1),-2)
    def test_ml_correction(self): self.assertAlmostEqual(magnitude_ml(1,.1,.2),1.2)
    def test_ml_invalid(self):
        for a,b in [(0,1),(1,0),(-1,1),(1,float("nan"))]:
            with self.assertRaises(ValueError): magnitude_ml(a,b)
    def test_mw(self):self.assertAlmostEqual(magnitude_mw(10**15.1),4)
    def test_mw_invalid(self):
        with self.assertRaises(ValueError):magnitude_mw(0)
    def test_ratio(self):self.assertEqual(relative_amplitude(4,5),10)
    def test_distance(self):
        self.assertAlmostEqual(distance((0,0),(0,1)),111.195,places=2)
        self.assertEqual(distance(REGION,REGION),0)
    def test_area(self):self.assertAlmostEqual(cell_area(10,70,10),1192786,delta=10)
    def test_parse(self):
        rows,t,n=parse_usgs(collection(feature()))
        self.assertEqual(rows[0]["mag_type"],"ml")
        self.assertEqual(rows[0]["time_utc"],iso(T0))
        self.assertEqual(n,0)
    def test_duplicate(self):
        r,_,_=parse_usgs(collection(feature(),feature(updated=MS+1000,mag=3.5)))
        self.assertEqual(len(r),1);self.assertEqual(r[0]["mag"],3.5)
    def test_missing_magnitude(self):
        r,_,_=parse_usgs(collection(feature(mag=None,magType=None)))
        self.assertIsNone(r[0]["mag"]);self.assertEqual(r[0]["mag_type"],"unspecified")
    def test_non_earthquake(self):
        r,_,_=parse_usgs(collection(feature(type="quarry blast")))
        self.assertEqual(r,[])
    def test_invalid(self):
        f=feature();f["geometry"]["coordinates"][1]=92
        r,_,n=parse_usgs(collection(f));self.assertEqual((r,n),([],1))
    def test_empty_success(self):
        self.assertEqual(parse_usgs(collection())[0],[])
    def test_bad_payload(self):
        with self.assertRaises(ValueError):parse_usgs({"error":"offline"})
    def test_selection(self):
        r,_,_=parse_usgs(collection(feature()))
        self.assertEqual(len(select(r,REGION,25,T0-timedelta(days=1),T0,2)),1)
        self.assertEqual(select(r,REGION,25,T0-timedelta(days=1),T0,4),[])
    def test_window(self):
        s,e=bounds("Today (IST)",T0)
        self.assertEqual(s.hour,18);self.assertEqual(s.minute,30);self.assertEqual(e,T0)
    def test_density(self):
        r,_,_=parse_usgs(collection(feature("a"),feature("b")))
        c=density(r,.25)
        self.assertEqual(len(c),1);self.assertEqual(c[0]["count"],2)
        self.assertGreater(c[0]["per_million_km2"],0)
    def test_line_geojson(self):
        obj={"type":"FeatureCollection","features":[{"properties":{"NAME":"fixture"},"geometry":{"type":"MultiLineString","coordinates":[[[75,13],[76,14]],[[77,13],[77,14]]]}}]}
        self.assertEqual(len(line_features(obj)),2)
        with patch("live_engine.seismic_v10a.providers.get_json",return_value=obj):
            self.assertEqual(len(fetch_plates()),4)
    def test_invalid_geometry(self):
        obj={"type":"FeatureCollection","features":[{"geometry":{"type":"LineString","coordinates":[[300,10],[2,3]]}}]}
        with self.assertRaises(ValueError):line_features(obj)
    def test_kml(self):
        r,_,_=parse_usgs(collection(feature()))
        root=ET.fromstring(make_kml(r,cells=density(r),description="Synthetic fixture"))
        ns={"k":NS}
        self.assertEqual(len(root.findall(".//k:Placemark",ns)),5)
        self.assertEqual(len(root.findall(".//k:TimeStamp",ns)),1)
        self.assertIn("Synthetic",root.find(".//k:Document/k:description",ns).text)
    def test_mock_fetch(self):
        with patch("live_engine.seismic_v10a.providers.get_json",return_value=collection(feature())):
            self.assertEqual(fetch("all_day")["events"][0]["id"],"synthetic")
    def test_transport_failure(self):
        with patch("live_engine.seismic_v10a.providers.get_json",side_effect=TimeoutError):
            with self.assertRaises(TimeoutError):fetch("all_day")
    def test_bundled_plate_geometry(self):
        lines=bundled_plates()
        self.assertGreater(len(lines),10)
        self.assertTrue(all(len(coords)>=2 for _,coords in lines))
    def test_import_manual(self):
        h="event_id,time_utc,latitude,longitude,depth_km,magnitude,magnitude_type,place,source_url\n"
        r=parse_manual_catalogue(h+"fixture,2026-12-20T15:30:00+05:30,13,75.8,5,2.0,,Synthetic,https://example.org/fixture\n")
        self.assertEqual(r[0]["time_utc"],iso(T0))
        self.assertIn("not verified",r[0]["source"])
        self.assertEqual(r[0]["mag_type"],"unspecified")
    def test_import_reject_invalid(self):
        h="event_id,time_utc,latitude,longitude,depth_km,magnitude,magnitude_type,place,source_url\n"
        with self.assertRaises(ValueError):
            parse_manual_catalogue(h+"fixture,2026-12-20T15:30:00,13,75.8,5,2,ml,Synthetic,https://example.org/fixture\n")
if __name__=="__main__": unittest.main()
