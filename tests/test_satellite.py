import hashlib,io,json,tempfile,unittest,zipfile
from pathlib import Path
from urllib.parse import urlsplit,parse_qs
from PIL import Image
import xml.etree.ElementTree as E
from live_engine.satellite_catalog import PRODUCTS
from live_engine.satellite_gibs import *
from live_engine.satellite_store import put,get,index
from live_engine.satellite_kml import kmz,network_links,NS
from live_engine.satellite_render import globe
from live_engine.satellite_orbit import *
from live_engine.satellite_remote import read_index,read_image
ROOT=Path(__file__).resolve().parents[1]
ARCHIVE=ROOT/"data/satellite/archived"
class TimeTests(unittest.TestCase):
    def test_date(self):self.assertEqual(parse_time("2026-12-14").year,2026)
    def test_invalid(self):
        for v in ["2026-02-30","2026-12-14T00:00:00+00:00","latest","2026-1-1"]:
            with self.assertRaises(ValueError):parse_time(v)
    def test_daily_gap(self):self.assertEqual(latest_at_or_before("2026-01-01/2026-01-04/P1D,2026-01-09/2026-01-12/P1D","2026-01-07"),"2026-01-04")
    def test_tenmin(self):self.assertEqual(latest_at_or_before("2026-01-01T00:00:00Z/2026-01-01T01:00:00Z/PT10M","2026-01-01T00:29:00Z"),"2026-01-01T00:20:00Z")
    def test_month(self):self.assertEqual(latest_at_or_before("2020-01-31/2020-08-31/P1M","2020-02-28"),"2020-01-31")
    def test_year(self):self.assertEqual(latest_at_or_before("2012-01-01/2012-01-01/P1Y,2016-01-01/2016-01-01/P1Y","2015-01-01"),"2012-01-01")
    def test_before(self):self.assertIsNone(latest_at_or_before("2012-01-01","2011-01-01"))
    def test_interval_invalid(self):
        with self.assertRaises(ValueError):latest_at_or_before("2026-01-04/2026-01-01/P1D","2026-01-08")
    def test_exact_absent(self):
        p=PRODUCTS["true_color"];item={"layer":p.layer,"domain":"2026-01-01,2026-01-03"}
        with self.assertRaises(ValueError):resolve_time(p,item,"2026-01-04","2026-01-02")
    def test_exact_future(self):
        p=PRODUCTS["true_color"];item={"layer":p.layer,"domain":"2026-01-01,2026-01-03"}
        with self.assertRaises(ValueError):resolve_time(p,item,"2026-01-02","2026-01-03")
    def test_map_url(self):
        q=parse_qs(urlsplit(map_url(PRODUCTS["true_color"],"2026-12-14",720)).query)
        self.assertEqual(q["VERSION"],["1.1.1"]);self.assertEqual(q["BBOX"],["-180,-90,180,90"]);self.assertEqual(q["HEIGHT"],["360"])
    def test_invalid_width(self):
        with self.assertRaises(ValueError):map_url(PRODUCTS["true_color"],"2026-12-14",721)
    def test_catalogue(self):
        raw=b'<WMT_MS_Capabilities version="1.1.1"><Capability><Layer><Layer><Name>VIIRS_NOAA20_CorrectedReflectance_TrueColor</Name><Extent name="time" default="2020-01-01">2020-01-01</Extent></Layer></Layer></Capability></WMT_MS_Capabilities>'
        self.assertEqual(catalogue(raw)[PRODUCTS["true_color"].layer]["default"],"2020-01-01")
    def test_merge_wmts(self):
        p=PRODUCTS["fires"];items={p.layer:{"layer":p.layer,"domain":None}}
        raw=f'<Capabilities xmlns="http://www.opengis.net/wmts/1.0" xmlns:o="http://www.opengis.net/ows/1.1"><Contents><Layer><o:Identifier>{p.layer}</o:Identifier><Dimension><o:Identifier>Time</o:Identifier><Default>2020-01-01</Default><Value>2020-01-01</Value></Dimension></Layer></Contents></Capabilities>'.encode()
        self.assertEqual(merge_wmts_times(items,raw)[p.layer]["domain"],"2020-01-01")
    def test_explicit_without_domain(self):
        p=PRODUCTS["fires"];t,s=resolve_time(p,{"layer":p.layer,"domain":None},"2026-12-14")
        self.assertIn("absent",s);self.assertEqual(t,"2026-12-14")
    def test_xml_entity_reject(self):
        with self.assertRaises(ValueError):catalogue(b'<!ENTITY x "test">')
def image_bytes(alpha=255):
    b=io.BytesIO();Image.new("RGBA",(360,180),(10,20,30,alpha)).save(b,format="PNG");return b.getvalue()
def synthetic():
    p=PRODUCTS["true_color"]
    raw,meta=acquire(p,{"layer":p.layer,"domain":"2020-01-01"},"2020-01-01",width=360,fetch=lambda u:image_bytes())
    meta.update(kind="synthetic_fixture",provider="Synthetic test fixture",url="test-only",time_status="fixture")
    return raw,meta
