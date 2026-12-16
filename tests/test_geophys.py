"""Numerical contracts, provider archives, validation failures and export checks."""
import json,math,io,zipfile,tempfile,unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urljoin
import numpy as np
from PIL import Image
from live_engine.geophys_catalog import CATALOG,SWPC
from live_engine.geophys_sources import parse,point_grid,Grid,earthquakes,volcanoes,series,relief
from live_engine.geophys_store import (manifest,get,put,sha,tec_catalogue,allowed_source,decode_verified,validate_meta,refresh)
from live_engine.geophys_models import (axes,sample,normal_gravity,gravity_grid,wmm_grid,seismic_density,
    rotate_point,drift_track,tsunami_speed,tsunami_curve,geothermal_profile,heatflow_csv,tec_csv,split_line,R_KM)
from live_engine.geophys_render import map_rgba,globe_rgba,colorize,limits
from live_engine.geophys_kml import grid_kmz,point_kmz,lines_kmz,chart_kmz,series_image,network_links,NS
from live_engine.geophys_remote import read_index,read_product
from live_engine.page_router import numbered_pages

ROOT=Path(__file__).resolve().parents[1]
ARCH=ROOT/"data/geophys/archived"
KMZ=ROOT/"google_earth/geophys_archived"
NSMAP={"k":NS}

def raw_for(key):
    m=manifest(ARCH)["products"][key]
    return (ARCH/m["file"]).read_bytes(),m

def make_kp(stamp="2026-12-15T00:00:00",kp=2):
    return json.dumps([{"time_tag":stamp,"Kp":kp}]).encode()

def tiny_grid():
    return Grid(np.array([-45.,45.]),np.array([-135.,-45.,45.,135.]),np.array([[1.,2.,3.,4.],[5.,6.,np.nan,8.]]),"test")

class ArchiveTests(unittest.TestCase):
    def test_all_eight(self):
        expected={"earthquakes","plates","volcanoes","kp","wind","mag","aurora","relief"}
        self.assertEqual(set(manifest(ARCH)["products"]),expected)
        for k in expected:
            with self.subTest(key=k):
                d,m=get(ARCH,k)
                self.assertEqual(d.count,m["count"])
                self.assertEqual(m["sha256"],sha(raw_for(k)[0]))
    def test_earthquake_count(self):
        d,m=get(ARCH,"earthquakes")
        self.assertEqual(d.count,1951)
        self.assertEqual(d.details["excluded_non_earthquakes"],37)
        self.assertEqual(d.details["reported_features"],1988)
        self.assertTrue(all(r["depth_km"] is not None for r in d.data))
    def test_plates(self):
        d,_=get(ARCH,"plates");self.assertEqual(d.count,241)
        self.assertTrue(all(len(r["points"])>=2 for r in d.data))
    def test_volcanoes(self):
        d,_=get(ARCH,"volcanoes");self.assertEqual(d.count,1209)
        self.assertEqual(len({x["id"] for x in d.data}),1209)
    def test_rtsw_active(self):
        for key,count in [("wind",1434),("mag",1436)]:
            d,m=get(ARCH,key);self.assertEqual(d.count,count)
            self.assertTrue(all("overall_quality" in r and "source" in r for r in d.data))
            self.assertTrue(all(a["time"]<=b["time"] for a,b in zip(d.data,d.data[1:])))
    def test_aurora_shape_and_times(self):
        d,_=get(ARCH,"aurora");self.assertEqual(d.data.values.shape,(181,360))
        self.assertEqual(d.count,65160);self.assertGreater(d.details["forecast_time"],d.details["observation_time"])
        self.assertEqual(d.data.lon.min(),-180);self.assertEqual(d.data.lon.max(),179)
    def test_relief_numeric(self):
        d,_=get(ARCH,"relief");self.assertEqual(d.data.values.shape,(91,180))
        self.assertEqual(d.count,16380);self.assertLess(d.data.values.min(),-5000);self.assertGreater(d.data.values.max(),4000)
    def test_tec_catalogue_not_numeric(self):
        raw=(ARCH/"tec_catalogue.json").read_bytes()
        self.assertEqual(sha(raw),(ARCH/"tec_catalogue_sha256.txt").read_text().strip())
        self.assertEqual(len(tec_catalogue(raw)),4466)
        self.assertNotIn("tec",manifest(ARCH)["products"])
    def test_tamper_rejected(self):
        raw,m=raw_for("kp")
        with self.assertRaises(ValueError):decode_verified("kp",raw+b" ",m)
    def test_path_rejected(self):
        _,m=raw_for("kp")
        with self.assertRaises(ValueError):validate_meta("kp",{**m,"file":"../../secret.json"})
    def test_kind_rejected(self):
        raw,m=raw_for("aurora")
        with self.assertRaises(ValueError):decode_verified("aurora",raw,{**m,"kind":"observations"})
    def test_atomic_failure_retains(self):
        with tempfile.TemporaryDirectory() as root:
            m=put(root,"kp",make_kp(),CATALOG["kp"].urls[0])
            with self.assertRaises(ValueError):put(root,"kp",make_kp(kp=12),CATALOG["kp"].urls[0])
            self.assertEqual(manifest(root)["products"]["kp"]["sha256"],m["sha256"])
    def test_stale_retains(self):
        with tempfile.TemporaryDirectory() as root:
            m=put(root,"kp",make_kp(),CATALOG["kp"].urls[0])
            with self.assertRaisesRegex(ValueError,"regressed"):
                put(root,"kp",make_kp("2026-12-14T00:00:00"),CATALOG["kp"].urls[0])
            self.assertEqual(manifest(root)["products"]["kp"]["sha256"],m["sha256"])
    def test_refresh_partial_status(self):
        with tempfile.TemporaryDirectory() as root:
            def fake(k):
                if k=="kp":return {"valid_time":"2026-12-15T00:00:00Z","count":1}
                raise OSError("provider unavailable")
            with patch("live_engine.geophys_store.attempt",side_effect=lambda root,k:fake(k)):
                r=refresh(root,["kp","tec"])
            self.assertEqual(r["kp"]["status"],"ok")
            self.assertEqual(r["tec"]["status"],"failed")
            self.assertTrue((Path(root)/"last_refresh.json").exists())

