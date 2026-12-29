import unittest, json, math, hashlib
from datetime import datetime,timezone,timedelta
from io import BytesIO
from zipfile import ZipFile
from unittest.mock import patch
from xml.etree import ElementTree as ET
from pathlib import Path
from live_engine.coastal_v10a import coastline as c,providers as p,analysis as a,maps,kml

def sample(kind="weather",key="precipitation",values=(1.,2.,3.),interval="hourly",unit="mm",times=None):
    if times is None:times=[f"2025-06-01T{i:02d}:00" for i in range(len(values))]
    return dict(latitude=12.9,longitude=74.9,utc_offset_seconds=0,**{interval:{"time":times,key:list(values)},interval+"_units":{key:unit}})
def s(**kw):
    raw=sample(**kw);kind=kw.get("kind","weather");key=kw.get("key","precipitation");interval=kw.get("interval","hourly")
    return p.parse_series(raw,kind,interval,[key],(12.91,74.85))
class TestCoast(unittest.TestCase):
    def test_real_coast(self):
        self.assertEqual(len(c.lines()),134);self.assertEqual(len(c.segments()),4994)
    def test_file_hash(self):
        expected=(c.DATA.parent/"SHA256SUMS").read_text().split()[0]
        self.assertEqual(hashlib.sha256(c.DATA.read_bytes()).hexdigest(),expected)
    def test_extra_datasets(self):
        self.assertEqual(len(c.lines(50)),1429)
        self.assertEqual(len(c.segments(50)),58987)
        self.assertEqual(len(c.rivers()),895)
        self.assertEqual(len(json.loads(c.LAND_DATA.read_bytes())["features"]),1420)
    def test_all_data_hashes(self):
        for line in (c.DATA.parent/"SHA256SUMS").read_text().splitlines():
            expected,path=line.split()
            self.assertEqual(hashlib.sha256((c.DATA.parent/Path(path).name).read_bytes()).hexdigest(),expected)
    def test_50m_distance_at_vertex(self):
        x,y=c.lines(50)[0][0];self.assertLess(c.distance_km(y,x,50),1e-6)
    def test_coords_invalid(self):
        for xy in ((91,0),(0,-181),(float("nan"),1),(1,float("inf"))):
            with self.assertRaises(ValueError):c.coords(*xy)
    def test_equator_distance(self):
        self.assertAlmostEqual(c.haversine(0,0,0,1),111.19508,4)
    def test_dateline(self):
        self.assertAlmostEqual(c.haversine(0,179.5,0,-179.5),111.19508,4)
    def test_arc_projection(self):
        self.assertAlmostEqual(c.R*c.segment_distance(c.vector(1,0),c.vector(0,-2),c.vector(0,2)),111.19508,4)
    def test_arc_endpoint(self):
        self.assertAlmostEqual(c.segment_distance(c.vector(0,3),c.vector(0,-2),c.vector(0,2))*c.R,111.19508,4)
    def test_vectorized_distance(self):
        for lat,lon in [(12.91,74.85),(0,179.9),(-30,142),(89,0)]:
            ref=c.R*min(c.segment_distance(c.vector(lat,lon),x,y) for x,y in c.segments())
            self.assertAlmostEqual(c.distance_km(lat,lon),ref,6)
    def test_coast_vertex(self):
        x,y=c.lines()[0][0];self.assertLess(c.distance_km(y,x),1e-6)
