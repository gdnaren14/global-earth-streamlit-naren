import unittest,io,json,hashlib
import numpy as np
import pandas as pd
from zipfile import ZipFile
from xml.etree import ElementTree as ET
from unittest.mock import patch
from live_engine.coastal_v10d import terrain as t,hydraulics as h,satellite as s,exports as e,providers as p
D=p.DATA
def example(name):return pd.read_csv(D/"templates"/name)
class Terrain(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.g=t.dem((D/"archive/etopo_2022_region.csv").read_bytes(),True);cls.r=t.drainage(cls.g)
    def test_source(self):
        m=json.loads((D/"archive/terrain_provenance.json").read_text())
        self.assertEqual(hashlib.sha256((D/"archive/etopo_2022_region.csv").read_bytes()).hexdigest(),m["sha256"])
        self.assertEqual(self.g.z.shape,(81,101))
    def test_terminal_conservation(self):
        to,area,count,*_=self.r
        self.assertAlmostEqual(area[to==-1].sum(),self.g.area[to!=-2].sum(),places=7)
        self.assertEqual(count[to==-1].sum(),(to!=-2).sum())
    def test_downhill(self):
        to=self.r[0];src=np.flatnonzero(to.ravel()>=0)
        self.assertTrue((self.g.z.ravel()[src]>self.g.z.ravel()[to.ravel()[src]]).all())
    def test_watershed(self):
        i,j=np.unravel_index(np.argmax(self.r[1]),self.g.z.shape);m=t.watershed(self.g,self.r,i,j)
        self.assertEqual(m.sum(),self.r[2][i,j]);self.assertAlmostEqual(self.g.area[m].sum(),self.r[1][i,j])
    def test_network(self):
        d=t.network(self.g,self.r,250)
        self.assertGreater(len(d),0);self.assertTrue((d.upstream_km2>=250).all())
    def test_duplicate(self):
        d=example("dem_template.csv");d.iloc[3,:2]=d.iloc[2,:2]
        with self.assertRaises(ValueError):t.grid(d,"elevation_m")
    def test_flat(self):
        d=example("dem_template.csv");d.elevation_m=10;g=t.grid(d,"elevation_m");r=t.drainage(g)
        self.assertTrue((r[0]==-1).all());self.assertEqual(r[2].sum(),4)
    def test_unknown(self):
        d=example("dem_template.csv");d.loc[0,"elevation_m"]=np.nan
        self.assertEqual(t.drainage(t.grid(d,"elevation_m"))[0][0,0],-2)
    def test_kmz(self):
        with ZipFile(io.BytesIO(e.grid_kmz(self.g,self.g.z,"test","model"))) as z:
            self.assertEqual(set(z.namelist()),{"doc.kml","overlay.png"});ET.fromstring(z.read("doc.kml"))
class Hydro(unittest.TestCase):
    def test_curve(self):self.assertAlmostEqual(h.storage_curve(example("storage_curve_example.csv"),[101.5])[0],165000)
    def test_no_extrapolation(self):
        with self.assertRaises(ValueError):h.storage_curve(example("storage_curve_example.csv"),[110])
    def test_bad_curve(self):
        d=example("storage_curve_example.csv");d.loc[2,"storage_m3"]=1
        with self.assertRaises(ValueError):h.storage_curve(d,[101.5])
    def test_balance(self):
        d=h.balance(example("water_balance_example.csv"),1e6)
        self.assertEqual(d.calculated_storage_m3.tolist(),[1086500,1042800,1042800]);self.assertTrue((d.observed_minus_calculated_m3==0).all())
    def test_balance_gap(self):
        d=example("water_balance_example.csv").iloc[[0,2]]
        with self.assertRaises(ValueError):h.balance(d,1e6)
    def test_negative_storage(self):
        with self.assertRaises(ValueError):h.balance(example("water_balance_example.csv"),0-1)
    def test_manning(self):
        d=h.manning([2],4,0,.04,.001);a=8;r=1
        self.assertAlmostEqual(d.discharge_m3_s[0],a*r**(2/3)*.001**.5/.04)
    def test_rain_gap(self):
        d=example("rainfall_template.csv").iloc[[0,2,3]]
        out,stat=h.rainfall_summary(d,2);self.assertEqual(stat["missing_days"],1);self.assertEqual(out.rolling_mm.notna().sum(),1)
    def test_negative_rain(self):
        d=example("rainfall_template.csv");d.loc[1,"precipitation_mm"]=-1
        with self.assertRaises(ValueError):h.rainfall_summary(d,2)
class Satellite(unittest.TestCase):
    def test_water(self):
        g,z,a=s.class_change(example("water_pair_template.csv"));self.assertEqual(np.sum(z==3),1);self.assertEqual(np.sum(z==2),1);self.assertEqual(np.sum(z==1),1);self.assertEqual(np.isnan(z).sum(),1)
        self.assertAlmostEqual(a["paired_valid_km2"]+a["excluded_km2"],g.area.sum())
    def test_sar(self):
        g,z,a=s.class_change(example("sar_pair_template.csv"),True)
        self.assertGreater(a["candidate_new_water_km2"],0);self.assertTrue(np.isnan(z[1,1]))
    def test_invalid_water(self):
        d=example("water_pair_template.csv");d.loc[0,"before_water"]=10
        with self.assertRaises(ValueError):s.class_change(d)
    def test_swot(self):
        x=s.swot(example("swot_observations_template.csv"),[0]);self.assertTrue(x.accepted.all())
        x=s.swot(example("swot_observations_template.csv"),[1]);self.assertFalse(x.accepted.any())
    def test_history(self):
        d=example("flood_history_template.csv");self.assertEqual(len(s.history(d)),1);d["mapped_water_km2"]=99
        with self.assertRaises(ValueError):s.history(d)
    def test_cmr_mock(self):
        obj={"feed":{"entry":[{"producer_granule_id":"mock","links":[{"href":"https://example.com/data"},{"href":"http://invalid"}]}]}}
        with patch.object(p,"request",return_value=obj):
            r=p.catalogue("SWOT rivers")
        self.assertEqual(r["entries"][0]["links"],["https://example.com/data"]);self.assertIn("metadata only",r["kind"])
    def test_catalogues(self):
        for name in ("sar_catalogue","optical_catalogue","swot_rivers","swot_lakes"):
            obj,where=p.read_snapshot(name);self.assertTrue(obj["entries"]);self.assertEqual(len(obj["entries"]),12)
    def test_annual(self):
        a,_=p.rainfall_archive();self.assertEqual(len(a["series"]),6)
        for x in a["series"]:self.assertEqual(len(x["date_utc"]),365)
class ArchiveTest(unittest.TestCase):
    def test_query_archive(self):
        from live_engine.coastal_v10d import archive as a
        d=pd.read_csv(D/"archive/flood_archive_catalogue.csv")
        r=a.query(d,"2025-01-01","2025-12-31","VIIRS");self.assertEqual(len(r),1);self.assertTrue(r.mapped_water_km2.isna().all())
        self.assertEqual(len(a.query(d,"2025-01-01","2025-12-31","' OR 1=1 --")),0)
        self.assertTrue(a.db_bytes(d).startswith(b"SQLite format 3"))
    def test_custom_colormap(self):
        from matplotlib.colors import ListedColormap
        g,z,_=s.class_change(example("water_pair_template.csv"))
        with ZipFile(io.BytesIO(e.grid_kmz(g,z,"classes","SYNTHETIC",ListedColormap(["gray","blue","orange","green"]),0,3))) as zf:
            self.assertEqual(zf.testzip(),None)
