import unittest, tempfile, json, xml.etree.ElementTree as ET
from pathlib import Path
from datetime import datetime, timedelta, timezone
from live_engine.landfall_v19a.engine import Fix, Land, crossings, parse_tracks, interpolate, records_csv
from live_engine.landfall_v19a.export import kml_track, NS
from live_engine.landfall_v19a.snapshot import save_bundle,load_bundle

BASE=Path(__file__).resolve().parents[1]
T=datetime(2020,1,1,tzinfo=timezone.utc)
def rect(x1,y1,x2,y2):
    return [[x1,y1],[x2,y1],[x2,y2],[x1,y2],[x1,y1]]
def polygon(*rings):
    return {"type":"Polygon","coordinates":list(rings)}
def fix(lon,h=0,lat=0,**kw):
    return Fix("A","Test","DEMO",T+timedelta(hours=h),lat,lon,**kw)
def ib(rows):
    return "SID,NAME,BASIN,ISO_TIME,LAT,LON,WMO_WIND,WMO_PRES,WMO_AGENCY,TRACK_TYPE\n,, , ,degrees_north,degrees_east,kt,mb,,\n"+rows
def normal(rows):
    return "sid,time_utc,lat,lon,kind,source,issue_utc,uncertainty_km\n"+rows
class TestLandfall(unittest.TestCase):
    def setUp(self): self.land=Land(polygon(rect(1,-2,3,2)))
    def test_straight_crossing(self):
        e,s=crossings([fix(0),fix(2,6)],self.land)
        self.assertEqual((len(e),s),(1,0));self.assertAlmostEqual(e[0].lon,1,places=5)
        self.assertAlmostEqual((e[0].time-T).total_seconds(),10800,places=1)
    def test_offshore(self):
        self.assertEqual(crossings([fix(-3),fix(-1,3)],self.land)[0],[])
    def test_outgoing(self):
        self.assertEqual(crossings([fix(2),fix(0,6)],self.land)[0],[])
    def test_two_crossings(self):
        land=Land({"type":"MultiPolygon","coordinates":[[rect(1,-1,2,1)],[rect(3,-1,4,1)]]})
        self.assertEqual(len(crossings([fix(0),fix(5,8)],land)[0]),2)
    def test_dateline(self):
        a,b=fix(179),fix(-179,6)
        lat,lon=interpolate(a,b,.5);self.assertAlmostEqual(abs(lon),180)
        land=Land(polygon(rect(-180,-5,-178,5)))
        e,s=crossings([a,b],land);self.assertEqual(len(e),1);self.assertAlmostEqual(abs(e[0].lon),180,places=4)
    def test_gap(self):
        self.assertEqual(crossings([fix(0),fix(2,13)],self.land),([],1))
    def test_hole(self):
        land=Land(polygon(rect(0,-4,4,4),rect(1,-1,3,1)))
        self.assertFalse(land.contains(0,2));self.assertTrue(land.contains(2,2))
    def test_region(self):
        reg=Land({"type":"Feature","properties":{"NAME_1":"Test State"},"geometry":polygon(rect(1,-2,3,2))})
        self.assertEqual(crossings([fix(0),fix(2,6)],self.land,regions=reg)[0][0].region,"Test State")
    def test_ibtracs(self):
        tracks,bad=parse_tracks(ib("A,TEST,NI,2020-01-01 00:00:00,0,0,40,990,IMD,MAIN\nA,TEST,NI,2020-01-01 06:00:00,0,2,,,IMD,PROVISIONAL\nA,TEST,NI,2020-01-01 03:00:00,0,1,41,980,IMD,spur\n"))
        self.assertEqual(bad,0)
        fixes=list(tracks.values())[0];self.assertEqual(len(fixes),2)
        self.assertIsNone(fixes[1].wind_kt);self.assertEqual(fixes[1].track_type,"provisional")
    def test_conflicts(self):
        tracks,bad=parse_tracks(ib("A,T,NI,2020-01-01 00:00:00,0,0,40,990,IMD,MAIN\nA,T,NI,2020-01-01 00:00:00,0,1,40,990,IMD,MAIN\n"))
        self.assertEqual((tracks,bad),({},2))
    def test_bad_coordinates(self):
        t,b=parse_tracks(normal("A,2020-01-01T00:00:00Z,nan,0,observed,Test,,\nA,2020-01-01T00:00:00Z,0,800,observed,Test,,\n"),"normalized")
        self.assertEqual((t,b),({},2))
    def test_forecast_issue(self):
        t,b=parse_tracks(normal("A,2020-01-01T06:00:00Z,0,2,forecast,Test,2020-01-01T00:00:00Z,30\nA,2020-01-01T06:00:00Z,0,2,forecast,Test,2020-01-01T08:00:00Z,30\nA,2020-01-01T06:00:00Z,0,2,forecast,Test,,30\n"),"normalized")
        self.assertEqual((len(t),b),(1,2))
    def test_forecast_uncertainty(self):
        a=fix(0,kind="forecast",issue=T,uncertainty_km=25,wind_kt=40,pressure_hpa=1000)
        b=fix(2,6,kind="forecast",issue=T,uncertainty_km=50,wind_kt=60,pressure_hpa=980)
        e,_=crossings([a,b],self.land);self.assertEqual(e[0].uncertainty_km,50)
        self.assertAlmostEqual(e[0].wind_kt,50,places=4)
        self.assertAlmostEqual(e[0].pressure_hpa,990,places=4)
    def test_snapshot_corruption(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            b=ib("A,T,NI,2020-01-01 00:00:00,0,0,40,990,IMD,MAIN\n").encode()
            m=save_bundle(root,"recent",b,"fixture"); self.assertEqual(load_bundle(root,"recent")[0],b)
            (root/"recent.csv").write_bytes(b+b"x")
            with self.assertRaisesRegex(ValueError,"checksum"):load_bundle(root,"recent")
    def test_empty_active_and_invalid(self):
        with tempfile.TemporaryDirectory() as d:
            m=save_bundle(d,"active",ib("").encode(),"fixture");self.assertEqual(m["track_count"],0)
            with self.assertRaises(ValueError):save_bundle(d,"active",b"HTML error","fixture")
            self.assertEqual(load_bundle(d,"active")[1]["track_count"],0)
    def test_kml(self):
        fixes=[fix(0),fix(2,6)]
        e,_=crossings(fixes,self.land)
        xml=ET.fromstring(kml_track(fixes,e))
        self.assertEqual(len(xml.findall(".//{"+NS+"}Point")),3)
        self.assertEqual(len(xml.findall(".//{"+NS+"}LineString")),1)
        self.assertIn("Estimated",kml_track(fixes,e).decode())
        self.assertIn("start_utc",records_csv([e[0].record()]))
    def test_demo(self):
        d=BASE/"data/cyclone_landfall/demo"
        ts,_=parse_tracks((d/"demo_tracks.csv").read_text(),"normalized")
        land=Land(json.loads((d/"demo_land.geojson").read_text()))
        fixes=list(ts.values())[0];e,_=crossings(fixes,land)
        self.assertEqual(len(e),1);self.assertEqual(e[0].kind,"synthetic")
    def test_mask_invalid(self):
        with self.assertRaises(ValueError):Land(polygon([[179,0],[-179,0],[-179,1],[179,1],[179,0]]))
        with self.assertRaises(ValueError):Land(polygon([[0,0],[1,0],[1,1],[0,1]]))
if __name__=="__main__":unittest.main()