class TestSeries(unittest.TestCase):
    def test_api_parameters(self):
        q,i=p.params("weather",[(12,75),(14,74)],["precipitation","wind_speed_10m"],3,1)
        self.assertEqual(q["latitude"],"12.0,14.0");self.assertEqual(q["timezone"],"GMT");self.assertEqual(i,"hourly");self.assertEqual(q["past_days"],1)
    def test_marine_parameters(self):
        q,i=p.params("marine",[(12,74)],["wave_height"]);self.assertEqual(q["cell_selection"],"sea");self.assertEqual(i,"hourly")
    def test_river_parameters(self):
        q,i=p.params("river",[(12,75)],["river_discharge"]);self.assertEqual(i,"daily");self.assertNotIn("timezone",q)
    def test_archive_parameters(self):
        q,i=p.params("archive",[(12,75)],["precipitation_sum"],start="2024-01-01",end="2024-12-31");self.assertEqual(q["models"],"era5");self.assertEqual(i,"daily")
    def test_archive_invalid(self):
        with self.assertRaises(ValueError):p.params("archive",[(12,75)],["precipitation_sum"],start="2024-01-01",end="2025-01-05")
    def test_invalid_variable(self):
        with self.assertRaises(ValueError):p.params("river",[(12,75)],["wave_height"])
    def test_parse_null(self):
        r=s(values=(1,None,3));self.assertEqual(r["series"]["precipitation"],[1.,None,3.]);self.assertTrue(r["times"][0].endswith("Z"))
    def test_missing_units(self):
        raw=sample();raw["hourly_units"]={}
        with self.assertRaises(ValueError):p.parse_series(raw,"weather","hourly",["precipitation"],(12,75))
    def test_invalid_time_axis(self):
        with self.assertRaises(ValueError):s(times=["2025-01-01T00:00","2025-01-01T00:00","2025-01-01T01:00"])
    def test_nan_rejected(self):
        with self.assertRaises(ValueError):s(values=(1,float("nan"),2))
    def test_non_utc_rejected(self):
        raw=sample();raw["utc_offset_seconds"]=3600
        with self.assertRaises(ValueError):p.parse_series(raw,"weather","hourly",["precipitation"],(12,75))
    def test_multiple_points(self):
        with patch.object(p,"fetch_bytes",return_value=json.dumps([sample(),sample()]).encode()):
            r=p.get_series("weather",[(12,75),(14,74)],["precipitation"])
        self.assertEqual(r[1]["requested"],[14,74])
    def test_wrong_count(self):
        with patch.object(p,"fetch_bytes",return_value=json.dumps(sample()).encode()):
            with self.assertRaises(ValueError):p.get_series("weather",[(12,75),(14,74)],["precipitation"])
    def test_no_fallback(self):
        with patch.object(p,"fetch_bytes",side_effect=OSError("offline")):
            with self.assertRaises(OSError):p.get_series("weather",[(12,75)],["precipitation"])
class TestAnalysis(unittest.TestCase):
    def test_accumulation(self):self.assertEqual(a.accumulation(s(),"precipitation"),[1.,3.,6.])
    def test_accumulation_missing(self):self.assertEqual(a.accumulation(s(values=(1,None,3)),"precipitation"),[1.,None,None])
    def test_accumulation_gap(self):self.assertEqual(a.accumulation(s(times=["2025-06-01T00:00","2025-06-01T01:00","2025-06-01T03:00"]),"precipitation"),[1.,3.,None])
    def daily(self):
        t=datetime(2025,6,1,1);ts=[(t+timedelta(hours=i)).isoformat() for i in range(24)]
        return s(values=(1.,)*24,times=ts)
    def test_daily_preceding_hour(self):self.assertEqual(a.daily_precip(self.daily()),{"2025-06-01":24.})
    def test_daily_incomplete(self):self.assertEqual(a.daily_precip(s()),{"2025-05-31":None,"2025-06-01":None})
    def test_daily_compare(self):
        river=s(kind="river",key="river_discharge",interval="daily",unit="m³/s",times=["2025-06-01"],values=(12.,))
        self.assertEqual(a.compare(self.daily(),river),[{"date":"2025-06-01","precipitation_mm":24.,"river_discharge":12.}])
    def test_monthly_leap(self):
        ts=[f"2024-02-{i:02d}" for i in range(1,30)]
        r=s(kind="archive",key="precipitation_sum",interval="daily",times=ts,values=(2.,)*29)
        self.assertEqual(a.monthly(r)[0]["total_mm"],58.)
    def test_monthly_partial(self):
        r=s(kind="archive",key="precipitation_sum",interval="daily",times=["2025-02-01","2025-02-02","2025-02-03"])
        self.assertIsNone(a.monthly(r)[0]["total_mm"])
