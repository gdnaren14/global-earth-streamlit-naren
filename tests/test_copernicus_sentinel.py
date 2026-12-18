import io,json,tempfile,unittest,zipfile
from pathlib import Path
from PIL import Image
from xml.etree import ElementTree as ET
from live_engine import copernicus_sentinel as C
def img(alpha=255,size=128):
    b=io.BytesIO();Image.new("RGBA",(size,size),(33,77,105,alpha)).save(b,format="PNG");return b.getvalue()
class Tests(unittest.TestCase):
    def setUp(self):
        self.s=C.spec([77.4,12.8,77.8,13.2],"2026-12-10T00:00:00Z","2026-12-17T00:00:00Z",size=128)
        self.raw=img()
    def fake(self,url,data=None,headers=None,limit=None):
        if url==C.TOKEN:return b'{"access_token":"MOCK_ONLY"}'
        self.assertEqual(url,C.PROCESS);self.assertEqual(headers["Authorization"],"Bearer MOCK_ONLY")
        obj=json.loads(data);self.assertEqual(obj["input"]["bounds"]["properties"]["crs"],C.CRS)
        self.assertEqual(obj["input"]["data"][0]["type"],"sentinel-2-l2a")
        return self.raw
    def test_bounds_and_dates(self):
        for bbox in ([0,0,10,10],[180,0,-180,2],[0,89,1,90],[0,0,0,2]):
            with self.assertRaises(ValueError):C.spec(bbox,self.s["from"],self.s["to"])
        with self.assertRaises(ValueError):C.spec(self.s["bbox"],self.s["from"],self.s["from"])
    def test_request(self):
        body=C.request_body(self.s)
        self.assertEqual(body["output"]["width"],128);self.assertIn("dataMask",body["evalscript"])
        s={**self.s,"layer":"ndvi"};self.assertIn("B08",C.request_body(s)["evalscript"])
    def test_auth_missing(self):
        with self.assertRaises(ValueError):C.token("","",self.fake)
    def test_publish_read_export(self):
        with tempfile.TemporaryDirectory() as d:
            raw,m=C.refresh(d,self.s,"mock_id","mock_secret",self.fake)
            self.assertEqual(C.read(d),(raw,m))
            self.assertNotIn("MOCK_ONLY",json.dumps(m))
            with zipfile.ZipFile(io.BytesIO(C.kmz(raw,m))) as z:
                self.assertIsNone(z.testzip());self.assertEqual(z.read("overlay.png"),raw)
                root=ET.fromstring(z.read("doc.kml"));self.assertEqual(root.find(".//{"+C.NS+"}west").text,"77.4")
                self.assertIsNone(root.find(".//{"+C.NS+"}TimeStamp"))
    def test_preserve_on_failure(self):
        with tempfile.TemporaryDirectory() as d:
            raw,m=C.refresh(d,self.s,"mock","mock",self.fake)
            p=Path(d)/"latest.json";before=p.read_bytes()
            self.raw=img(alpha=0)
            with self.assertRaises(ValueError):C.refresh(d,self.s,"mock","mock",self.fake)
            self.assertEqual(p.read_bytes(),before)
            self.raw=b"not-image"
            with self.assertRaises(OSError):C.refresh(d,self.s,"mock","mock",self.fake)
            self.assertEqual(p.read_bytes(),before)
    def test_remote_validation(self):
        with tempfile.TemporaryDirectory() as d:
            raw,m=C.refresh(d,self.s,"mock","mock",self.fake)
            base="https://example.org/dir/"
            def fetch(url,**kw):
                if url==base+"latest.json":return json.dumps(m).encode()
                self.assertEqual(url,base+m["file"]);return raw
            self.assertEqual(C.remote(base+"latest.json",fetch),(raw,m))
            with self.assertRaises(ValueError):C.remote("http://example.org/latest.json",fetch)
            m["file"]="../secret.png"
            with self.assertRaises(ValueError):C.remote(base+"latest.json",fetch)
    def test_checksum(self):
        with tempfile.TemporaryDirectory() as d:
            raw,m=C.refresh(d,self.s,"mock","mock",self.fake)
            p=Path(d)/m["file"];p.write_bytes(img(127))
            with self.assertRaises(ValueError):C.read(d)
if __name__=="__main__":unittest.main()
