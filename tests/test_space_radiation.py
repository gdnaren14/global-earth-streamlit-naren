import datetime as dt, io, json, pathlib, tempfile, unittest, zipfile, xml.etree.ElementTree as ET
from unittest.mock import patch
from live_engine import space_radiation_live as m
from live_engine import space_radiation_kml as k
ARCHIVE=m.DATA/"historical"/"goes_20261219.json"
class Radiation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc=m.read(ARCHIVE)
        cls.raw={key:entry["raw"].encode() for key,entry in cls.doc["feeds"].items()}
        cls.rows=m.observations(cls.doc)
    def test_count(self): self.assertEqual(len(self.rows),5148)
    def test_roles_not_satellites(self):
        self.assertEqual({r["satellite"] for r in self.rows if r["species"]=="protons" and r["role"]=="primary"},{18})
        self.assertEqual({r["satellite"] for r in self.rows if r["species"]=="electrons" and r["role"]=="primary"},{19})
    def test_channels(self):
        self.assertEqual({r["energy_mev"] for r in self.rows if r["species"]=="protons"},{1,5,10,30,50,60,100,500})
        self.assertEqual({r["energy_mev"] for r in self.rows if r["species"]=="electrons"},{2})
    def test_units(self):
        self.assertIn("pfu",m.UNITS["protons"]);self.assertNotIn("Sv",m.UNITS["electrons"])
    def test_grouping(self): self.assertEqual(len(m.series(self.rows)),18)
    def test_latest(self): self.assertEqual(len(m.latest_rows(self.rows)),18)
    def test_no_negative(self): self.assertTrue(all(r["flux"]>=0 for r in self.rows))
    def test_bad_flux(self):
        r=json.loads(self.raw["primary_electrons"]);r[0]["flux"]=-999;rows,reject=m.decode_rows(json.dumps(r),"primary_electrons")
        self.assertEqual(len(rows),285);self.assertEqual(reject,{"invalid_flux":1})
    def test_conflicting_duplicate(self):
        r=json.loads(self.raw["primary_electrons"]);dup=dict(r[0]);dup["flux"]+=1;r.append(dup)
        with self.assertRaises(ValueError):m.decode_rows(json.dumps(r),"primary_electrons")
    def test_identical_duplicate(self):
        r=json.loads(self.raw["primary_electrons"]);r.append(r[0]);rows,reject=m.decode_rows(json.dumps(r),"primary_electrons")
        self.assertEqual(len(rows),286);self.assertEqual(reject,{"duplicate":1})
    def test_broken_timestamp(self):
        r=json.loads(self.raw["primary_electrons"]);r[0]["time_tag"]="not-date"
        with self.assertRaises(ValueError):m.decode_rows(json.dumps(r),"primary_electrons")
    def test_bad_energy(self):
        r=json.loads(self.raw["primary_electrons"]);r[0]["energy"]="banana"
        with self.assertRaises(ValueError):m.decode_rows(json.dumps(r),"primary_electrons")
    def test_missing_feed(self):
        raw=dict(self.raw);del raw["primary_electrons"]
        with self.assertRaises(ValueError):m.build(raw)
    def test_future(self):
        with self.assertRaises(ValueError):m.build(self.raw,"2025-12-01T00:00:00Z")
    def test_tamper(self):
        d=json.loads(json.dumps(self.doc));d["feeds"]["primary_protons"]["meta"]["sha256"]="0"*64
        with tempfile.TemporaryDirectory() as p:
            f=pathlib.Path(p)/"x.json";f.write_text(json.dumps(d))
            with self.assertRaises(ValueError):m.read(f)
    def test_freshness(self):
        t=m.utc("2026-12-19T23:40:00Z")
        self.assertEqual(m.freshness(m.iso(t),t+dt.timedelta(minutes=61)),"stale")
        self.assertEqual(m.freshness(m.iso(t),t+dt.timedelta(minutes=30)),"recent")
        self.assertEqual(m.freshness(m.iso(t),t-dt.timedelta(minutes=11)),"future_timestamp")
    def test_atomic_refresh(self):
        byurl={m.BASE+m.FILES[key]:value for key,value in self.raw.items()}
        with tempfile.TemporaryDirectory() as p,patch.object(m,"now",return_value=m.utc("2026-12-19T23:50:00Z")):
            dest=pathlib.Path(p)/"f.json";m.refresh(dest,fetch=byurl.__getitem__);self.assertEqual(len(m.observations(m.read(dest))),5148)
            old=dest.read_bytes()
            def failed(url):
                if "electrons" in url:raise OSError("Fixture outage")
                return byurl[url]
            with self.assertRaises(OSError):m.refresh(dest,fetch=failed)
            self.assertEqual(old,dest.read_bytes())
    def test_stale_refresh(self):
        byurl={m.BASE+m.FILES[key]:value for key,value in self.raw.items()}
        with tempfile.TemporaryDirectory() as p,patch.object(m,"now",return_value=m.utc("2026-12-20T02:00:00Z")):
            dest=pathlib.Path(p)/"f.json";dest.write_bytes(b"previous")
            with self.assertRaises(ValueError):m.refresh(dest,fetch=byurl.__getitem__)
            self.assertEqual(dest.read_bytes(),b"previous")
    def xml(self,b):
        with zipfile.ZipFile(io.BytesIO(b)) as z:
            self.assertIsNone(z.testzip());return ET.fromstring(z.read("doc.kml"))
    def test_latest_kmz(self):
        b,c=k.kmz(self.doc);r=self.xml(b);ns={"k":k.NS}
        self.assertEqual(c,4);self.assertEqual(len(r.findall(".//k:Placemark",ns)),4)
        self.assertEqual(len(r.findall(".//k:TimeStamp",ns)),0)
        self.assertEqual({v.text for v in r.findall(".//k:coordinates",ns)},{"-137.0,0,0","-75.2,0,0"})
    def test_timeline_kmz(self):
        for s in ("protons","electrons"):
            b,c=k.kmz(self.doc,s,True);r=self.xml(b);ns={"k":k.NS}
            self.assertEqual(c,572);self.assertEqual(len(r.findall(".//k:TimeStamp",ns)),572)
    def test_links(self):
        r=ET.fromstring(k.network_link("https://example.com/public","goes_latest"))
        self.assertEqual(r.find(f".//{{{k.NS}}}href").text,"https://example.com/public/goes_latest.kmz")
    def test_unknown_satellite_never_projected(self):
        self.assertFalse(k.marker(ET.Element("Folder"),dict(self.rows[0],satellite=99),m.BASE,False))
if __name__=="__main__":unittest.main()
