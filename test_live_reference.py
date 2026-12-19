import unittest,json,math,io,zipfile
import xml.etree.ElementTree as ET
from datetime import datetime,timezone
from grid_tools import make_demo,validate,point_samples,load_grid
from live_data import wind_components,fetch_point
from kml_live import points_kml,network_link
from scalar_grid_tools import scalar_demo,validate_scalar,scalar_kmz,rgba

class TestReference(unittest.TestCase):
    def test_grid(self):
        g=make_demo();validate(g)
        self.assertGreater(len(point_samples(g)),100)
    def test_json(self):
        self.assertEqual(load_grid(json.dumps(make_demo()).encode())["kind"],
                         "synthetic")
    def test_bad_shape(self):
        g=make_demo();g["u"]=[]
        with self.assertRaises(ValueError):validate(g)
    def test_bad_lon(self):
        g=make_demo();g["lon"][0]=200
        with self.assertRaises(ValueError):validate(g)
    def test_wind_direction(self):
        u,v=wind_components(10,0)
        self.assertAlmostEqual(u,0);self.assertAlmostEqual(v,-10)
        u,v=wind_components(10,90)
        self.assertAlmostEqual(u,-10);self.assertAlmostEqual(v,0)
    def test_kml(self):
        root=ET.fromstring(points_kml([{"lat":13,"lon":80,
                                "description":"A&B"}],"fixture"))
        ns={"k":"http://www.opengis.net/kml/2.2"}
        self.assertEqual(root.find(".//k:coordinates",ns).text,
                         "80.000000,13.000000,0")
    def test_networklink(self):
        root=ET.fromstring(network_link("https://example.org/latest.kml"))
        ns={"k":"http://www.opengis.net/kml/2.2"}
        self.assertEqual(root.find(".//k:refreshMode",ns).text,"onInterval")
    def test_mock_api(self):
        class Response:
            def raise_for_status(self):pass
            def json(self):
                return {"latitude":13,"longitude":80,"hourly_units":
                         {"temperature_2m":"°C"},"hourly":
                         {"time":["2026-01-01T00:00"],
                          "temperature_2m":[25]}}
        d=fetch_point("weather",13,80,get=lambda *a,**k:Response())
        self.assertEqual(d["values"]["temperature_2m"]["value"],25)
        self.assertIsNone(d["values"]["wind_speed_10m"]["value"])
    def test_scalar_raster(self):
        g=scalar_demo();x,y,a=validate_scalar(g)
        g["values"][0][0]=None
        im=rgba(g,0,30)
        self.assertEqual(im[-1,0,3],0)
        self.assertEqual(im.shape,(len(y),len(x),4))
    def test_scalar_kmz(self):
        g=scalar_demo()
        with zipfile.ZipFile(io.BytesIO(scalar_kmz(g,-5,30))) as z:
            self.assertEqual(set(z.namelist()),{"doc.kml","overlay.png"})
            r=ET.fromstring(z.read("doc.kml"))
            ns={"k":"http://www.opengis.net/kml/2.2"}
            self.assertEqual(r.find(".//k:east",ns).text,"180")
if __name__=="__main__":unittest.main()
