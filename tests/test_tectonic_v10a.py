import unittest,json,math,io,zipfile,xml.etree.ElementTree as ET,sys
from unittest.mock import patch
from pathlib import Path
from datetime import datetime,timezone
from collections import Counter
from live_engine.tectonic_v10a import engine as e,kml,map_view
class TestTectonic(unittest.TestCase):
 def test_001_global(self):
    b=e.boundaries();self.assertEqual(len(b),241);self.assertEqual(len({c for x in b for c in (x["a"],x["b"])}),52);self.assertEqual(set(e.PLATES),{c for x in b for c in (x["a"],x["b"])})
 def test_002_country(self):
    self.assertTrue(e.select_boundaries("IN","India"));self.assertEqual(e.select_boundaries("EU","Somalia"),[])
 def test_003_indian(self):
    self.assertEqual(len(e.select_boundaries("IN")),11);self.assertEqual(e.neighbours(),Counter(EU=3,BU=3,SO=2,AR=2,AU=1))
 def test_004_regions(self):
    self.assertEqual([r["id"] for r in e.regions()],[f"IN-T{i:02}" for i in range(1,23)])
 def test_005_himalaya(self):
    self.assertIn("Himalaya",e.regions()[0]["name"])
 def test_006_andaman(self):
    self.assertEqual([r["kind"] for r in e.regions()[5:7]],["margin"]*2)
 def test_007_intraplate(self):
    self.assertEqual(sum(r["kind"]=="intraplate" for r in e.regions()),15)
 def test_008_districts(self):
    d=e.districts();self.assertEqual(len(d),31);self.assertEqual(len({r["district"] for r in d}),31);self.assertTrue(all(r["plate"].startswith("IN") and 11<r["lat"]<19 and 73<r["lon"]<80 for r in d))
    self.assertTrue(any("Ramanagara" in r["district"] for r in d))
 def fixture(self):
    return {"type":"FeatureCollection","metadata":{"generated":1},"features":[{"type":"Feature","id":"test","geometry":{"type":"Point","coordinates":[75.55,12.926,5]},"properties":{"time":1720000000000,"mag":4.0,"magType":"mb","place":"Synthetic unit test only","status":"reviewed","felt":None,"url":"https://earthquake.usgs.gov/test"}}]}
 def test_009_parse(self):
    data=self.fixture();v=e.parse_catalogue(data)[0];self.assertEqual((v["lat"],v["lon"],v["depth"],v["mag"]),(12.926,75.55,5,4))
 def test_009_bins(self):
    for d,expected in [(30,0),(30.1,1),(70,1),(70.1,2),(150,2),(150.1,3),(300,3),(300.1,4)]:self.assertEqual(e.depth_bin(d),e.DEPTH[expected])
    for m,i in [(2.99,0),(3,1),(3.99,1),(4,2),(5,3),(6,4),(7,5)]:self.assertEqual(e.mag_bin(m),e.MAG[i])
    self.assertEqual(e.mag_bin(None),"Unknown")
 def test_010_fetch(self):
    import unittest.mock as m
    with patch("urllib.request.urlopen",m.mock_open(read_data=json.dumps(self.fixture()).encode())) as u:
        result=e.fetch_catalogue("Karnataka and surroundings",30,3,datetime(2026,1,1,tzinfo=timezone.utc))
        self.assertEqual(len(result["events"]),1)
        self.assertIn("minlatitude=11",u.call_args.args[0].full_url)
 def test_invalid(self):
    self.assertRaises(ValueError,e.parse_catalogue,{})
    self.assertRaises(ValueError,e.fetch_catalogue,"bad")
    d=self.fixture();d["features"][0]["geometry"]["coordinates"]=[500,12,0];self.assertEqual(e.parse_catalogue(d),[])
 def test_011_distances(self):
    self.assertAlmostEqual(e.distance(0,179,0,-179),222.39,places=1)
    line=dict(coordinates=[[-1,0],[1,0]])
    v,_=e.nearest_boundary(1,0,[line]);self.assertAlmostEqual(v,111.195,places=2)
    v,_=e.nearest_boundary(0,0,[line]);self.assertAlmostEqual(v,0)
    v,_=e.nearest_boundary(0,180,[dict(coordinates=[[179,0],[-179,0]])]);self.assertAlmostEqual(v,0,places=5)
 def test_012_nearby(self):
    rows=e.parse_catalogue(self.fixture());self.assertEqual(len(e.nearby(rows,12.926,75.55,10)),1);self.assertEqual(e.nearby(rows,12.926,75.55,10,"test"),[])
 def test_013_labels(self):
    self.assertEqual(sum(bool(x["countries"]) for x in e.boundaries()),11);self.assertEqual(len(e.NCS_LINKS),5)
 def test_014_export(self):
    payload=kml.export(e.select_boundaries("IN"),e.regions(),e.districts(),e.parse_catalogue(self.fixture()),"unit test")
    root=ET.fromstring(payload);ns={"k":kml.NS};self.assertEqual(len(root.findall(".//k:Placemark",ns)),65)
    with zipfile.ZipFile(io.BytesIO(kml.kmz(payload))) as z:self.assertEqual(z.read("doc.kml"),payload)
    root=ET.fromstring(kml.network_link());self.assertEqual(root.find(".//k:refreshInterval",ns).text,"300")
 def test_015_map(self):
    rows=e.parse_catalogue(self.fixture());rows[0]["title"]="</script><script>alert(1)</script>"
    html=map_view.render([],[],rows,e.regions())
    self.assertNotIn("</script><script>alert(1)",html);self.assertIn("pointermove",html);self.assertIn("Lon",html)
 def test_ncs_reference(self):
    r=e.load("ncs_reviewed_reference.json");self.assertEqual(r["source"],"NCS reviewed reference bulletin");self.assertEqual((r["lat"],r["lon"],r["mag"],r["depth"]),(12.926,75.55,4.0,5.0));self.assertEqual(r["url"],e.NCS_LINKS["Event bulletin"]);self.assertIsNone(r["felt"])
 def test_all_wrappers(self):
    paths=sorted(p for p in (e.ROOT/"pages").glob("*_Tectonic_*.py") if 335<=int(p.name.split("_",1)[0])<=349);self.assertEqual(len(paths),15)
    for p in paths:compile(p.read_bytes(),str(p),"exec")
if __name__=="__main__":unittest.main()
