import unittest,xml.etree.ElementTree as ET
from pathlib import Path
from live_engine.seismic_v10e.stream import DATA,load_snapshot
from live_engine.seismic_v10e.exports import snapshot_kml,local_link
class TestExport(unittest.TestCase):
 def setUp(self):self.d=load_snapshot(DATA/"fixtures/anmo_replay.json")
 def test_actual_epoch(self):
  root=ET.fromstring(snapshot_kml(self.d));self.assertEqual(len(root.findall(".//{*}Placemark")),1)
  self.assertEqual(root.find(".//{*}altitudeMode").text,"clampToGround")
 def test_no_match(self):self.assertEqual(len(ET.fromstring(snapshot_kml(self.d,[])).findall(".//{*}Placemark")),0)
 def test_empty_snapshot(self):
  d=dict(self.d,t=[],x=[]);self.assertEqual(len(ET.fromstring(snapshot_kml(d)).findall(".//{*}Placemark")),0)
 def test_network_link(self):
  root=ET.fromstring(local_link(Path("/tmp/current.kml")));self.assertTrue(root.find(".//{*}href").text.startswith("file:"))
if __name__=="__main__":unittest.main()
