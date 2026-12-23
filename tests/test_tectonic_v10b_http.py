import unittest,threading,urllib.request,urllib.error,json,xml.etree.ElementTree as ET
from unittest.mock import patch
from http.server import ThreadingHTTPServer
from scripts import serve_tectonic_v10b as server
class HTTPTest(unittest.TestCase):
    def setUp(self):
        server.CACHE.clear();self.http=ThreadingHTTPServer(("127.0.0.1",0),server.Handler)
        self.thread=threading.Thread(target=self.http.serve_forever,daemon=True);self.thread.start()
        self.base=f"http://127.0.0.1:{self.http.server_address[1]}"
    def tearDown(self):self.http.shutdown();self.http.server_close();self.thread.join()
    def read(self,p):
        with urllib.request.urlopen(self.base+p,timeout=4) as r:return r.read()
    def test_spa(self):
        self.assertIn(b"Regional seismic atlas",self.read("/"))
    def test_json_kml_cache(self):
        evt=dict(id="x",title="Synthetic fixture",source="Fixture",lat=12.5,lon=75.5,time="2026-12-22T00:00:00+00:00",mag=4.,depth=5.)
        with patch.object(server.a,"fetch_catalogue",return_value={"events":[evt],"retrieved":"2026-12-22T00:00:00Z"}) as f:
            self.assertEqual(json.loads(self.read("/events"))["events"][0]["id"],"x")
            xml=ET.fromstring(self.read("/live_timeline.kml"))
            self.assertEqual(len(xml.findall(".//{http://www.opengis.net/kml/2.2}TimeStamp")),1)
            self.assertEqual(f.call_count,1)
    def test_error(self):
        with self.assertRaises(urllib.error.HTTPError) as c:self.read("/events?days=999")
        self.assertEqual(c.exception.code,400)
        with patch.object(server.a,"fetch_catalogue",side_effect=OSError),self.assertRaises(urllib.error.HTTPError) as c:self.read("/events")
        self.assertEqual(c.exception.code,503)
if __name__=="__main__":unittest.main()
