import unittest,json,io,os,zipfile,xml.etree.ElementTree as ET
from datetime import datetime,timezone
from unittest.mock import patch
from live_engine.tectonic_v10b import gis,providers,analysis_tools, exports,map_view
from live_engine.tectonic_v10a import kml
NOW=datetime(2026,12,22,6,tzinfo=timezone.utc)
def feature(t,c,name="Synthetic test geometry"):
    return {"type":"Feature","properties":{"name":name},"geometry":{"type":t,"coordinates":c}}
def fc(*features):return {"type":"FeatureCollection","features":list(features)}
SQUARE=[[75,12],[76,12],[76,13],[75,13],[75,12]]
HOLE=[[75.2,12.2],[75.4,12.2],[75.4,12.4],[75.2,12.4],[75.2,12.2]]
def event(id="x",lon=75.5,lat=12.5):return dict(id=id,title="Synthetic unit fixture",source="Fixture",lat=lat,lon=lon,time="2026-12-22T01:50:21+00:00",mag=4.,depth=5.)
CSV=b"event_id,time,latitude,longitude,depth_km,magnitude,place\nx,2026-12-22T07:20:21+05:30,12.5,75.5,5,4,test\n"
class BTests(unittest.TestCase):
    def test_gis_geojson(self):
        obj=gis.read_layer(json.dumps(fc(feature("Polygon",[SQUARE,HOLE]))).encode(),"test.geojson","district")
        self.assertEqual(obj["features"][0]["geometry"]["coordinates"][0],SQUARE)
    def test_gis_invalid_crs(self):
        with self.assertRaises(gis.GISInputError):gis.normalize(dict(fc(),crs={"name":"EPSG:3857"}))
    def test_gis_bad_coord(self):
        with self.assertRaises(gis.GISInputError):gis.normalize(fc(feature("Point",[500,12])))
    def test_unclosed(self):
        with self.assertRaises(gis.GISInputError):gis.normalize(fc(feature("Polygon",[SQUARE[:-1]])))
    def test_wrong_geometry(self):
        with self.assertRaises(gis.GISInputError):gis.normalize(fc(feature("Point",[75,12])),"district")
    def test_kml_polygon(self):
        raw=b'<kml xmlns="http://www.opengis.net/kml/2.2"><Placemark><name>Fixture</name><Polygon><outerBoundaryIs><LinearRing><coordinates>75,12,0 76,12,0 76,13,0 75,13,0 75,12,0</coordinates></LinearRing></outerBoundaryIs></Polygon></Placemark></kml>'
        a=gis.read_layer(raw,"test.kml","district");self.assertEqual(a["features"][0]["properties"]["name"],"Fixture")
    def test_kml_entity_rejected(self):
        with self.assertRaises(gis.GISInputError):gis.read_layer(b'<!DOCTYPE kml [<!ENTITY a "test">]><kml/>',"x.kml","any")
    def test_spatial(self):
        idx=gis.index_polygons(gis.normalize(fc(feature("Polygon",[SQUARE,HOLE]),feature("MultiPolygon",[[[[77,12],[78,12],[78,13],[77,13],[77,12]]]],"Other"))),"name")
        self.assertEqual(gis.membership(12.5,75.5,idx),("inside",["Synthetic test geometry"]))
        self.assertEqual(gis.membership(12.3,75.3,idx),("outside_imported_polygons",[]))
        self.assertEqual(gis.membership(12.0,75.5,idx)[0],"boundary_or_ambiguous")
        self.assertEqual(gis.membership(12.5,77.5,idx),("inside",["Other"]))
    def test_overlap(self):
        idx=gis.index_polygons(gis.normalize(fc(feature("Polygon",[SQUARE],"A"),feature("Polygon",[SQUARE],"B"))),"name")
        self.assertEqual(gis.membership(12.5,75.5,idx),("overlapping_polygons",["A","B"]))
    def test_classification(self):
        idx=gis.index_polygons(gis.normalize(fc(feature("Polygon",[SQUARE],"A"))),"name")
        r=gis.classify([event(),event("y",75,12)],idx);self.assertEqual(r[0]["district"],"A");self.assertIsNone(r[1]["district"])
    def test_alias(self):
        self.assertEqual(gis.canonical("Ramanagara"),gis.canonical("Bengaluru South (formerly Ramanagara)"))
    def test_ncs_csv(self):
        row=providers.parse_events(CSV,"operator")[0];self.assertEqual(row["time"],"2026-12-22T01:50:21+00:00");self.assertEqual(row["source"],"operator")
    def test_csv_naive_time(self):
        with self.assertRaises(ValueError):providers.parse_events(CSV.replace(b"+05:30",b""),"operator")
    def test_duplicate(self):
        with self.assertRaises(ValueError):providers.parse_events(CSV+CSV.splitlines()[-1]+b"\n","test")
    def test_config_disabled(self):
        with patch.dict(os.environ,{},clear=True),self.assertRaises(ValueError):providers.authorized_catalogue()
    def test_configured_adapter(self):
        with patch.dict(os.environ,{"TECTONIC_PRIVATE_CATALOG_ENABLED":"1","NCS_AUTHORIZED_CATALOG_URL":"https://example.org/authorized.csv","NCS_AUTHORIZED_TOKEN":"fixture"},clear=True),patch.object(providers,"get_bytes",return_value=CSV) as mock:
            self.assertEqual(len(providers.authorized_catalogue()["events"]),1)
            mock.assert_called_once_with("https://example.org/authorized.csv",{"example.org"},"fixture")
    def test_https_allowlist(self):
        for u in ["http://earthquake.usgs.gov/","https://evil.test/","https://user:pass@earthquake.usgs.gov/"]:
            with self.assertRaises(ValueError):providers.get_bytes(u,{"earthquake.usgs.gov"})
    def test_station_metadata(self):
        raw=b"#Network|Station|Latitude|Longitude|Elevation|SiteName|StartTime|EndTime\nXX|FIX|12.5|75.5|100|Fixture|2020-01-01T00:00:00|\n"
        r=providers.parse_stations(raw,NOW)[0];self.assertEqual(r["metadata_epoch"],"covers query time");self.assertIn("Unknown",r["telemetry"])
    def test_heartbeat(self):
        raw=b"network,station,last_received_utc\nXX,FIX,2026-12-22T05:59:50Z\nXX,OLD,2026-12-22T05:00:00Z\nXX,NEW,2026-12-22T06:01:00Z\n"
        self.assertEqual([r["sample_status"] for r in providers.heartbeat(raw,NOW)],["recent sample","stale sample","invalid future timestamp"])
    def test_mmi_product(self):
        content="https://earthquake.usgs.gov/mock/download/cont_mmi.json"
        detail={"type":"Feature","properties":{"products":{"shakemap":[{"status":"DELETE","preferredWeight":100},{"source":"fixture","status":"UPDATE","preferredWeight":1,"updateTime":1,"contents":{"download/cont_mmi.json":{"url":content}}}]}}}
        layer=fc(dict(feature("LineString",[[75,12],[76,13]]),properties={"value":5.5}))
        with patch.object(providers,"get_bytes",side_effect=[json.dumps(detail).encode(),json.dumps(layer).encode()]):
            r=providers.fetch_intensity("test123");self.assertEqual(r["layer"]["features"][0]["properties"]["mmi"],5.5)
    def test_mmi_missing(self):
        with self.assertRaises(ValueError):providers.choose_shakemap({})
    def test_transect(self):
        length,rows=analysis_tools.transect([event(),event("outside",75.5,14)],[75,12.5],[76,12.5],20)
        self.assertAlmostEqual(rows[0]["along_km"],length/2,places=2);self.assertEqual(len(rows),1)
    def test_profile(self):
        self.assertEqual(len(analysis_tools.elevation_profile(b"distance_km,elevation_m\n0,10\n5,20\n",10)),2)
        with self.assertRaises(ValueError):analysis_tools.elevation_profile(b"distance_km,elevation_m\n0,1\n0,2\n",10)
    def test_monthly(self):
        self.assertEqual(analysis_tools.monthly([event()]),[{"month":"2026-12","reported_events":1}])
    def test_kml(self):
        layer=dict(name="Fixture",features=fc(feature("Polygon",[SQUARE,HOLE]))["features"])
        data=exports.export([layer],[event()],"Synthetic test")
        root=ET.fromstring(data);ns={"k":kml.NS}
        self.assertEqual(len(root.findall(".//k:innerBoundaryIs",ns)),1);self.assertEqual(len(root.findall(".//k:TimeStamp",ns)),1)
        with zipfile.ZipFile(io.BytesIO(kml.kmz(data))) as z:self.assertEqual(z.read("doc.kml"),data)
    def test_map_injection(self):
        row=event();row["title"]="</script><script>alert(1)"
        h=map_view.render([], [row],timeline=True)
        self.assertNotIn(row["title"],h);self.assertIn("pointermove",h);self.assertIn("timeline()",h)
if __name__=="__main__":unittest.main()
