import io,json,unittest,tempfile,zipfile
from datetime import datetime,timezone
from pathlib import Path
import xml.etree.ElementTree as ET
import numpy as np
from PIL import Image
from live_engine import wave_swell as w
from live_engine import wave_swell_download as d
from live_engine import wave_swell_render as r
from live_engine import wave_swell_export as export

class WaveTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.frames,cls.manifest=w.load(w.ROOT/"history"/"20261214_00Z")
    def test_catalog(self):
        self.assertEqual(len(w.KEYS),15); self.assertEqual(len(set(w.KEYS)),15)
    def test_partition_id(self):
        self.assertEqual(w.native_key(10,0,8,241,3),"swell3_height")
        self.assertEqual(w.native_key(10,0,3,1,0),"height")
        with self.assertRaises(ValueError):w.native_key(10,0,8,1,0)
        with self.assertRaises(ValueError):w.native_key(0,0,3,1,0)
    def test_inventory(self):
        s="\n".join(f"{i+1}:{i*100}:d=2026121400:{a}:{b}:anl:" for i,(a,b) in enumerate(d.SPECS))
        found=d.select(s,1500);self.assertEqual(len(found),15)
        self.assertEqual(found["height"],(0,99))
        with self.assertRaises(ValueError):d.select("\n".join(s.splitlines()[:-1]),1500)
    def test_cycle(self):
        self.assertTrue(d.url("2026121400",12).endswith("f012.grib2"))
        with self.assertRaises(ValueError):d.url("2026121401",0)
        with self.assertRaises(ValueError):d.url("2026121400",5)
    def test_archive_real(self):
        self.assertEqual(set(self.frames),{0,12})
        self.assertEqual(self.frames[0][3]["valid_time"],"2026-12-14T00:00:00Z")
        self.assertEqual(self.frames[12][3]["valid_time"],"2026-12-14T12:00:00Z")
        self.assertEqual(self.frames[0][2]["height"].shape,(180,360))
        self.assertFalse(np.allclose(self.frames[0][2]["height"],self.frames[12][2]["height"],equal_nan=True))
    def test_mask(self):
        for _,_,f,_ in self.frames.values():
            wet=np.isfinite(f["height"]);self.assertFalse(wet.all())
            for a in f.values():self.assertFalse((np.isfinite(a)&~wet).any())
    def test_negative(self):
        x,y,f,m=self.frames[0];fake={k:v.copy() for k,v in f.items()}
        j,i=np.argwhere(np.isfinite(fake["height"]))[0]
        fake["height"][j,i]=-1
        with self.assertRaises(ValueError):w.validate(fake,m,x,y)
    def test_missing_height(self):
        x,y,f,m=self.frames[0];fake={k:v.copy() for k,v in f.items()}
        j,i=np.argwhere(np.isfinite(fake["primary_direction"]))[0]
        fake["height"][j,i]=0
        with self.assertRaises(ValueError):w.validate(fake,m,x,y)
    def test_wrong_time(self):
        x,y,f,m=self.frames[0]
        with self.assertRaises(ValueError):w.validate(f,{**m,"valid_time":"2026-12-14T12:00:00Z"},x,y)
    def test_directions(self):
        u,v=w.direction_to_vector([0,90,180,270]);np.testing.assert_allclose(u,[0,-1,0,1],atol=1e-8);np.testing.assert_allclose(v,[-1,0,1,0],atol=1e-8)
    def test_probe_land(self):
        lat,lon,d=r.probe(self.frames[0],13,78);self.assertIsNone(d["height"])
        _,_,d=r.probe(self.frames[0],10,70);self.assertGreaterEqual(d["height"],0)
    def test_tamper(self):
        with tempfile.TemporaryDirectory() as tmp:
            m=w.publish(tmp,[self.frames[0]]);p=Path(tmp)/m["frames"][0]["file"]
            p.write_bytes(b"tampered")
            with self.assertRaises(ValueError):w.load(tmp)
    def test_preserve_previous_manifest(self):
        with tempfile.TemporaryDirectory() as tmp:
            w.publish(tmp,[self.frames[0]])
            old=(Path(tmp)/"manifest.json").read_bytes()
            x,y,f,m=self.frames[12]
            with self.assertRaises(ValueError):w.publish(tmp,[self.frames[0],(x,y,{},m)])
            self.assertEqual((Path(tmp)/"manifest.json").read_bytes(),old)
    def test_kmz(self):
        b=r.kmz(self.frames,"height")
        with zipfile.ZipFile(io.BytesIO(b)) as z:
            self.assertIsNone(z.testzip());root=ET.fromstring(z.read("doc.kml"))
            ns={"k":r.NS};self.assertEqual(len(root.findall(".//k:GroundOverlay",ns)),4)
            self.assertEqual(len(root.findall(".//k:TimeStamp",ns)),4)
            im=np.asarray(Image.open(io.BytesIO(z.read("f000_west.png"))))
            self.assertTrue(np.any(im[:,:,3]==0));self.assertTrue(np.any(im[:,:,3]==230))
    def test_timeline(self):
        fig=r.plot(self.frames,0,"height","Global",True)
        self.assertEqual([f.name for f in fig.frames],["0","12"])
        self.assertEqual(fig.frames[0].traces,(0,))
    def test_latest_candidates(self):
        self.assertEqual(w.latest_candidates(datetime(2026,12,14,14,tzinfo=timezone.utc)),["2026121406","2026121400","2026121318","2026121312"])

    def test_network_link(self):
        xml=ET.fromstring(export.network_link("https://example.org/model","height"))
        self.assertEqual(xml.find(".//{"+r.NS+"}href").text,"https://example.org/model/height.kmz")
        with self.assertRaises(ValueError):export.network_link("http://example.org","height")
    def test_export_stable(self):
        with tempfile.TemporaryDirectory() as d:
            export.export(w.ROOT/"history"/"20261214_00Z",d)
            self.assertEqual({p.stem for p in Path(d).glob("*.kmz")},set(w.KEYS))

if __name__=="__main__":unittest.main()