class ImageTests(unittest.TestCase):
    def test_reject_html(self):
        with self.assertRaises(ValueError):decode_png(b"<html>bad</html>",360)
    def test_empty(self):
        with self.assertRaises(ValueError):decode_png(image_bytes(0),360)
    def test_empty_fires(self):self.assertEqual(decode_png(image_bytes(0),360,True)[1],0)
    def test_size(self):
        with self.assertRaises(ValueError):decode_png(image_bytes(),720)
    def test_store(self):
        raw,meta=synthetic()
        with tempfile.TemporaryDirectory() as d:
            path=put(d,raw,meta)
            self.assertEqual(get(d,"true_color","2020-01-01")[0],raw)
            (Path(d)/path).write_bytes(b"tampered")
            with self.assertRaises(ValueError):get(d,"true_color","2020-01-01")
    def test_mixed(self):
        raw,meta=synthetic()
        with tempfile.TemporaryDirectory() as d:
            put(d,raw,meta)
            with self.assertRaises(ValueError):put(d,raw,{**meta,"kind":"provider_browse"})
    def test_projection(self):
        raw,meta=synthetic();out=globe(raw,meta,180,90,100)
        self.assertEqual(out.getpixel((0,0))[3],0);self.assertEqual(out.getpixel((50,50)),(10,20,30,255))
    def test_kmz(self):
        raw,meta=synthetic()
        with zipfile.ZipFile(io.BytesIO(kmz(raw,meta,50))) as z:
            self.assertIsNone(z.testzip());root=E.fromstring(z.read("doc.kml"));ns={"k":NS}
            self.assertEqual(len(root.findall(".//k:GroundOverlay",ns)),2)
            self.assertEqual(root.findtext(".//k:color",namespaces=ns),"80ffffff")
            self.assertEqual(Image.open(io.BytesIO(z.read("images/west.png"))).size,(180,180))
    def test_network(self):
        r=E.fromstring(network_links("https://example.org/earth",["true_color"]))
        self.assertEqual(r.findtext(".//{"+NS+"}href"),"https://example.org/earth/true_color.kmz")
    def test_network_bad(self):
        with self.assertRaises(ValueError):network_links("http://example.org/earth",["true_color"])
    def test_archive_all(self):
        idx=index(ARCHIVE)
        self.assertEqual(set(idx["products"]),set(PRODUCTS))
        for key,dates in idx["products"].items():
            for stamp in dates:
                with self.subTest(key=key,stamp=stamp):
                    raw,meta=get(ARCHIVE,key,stamp)
                    self.assertEqual(meta["kind"],"provider_browse");self.assertEqual(meta["time_status"],"advertised")
                    self.assertEqual(meta["width"],720)
    def test_remote(self):
        idx=index(ARCHIVE);base="https://example.org/data/index.json"
        class Response(io.BytesIO):
            def __init__(self,data,url):super().__init__(data);self.url=url
            def geturl(self):return self.url
        def opener(req,timeout):
            name=req.full_url.rsplit("/",1)[-1]
            p=ARCHIVE/"index.json" if name=="index.json" else ARCHIVE/"rasters"/name
            return Response(p.read_bytes(),req.full_url)
        actual=read_index(base,opener)
        self.assertEqual(actual,idx)
        stamp=next(iter(actual["products"]["true_color"]))
        self.assertEqual(read_image(base,actual,"true_color",stamp,opener),get(ARCHIVE,"true_color",stamp))
    def test_remote_path(self):
        with self.assertRaises(ValueError):read_index("http://example.org/index.json")
class OrbitTests(unittest.TestCase):
    def test_sample_checksum(self):self.assertTrue(checksum(SAMPLE_LINE1) and checksum(SAMPLE_LINE2))
    def test_bad_checksum(self):
        with self.assertRaises(ValueError):satellite(SAMPLE_LINE1[:-1]+"0",SAMPLE_LINE2)
    def test_track(self):
        result=track(SAMPLE_LINE1,SAMPLE_LINE2,SAMPLE_TIME)
        self.assertEqual(len(result["points"]),101)
        self.assertAlmostEqual(result["points"][0]["lat"],-22.73596,places=3)
        self.assertGreater(result["points"][0]["alt_km"],350)
    def test_stale(self):
        with self.assertRaises(ValueError):track(SAMPLE_LINE1,SAMPLE_LINE2,"2026-12-14T00:00:00Z")
    def test_seam(self):self.assertEqual(len(segments([{"lon":179},{"lon":-179}])),2)
    def test_kml(self):
        root=E.fromstring(track_kml(track(SAMPLE_LINE1,SAMPLE_LINE2,SAMPLE_TIME)))
        self.assertTrue(root.findall(".//{"+NS+"}LineString"))
if __name__=="__main__":unittest.main()