class ParsingTests(unittest.TestCase):
    def test_null_magnitude(self):
        x={"type":"FeatureCollection","metadata":{"count":1,"generated":10000},"features":[{"id":"x","properties":{"type":"earthquake","mag":None,"time":1000},"geometry":{"type":"Point","coordinates":[1,2,-.5]}}]}
        self.assertIsNone(earthquakes(x).data[0]["magnitude"])
    def test_earthquake_count_mismatch(self):
        with self.assertRaises(ValueError):earthquakes({"type":"FeatureCollection","metadata":{"count":1},"features":[]})
    def test_volcano_partial(self):
        with self.assertRaises(ValueError):volcanoes({"type":"FeatureCollection","numberReturned":0,"numberMatched":100,"features":[]})
    def test_kp_range(self):
        with self.assertRaises(ValueError):series([{"time_tag":"2026-12-15T00:00:00","Kp":10}],"kp")
    def test_active_and_missing(self):
        d=series([{"time_tag":"2026-12-15T00:00:00","active":True,"proton_speed":None,"source":"A","overall_quality":3},
                  {"time_tag":"2026-12-15T00:01:00","active":False,"proton_speed":300}],"wind")
        self.assertEqual(d.count,1);self.assertIsNone(d.data[0]["proton_speed"]);self.assertEqual(d.data[0]["overall_quality"],3)
    def test_duplicate_active_rejected(self):
        r={"time_tag":"2026-12-15T00:00:00","active":True,"bt":5}
        with self.assertRaises(ValueError):series([r,r],"mag")
    def test_bad_relief_schema(self):
        with self.assertRaises(ValueError):relief(b"lat,lon,height\nno,units,known\n")
    def test_tec_path_date_validation(self):
        u=SWPC+"/products/glotec/geojson_2d_urt/glotec_icao_20261215T000000Z.geojson"
        self.assertTrue(allowed_source("tec",u,"2026-12-15T00:00:00Z"))
        self.assertFalse(allowed_source("tec",u,"2026-12-15T00:01:00Z"))
        self.assertFalse(allowed_source("tec","https://example.com"+u.split("noaa.gov")[1],"2026-12-15T00:00:00Z"))
    def test_tec_fixture_parser(self):
        fs=[{"geometry":{"type":"Point","coordinates":[x,y]},"properties":{"tec":5}} for y in [-45,45] for x in [-135,-45,45,135]]
        d=parse("tec",json.dumps({"type":"FeatureCollection","features":fs}).encode(),"2026-12-15T00:00:00Z")
        self.assertEqual(d.data.unit,"TECU");self.assertEqual(d.count,8)
    def test_tec_csv_missing(self):
        raw=b"longitude,latitude,tec_tecu\n"+b"\n".join(f"{x},{y},{'' if x==45 and y==45 else 5}".encode() for y in [-45,45] for x in [-135,-45,45,135])
        g,m=tec_csv(raw,"2026-12-15T00:00:00Z","fixture, not data")
        self.assertEqual(m["kind"],"user_supplied_unverified");self.assertTrue(np.isnan(g.values[1,2]))
    def test_grid_irregular(self):
        with self.assertRaises(ValueError):point_grid([(x,y,1) for x in [-170,-40,40,130] for y in [-45,45]],"x")
    def test_grid_conflict(self):
        pts=[(x,y,1) for x in [-180,-90,0,90] for y in [-45,45]]
        with self.assertRaises(ValueError):point_grid(pts+[(180,45,2)],"x")

