"""Local HTTP integration using an explicitly mocked upstream, not live measurements."""
import unittest,threading,urllib.request,urllib.error,json,xml.etree.ElementTree as ET
from unittest.mock import patch
from http.server import ThreadingHTTPServer
from scripts import serve_tectonic as s
class HTTPTest(unittest.TestCase):
    def setUp(self):
        s.CACHE.clear()
        self.server=ThreadingHTTPServer(("127.0.0.1",0),s.Handler)
        self.thread=threading.Thread(target=self.server.serve_forever,daemon=True);self.thread.start()
        self.base=f"http://127.0.0.1:{self.server.server_address[1]}"
    def tearDown(self):
        self.server.shutdown();self.server.server_close();self.thread.join()
    def read(self,path):
        with urllib.request.urlopen(self.base+path,timeout=4) as r:return r.read()
    def test_spa(self):
        out=self.read("/").decode();self.assertIn("Tectonic atlas",out);self.assertIn("setInterval(refresh,300000)",out)
    def test_events_and_live_kml(self):
        fixture={"events":[{"id":"fixture","title":"Mock event","source":"USGS","lat":12.9,"lon":75.5,"depth":5,"mag":4,"time":"2024-07-01T00:00:00+00:00"}],"retrieved":"2024-07-01T00:00:00+00:00"}
        with patch.object(s.e,"fetch_catalogue",return_value=fixture) as u:
            val=json.loads(self.read("/events"));self.assertEqual(val["events"][0]["mag_class"],"4.0–4.9")
            root=ET.fromstring(self.read("/live_events.kml"));self.assertEqual(len(root.findall(".//{http://www.opengis.net/kml/2.2}Placemark")),1)
            self.assertEqual(u.call_count,1)
    def test_error_and_bounds(self):
        with patch.object(s.e,"fetch_catalogue",side_effect=OSError):
            with self.assertRaises(urllib.error.HTTPError) as ctx:self.read("/events")
            self.assertEqual(ctx.exception.code,503)
        with self.assertRaises(urllib.error.HTTPError) as ctx:self.read("/events?days=999")
        self.assertEqual(ctx.exception.code,400)
if __name__=="__main__":unittest.main()
