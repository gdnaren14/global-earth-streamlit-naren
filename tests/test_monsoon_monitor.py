import json,tempfile,unittest,zipfile,io
import xml.etree.ElementTree as ET
from pathlib import Path
from dataclasses import replace
import numpy as np
from live_engine import monsoon_monitor as M
from live_engine._core.grid import Snapshot,target_axes,aligned_wind
from live_engine._core.store import publish
from PIL import Image

NS={"k":"http://www.opengis.net/kml/2.2"}

class MonsoonTests(unittest.TestCase):
    def setUp(self):
        x,y=target_axes(1)
        shape=(len(y),len(x))
        m={"kind":"model","source":"TEST FIXTURE ONLY","product":"fixture","run_time":"2026-12-14T00:00:00Z",
            "valid_time":"2026-12-14T00:00:00Z","retrieved_at":"2026-12-14T01:00:00Z","raw_sha256":"a"*64,"resampling":"test",
            "grid_resolution_deg":1,"native_units":"m/s","units":"m/s"}
        self.f={k:Snapshot(k,x,y,np.full(shape,value,np.float32),{**m,"units":unit,"native_units":unit}) for k,value,unit in
            (("u10",3,"m/s"),("v10",4,"m/s"),("rainfall",2,"mm/h"),("pressure",1000,"hPa"))}
        self.f["wind"]=aligned_wind(self.f["u10"],self.f["v10"])
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.root=Path(self.temp.name)
    def write(self):publish(self.root,{k:self.f[k] for k in M.KEYS})
    def test_calendar(self):
        self.assertEqual(M.season_context("india_sw",7),"Within highlighted months")
        self.assertEqual(M.season_context("india_ne",12),"Within highlighted months")
        self.assertEqual(M.season_context("australia",1),"Within highlighted months")
        self.assertEqual(M.season_context("maritime_asia",8),"Varies by subregion")
        with self.assertRaises(ValueError):M.season_context("india_sw",0)
    def test_coherence_and_checksum(self):
        self.write();f=M.load_fields(self.root);self.assertAlmostEqual(float(f["wind"].values[0,0]),5)
        m=json.loads((self.root/"manifest.json").read_text())
        p=self.root/m["layers"]["rainfall"]["file"];p.write_bytes(p.read_bytes()+b"x")
        with self.assertRaisesRegex(ValueError,"checksum"):M.load_fields(self.root)
    def test_mixed_cycle(self):
        p=self.f["pressure"]
        self.f["pressure"]=replace(p,meta={**p.meta,"valid_time":"2026-12-14T06:00:00Z"})
        self.write()
        with self.assertRaisesRegex(ValueError,"Mixed source/model cycle"):M.load_fields(self.root)
    def test_missing_data(self):
        publish(self.root,{"u10":self.f["u10"]})
        with self.assertRaisesRegex(ValueError,"contain"):M.load_fields(self.root)
    def test_region_stats(self):
        r=M.region_stats(self.f,"india_ne")
        self.assertAlmostEqual(r["mean_rain_mm_h"],2)
        self.assertAlmostEqual(r["mean_wind_m_s"],5)
        self.assertAlmostEqual(r["mean_vector_from_deg"],216.8698976,places=3)
        self.assertAlmostEqual(r["rain_area_ge_1_mm_h_pct"],100)
        self.assertAlmostEqual(r["mean_mslp_hpa"],1000)
        self.assertAlmostEqual(r["coverage_pct"],100)
    def test_joint_mask_area(self):
        r=self.f["rainfall"];r.values[:90,:]=np.nan
        s=M.region_stats(self.f,M.GLOBAL)
        self.assertAlmostEqual(s["coverage_pct"],50)
        self.assertEqual(M.region_stats(self.f,"australia")["coverage_pct"],0)
        self.assertIsNone(M.region_stats(self.f,"australia")["mean_rain_mm_h"])
    def test_region_geometry(self):
        iy,ix,b=M.region_slice(self.f["rainfall"],"india_ne")
        self.assertEqual(b,(70,0,95,22))
        self.assertEqual((len(iy),len(ix)),(22,25))
        for glyph in M.vector_glyphs(self.f,"india_ne"):
            for line in glyph:
                self.assertTrue(all(70<=x<=95 and 0<=y<=22 for x,y in line))
    def test_kmz_spatial_raster(self):
        for key,overlays in [("global",2),("india_ne",1)]:
            with zipfile.ZipFile(io.BytesIO(M.kmz(self.f,key))) as z:
                self.assertIsNone(z.testzip())
                root=ET.fromstring(z.read("doc.kml"))
                self.assertEqual(len(root.findall(".//k:GroundOverlay",NS)),overlays)
                self.assertGreater(len(root.findall(".//k:MultiGeometry",NS)),0)
                if key=="india_ne":
                    self.assertEqual(Image.open(io.BytesIO(z.read("region.png"))).size,(25,22))
                    self.assertEqual(root.find(".//k:LatLonBox/k:west",NS).text,"70.0")
                else:self.assertIn("west.png",z.namelist())
    @unittest.skipUnless((M.HIST/"manifest.json").exists(),"Historical archive not installed")
    def test_actual_archive(self):
        f=M.load_fields(M.HIST)
        self.assertEqual(f["wind"].meta["valid_time"],"2026-12-14T00:00:00Z")
        rs=[M.region_stats(f,k) for k in M.REGIONS]
        self.assertEqual(len(rs),8)
        self.assertTrue(all(x["coverage_pct"]>99 for x in rs))
        self.assertTrue(all(x["mean_rain_mm_h"]>=0 for x in rs))