class ModelTests(unittest.TestCase):
    def test_normal_gravity(self):
        self.assertAlmostEqual(float(normal_gravity(0)),9.7803253359,10)
        self.assertAlmostEqual(float(normal_gravity(90)),9.8321849378,8)
        self.assertAlmostEqual(float(normal_gravity(-45)),float(normal_gravity(45)),10)
    def test_gravity_grid(self):
        g=gravity_grid();self.assertEqual(g.values.shape,(90,180));self.assertTrue(np.allclose(g.values[:,0],g.values[:,-1]))
    def test_wmm_reference_point(self):
        from pygeomag import GeoMag
        m=GeoMag(base_year=2025)
        self.assertAlmostEqual(m.calculate(47.6205,-122.3493,0,2025.25).d,15.065629638512593,places=7)
    def test_wmm_grid(self):
        g=wmm_grid(2026.0,step=15)
        self.assertEqual(g.values.shape,(12,24))
        self.assertTrue((g.values>15000).all());self.assertTrue((g.values<80000).all())
    def test_wmm_blackouts(self):
        g=wmm_grid(2026.0,"declination (°)",step=5)
        self.assertTrue(np.isnan(g.values).any());self.assertTrue(np.isfinite(g.values).any())
    def test_wmm_expired(self):
        with self.assertRaises(ValueError):wmm_grid(2030.)
    def test_euler_pole(self):
        lon,lat=rotate_point(0,0,0,90,90);self.assertAlmostEqual(lon,90);self.assertAlmostEqual(lat,0,10)
    def test_euler_inverse(self):
        x,y=rotate_point(30,10,-70,40,31);a,b=rotate_point(x,y,-70,40,-31)
        self.assertAlmostEqual(a,30);self.assertAlmostEqual(b,10)
    def test_drift_track_start(self):
        t=drift_track(30,10,0,90,1,20)
        self.assertAlmostEqual(t[0]["lon"],30);self.assertAlmostEqual(t[-1]["lon"],50)
    def test_tsunami_speed_and_curve(self):
        c=tsunami_speed(4000);self.assertAlmostEqual(c,math.sqrt(9.80665*4000))
        x,y=tsunami_curve(4000,1000);self.assertAlmostEqual(y[-1],1000000/c/3600)
    def test_tsunami_invalid_depth(self):
        with self.assertRaises(ValueError):tsunami_speed(0)
    def test_geothermal_flux(self):
        z,t,q=geothermal_profile();self.assertAlmostEqual(t[-1],140);self.assertAlmostEqual(q,62.5)
    def test_heatflow_import(self):
        rows=heatflow_csv(b"station,longitude,latitude,heat_flow_mw_m2\nX,1,2,85\n",65)
        self.assertEqual(rows[0]["anomaly_mw_m2"],20)
    def test_heatflow_bad_units(self):
        with self.assertRaises(ValueError):heatflow_csv(b"station,longitude,latitude,heat_flow_w_m2\nX,1,2,85\n",65)
    def test_seismic_density_conservation(self):
        rows=[{"lon":180,"lat":0,"magnitude":3},{"lon":0,"lat":90,"magnitude":3},{"lon":40,"lat":5,"magnitude":1}]
        g,n=seismic_density(rows,2.5);self.assertEqual(n,2)
        area=R_KM**2*np.deg2rad(10)*np.diff(np.sin(np.deg2rad(np.arange(-90,91,10))))
        self.assertAlmostEqual(float(np.sum(g.values*area[:,None]/1e6)),2)
    def test_seam_split(self):
        partes=split_line([(170,0),(-170,20)])
        self.assertEqual(partes[0][-1],(180,10));self.assertEqual(partes[1][0],(-180,10))
    def test_sample_periodic_and_mask(self):
        g=tiny_grid();self.assertEqual(float(sample(g,225,-45)),1)
        self.assertTrue(np.isnan(float(sample(g,45,45))))
    def test_raster_north_up_and_missing(self):
        im=map_rgba(tiny_grid(),(1,8),"thermal",180);a=np.array(im)
        self.assertEqual(a.shape,(90,180,4));self.assertEqual(a[10,110,3],0)
        self.assertTrue(np.all(a[80,:,3]==255))
    def test_globe_disk(self):
        a=np.array(globe_rgba(tiny_grid(),(1,8),size=100))
        self.assertEqual(a[0,0,3],0);self.assertGreater(a[60,50,3],0)