class TestEvents(unittest.TestCase):
    XML=b'''<rss xmlns:gdacs="http://www.gdacs.org" xmlns:georss="http://www.georss.org/georss"><channel>
    <item><title>Fixture TC</title><gdacs:eventtype>TC</gdacs:eventtype><gdacs:eventid>123</gdacs:eventid><gdacs:alertlevel>orange</gdacs:alertlevel><georss:point>12 74</georss:point></item>
    <item><title>Fixture EQ</title><gdacs:eventtype>EQ</gdacs:eventtype><georss:point>12 74</georss:point></item>
    <item><title>Fixture FL</title><gdacs:eventtype>FL</gdacs:eventtype><georss:point>14 75</georss:point></item>
    <item><gdacs:eventtype>TC</gdacs:eventtype><georss:point>999 74</georss:point></item>
    </channel></rss>'''
    def test_gdacs(self):
        r=p.parse_gdacs(self.XML);self.assertEqual([x["event_type"] for x in r],["TC","FL"]);self.assertEqual(r[0]["lon"],74)
    def test_dtd_rejected(self):
        with self.assertRaises(ValueError):p.parse_gdacs(b"<!DOCTYPE rss><rss/>")
    def test_invalid_feed(self):
        with self.assertRaises(ValueError):p.parse_gdacs(b"<html/>")
    def test_ibtracs(self):
        blob=b"SID,NAME,ISO_TIME,LAT,LON,USA_WIND,WMO_WIND,WMO_AGENCY\n,,,,,kt,kt,\nX,Fixture,2024-01-02 00:00:00,12,75,50,40,agency\nX,Fixture,2024-01-02 00:00:00,12,75,50,40,agency\nX,Fixture,2024-01-02 06:00:00,13,76,,,agency\n"
        r,skip=a.track_csv(blob);self.assertEqual(skip,2);self.assertEqual(len(r),2);self.assertEqual(r[0]["usa_wind_kt"],50);self.assertIsNone(r[1]["wmo_wind_kt"])
        self.assertGreaterEqual(a.proximity(r)[0]["distance_km"],0)
    def test_bad_schema(self):
        with self.assertRaises(ValueError):a.track_csv(b"x,y\n1,2")
class TestExports(unittest.TestCase):
    def test_kmz(self):
        with ZipFile(BytesIO(kml.kmz())) as z:
            self.assertIsNone(z.testzip());root=ET.fromstring(z.read("doc.kml"));self.assertTrue(root.tag.endswith("kml"));self.assertGreater(len(root.findall(".//{*}LineString")),100)
    def test_detailed_kml(self):
        root=ET.fromstring(kml.kml(scale=50,rivers=True))
        self.assertTrue(any("major rivers" in (n.text or "") for n in root.findall(".//{*}name")))
        self.assertGreater(len(root.findall(".//{*}LineString")),2000)
    def test_timed_kml(self):
        root=ET.fromstring(kml.kml(kml.series_points(s(),"precipitation"),include_coast=False))
        self.assertEqual(len(root.findall(".//{*}TimeStamp")),3)
    def test_antimeridian_split(self):
        self.assertEqual(list(kml.split([(178,0),(179,0),(-179,0),(-178,0)])),[[(178,0),(179,0)],[(-179,0),(-178,0)]])
    def test_network_refresh(self):
        root=ET.fromstring(kml.network("http://127.0.0.1:8768/live.kml"));self.assertEqual(root.find(".//{*}refreshInterval").text,"900")
    def test_map_escaping(self):
        result=maps.render([maps.marker(12,74,"</script><script>alert(1)</script>")])
        self.assertNotIn("</script><script>alert",result);self.assertIn("\\u003c/script",result);self.assertNotIn("__PAYLOAD__",result)
    def test_map_dataset(self):
        self.assertIn("1:110m</span>",maps.render());self.assertIn("getContext",maps.render())
if __name__=="__main__":unittest.main()