class ExportTests(unittest.TestCase):
    def test_grid_kmz_georeference(self):
        raw=grid_kmz("Fixture",tiny_grid(),{"kind":"synthetic_fixture"},(1,8))
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            self.assertIsNone(z.testzip());doc=ET.fromstring(z.read("doc.kml"))
            boxes=doc.findall(".//k:LatLonBox",NSMAP);self.assertEqual(len(boxes),2)
            self.assertEqual(boxes[0].findtext("k:west",namespaces=NSMAP),"-180")
            self.assertEqual(boxes[1].findtext("k:east",namespaces=NSMAP),"180")
            self.assertEqual(Image.open(io.BytesIO(z.read("west.png"))).size,(360,360))
    def test_series_nonspatial(self):
        d,m=get(ARCH,"kp");raw=chart_kmz("Kp",series_image("kp",d.data,"Kp"),m)
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            x=ET.fromstring(z.read("doc.kml"))
            self.assertEqual(len(x.findall(".//k:ScreenOverlay",NSMAP)),1)
            self.assertEqual(len(x.findall(".//k:GroundOverlay",NSMAP)),0)
            self.assertEqual(len(x.findall(".//k:Placemark",NSMAP)),0)
    def test_point_time(self):
        d,m=get(ARCH,"earthquakes")
        with zipfile.ZipFile(io.BytesIO(point_kmz("EQ",d.data[:1],m,"earthquakes"))) as z:
            x=ET.fromstring(z.read("doc.kml"));self.assertEqual(x.findtext(".//k:when",namespaces=NSMAP),d.data[0]["time"])
    def test_bundled_geophys_kmz(self):
        files=list(KMZ.glob("*.kmz"));self.assertEqual(len(files),19)
        for p in files:
            with self.subTest(file=p.name),zipfile.ZipFile(p) as z:
                self.assertIsNone(z.testzip());ET.fromstring(z.read("doc.kml"));self.assertIn("kind",json.loads(z.read("metadata.json")))
    def test_static_preview_checksums(self):
        p=ROOT/"frontend/geophys_archived";x=json.loads((p/"viewer.json").read_bytes())
        self.assertEqual(len(x["products"]),19)
        for r in x["products"].values():
            self.assertEqual(sha((p/r["preview"]).read_bytes()),r["preview_sha256"])
    def test_network_links_https(self):
        with self.assertRaises(ValueError):network_links("http://example.org",["kp_Kp"])
        x=ET.fromstring(network_links("https://example.org/geophys",["kp_Kp"]))
        self.assertEqual(x.findtext(".//k:href",namespaces=NSMAP),"https://example.org/geophys/kp_Kp.kmz")
    def test_numbered_router(self):
        p=numbered_pages(ROOT/"pages");self.assertEqual(len(p),85)
        self.assertTrue(p[-1].name.startswith("106_"));self.assertTrue(p[-7].name.startswith("100_"))

class RemoteTests(unittest.TestCase):
    def test_remote_roundtrip(self):
        url="https://example.org/geophys/index.json";idx=manifest(ARCH)
        payload={url:(ARCH/"index.json").read_bytes()}
        m=idx["products"]["kp"];payload[urljoin(url,m["file"])]=(ARCH/m["file"]).read_bytes()
        class Response(io.BytesIO):
            def __init__(self,b,u):super().__init__(b);self.u=u
            def geturl(self):return self.u
        def opener(req,timeout):return Response(payload[req.full_url],req.full_url)
        r=read_index(url,opener);d,m=read_product(url,r,"kp",opener);self.assertEqual(d.count,58)
    def test_remote_reject_path(self):
        with self.assertRaises(ValueError):read_index("https://example.org/anything")

if __name__=="__main__":unittest.main()
