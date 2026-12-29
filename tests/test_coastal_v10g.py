import unittest,tempfile,json,zipfile,io
from datetime import date
from pathlib import Path
from unittest.mock import patch
from xml.etree import ElementTree as ET
import numpy as np,pandas as pd
from live_engine.coastal_v10g import providers as p,analysis as a,exports as e
class AnalysisTests(unittest.TestCase):
    def test_north_heading(self):u,v=a.to_uv(2,0);self.assertAlmostEqual(u,0);self.assertAlmostEqual(v,2)
    def test_east_heading(self):u,v=a.to_uv(2,90);self.assertAlmostEqual(u,2);self.assertAlmostEqual(v,0)
    def test_south_heading(self):u,v=a.to_uv(2,180);self.assertAlmostEqual(v,-2)
    def test_west_heading(self):u,v=a.to_uv(2,270);self.assertAlmostEqual(u,-2)
    def test_negative_speed(self):
        with self.assertRaises(ValueError):a.to_uv(-1,0)
    def test_invalid_heading(self):
        with self.assertRaises(ValueError):a.to_uv(1,361)
    def test_vector_magnitude(self):self.assertEqual(a.speed(3,4),5)
    def test_distance(self):self.assertAlmostEqual(p.dist(0,0,0,1),111.195,places=2)
    def test_regions(self):
        d=pd.DataFrame(dict(lat=[10,11],lon=[70,90]));self.assertEqual(len(a.region(d,"Arabian Sea")),1);self.assertEqual(len(a.region(d,"Bay of Bengal")),1)
    def test_thermal_pairs_complete(self):
        d=p.load("upwelling")[0]["rows"];q=a.thermal_contrast(d);self.assertEqual(len(q),10);self.assertAlmostEqual(q.offshore.iloc[0]-q.coast.iloc[0],q.offshore_minus_coast_C.iloc[0])
    def test_unpaired_thermal_excluded(self):
        d=p.load("upwelling")[0]["rows"];self.assertEqual(len(a.thermal_contrast(d[1:])),9)
    def test_thermal_duplicates(self):
        d=p.load("upwelling")[0]["rows"]
        with self.assertRaises(ValueError):a.thermal_contrast(d+[d[0]])
    def test_eddy_high(self):
        z=np.zeros((9,9));z[4,4]=.4;x=a.eddy_candidates(np.arange(9)+5,np.arange(9)+50,z,4,.02);self.assertEqual(len(x),1);self.assertEqual(x[0]["kind"],"high");self.assertAlmostEqual(x[0]["ring_relief_m"],.4)
    def test_eddy_low(self):
        z=np.ones((9,9));z[4,4]=.3;x=a.eddy_candidates(np.arange(9)+5,np.arange(9)+50,z,4,.02);self.assertEqual(len(x),1);self.assertEqual(x[0]["kind"],"low")
    def test_eddy_missing_ring(self):
        z=np.zeros((9,9));z[4,4]=1;z[0,0]=np.nan;self.assertEqual(a.eddy_candidates(np.arange(9)+5,np.arange(9)+50,z),[])
    def test_eddy_equator_excluded(self):
        z=np.zeros((9,9));z[4,4]=1;self.assertEqual(a.eddy_candidates(np.arange(9)-4,np.arange(9)+50,z),[])
    def test_eddy_tied(self):
        z=np.zeros((9,9));z[4,4]=z[4,5]=1;self.assertEqual(a.eddy_candidates(np.arange(9)+5,np.arange(9)+50,z),[])
    def test_eddy_relief(self):
        z=np.ones((9,9))*.98;z[4,4]=1;self.assertEqual(a.eddy_candidates(np.arange(9)+5,np.arange(9)+50,z,min_relief=.03),[])
    def test_eddy_actual(self):
        d=p.load("sla")[0]["eddy_candidates"];self.assertGreater(len(d),0);self.assertTrue(all(abs(r["lat"])>=3 and r["ring_relief_m"]>=.008 for r in d))
    def series(self,days,values):return [dict(time=f"2025-01-{day:02}T12:00:00Z",grid="regional",lat=12.,lon=72.,category=v) for day,v in zip(days,values)]
    def test_mhw_5_consecutive(self):
        q=a.persistent_categories(self.series(range(1,6),[1]*5));self.assertEqual(q.positive_streak_days.iloc[0],5);self.assertTrue(q.at_least_5_days.iloc[0])
    def test_mhw_gap_breaks(self):
        q=a.persistent_categories(self.series([1,2,4,5,6],[1]*5));self.assertEqual(q.positive_streak_days.iloc[0],3);self.assertFalse(q.at_least_5_days.iloc[0])
    def test_mhw_zero_breaks(self):
        q=a.persistent_categories(self.series(range(1,6),[1,1,0,1,1]));self.assertEqual(q.positive_streak_days.iloc[0],2)
    def test_water_peak_and_count(self):
        r=[dict(time=f"2025-01-01T0{i}:00",sea_level_height_msl=v) for i,v in enumerate([.3,.8,.9,.1,.7])]
        s,q=a.summarize_water(r,.5);self.assertEqual(s["peak_m"],.9);self.assertEqual(s["above_samples"],3);self.assertEqual(q.above_hourly_samples.tolist(),[2,1])
    def test_water_missing_breaks(self):
        r=[dict(time=f"2025-01-01T0{i}:00",sea_level_height_msl=v) for i,v in enumerate([.8,None,.9])]
        s,q=a.summarize_water(r,.5);self.assertEqual(q.above_hourly_samples.tolist(),[1,1])
    def test_salinity_import(self):
        raw=b"time_utc,lat,lon,salinity,source\n2025-01-01T00:00:00Z,12,72,35,User fixture\n"
        d=a.salinity_csv(raw);self.assertEqual(d.salinity.iloc[0],35)
    def test_salinity_utc_required(self):
        raw=b"time_utc,lat,lon,salinity,source\n2025-01-01T00:00:00,12,72,35,User fixture\n"
        with self.assertRaises(ValueError):a.salinity_csv(raw)
    def test_salinity_range(self):
        raw=b"time_utc,lat,lon,salinity,source\n2025-01-01T00:00:00Z,12,72,60,User fixture\n"
        with self.assertRaises(ValueError):a.salinity_csv(raw)
    def test_water_equal_threshold(self):
        s,q=a.summarize_water([dict(time="2025-01-01T00:00",sea_level_height_msl=.5)],.5);self.assertEqual(s["above_samples"],0)
class ProviderTests(unittest.TestCase):
    def test_all_archive(self):
        for n in ("currents","coastal","sla","mhw","salinity_climatology","upwelling"):
            d,w=p.load(n);self.assertTrue(d["source"]);self.assertGreater(len(d["rows"]),0);self.assertIn(w,("archive","latest"))
    def test_currents_horizon(self):
        d=pd.DataFrame(p.load("currents")[0]["rows"]);self.assertEqual(d.site.nunique(),111);self.assertEqual(d.time.nunique(),72);self.assertTrue(d.offset_km.le(75).all())
    def test_coastal_horizon(self):
        d=pd.DataFrame(p.load("coastal")[0]["rows"]);self.assertEqual(d.site.nunique(),7);self.assertEqual(d.time.nunique(),120);self.assertTrue(d.offset_km.le(75).all())
    def test_sla_grid(self):
        d=pd.DataFrame(p.load("sla")[0]["rows"]);self.assertEqual(set(d.grid),{"global","regional"});self.assertTrue(d.sla_m.between(-4,4).all())
    def test_woa_label(self):
        d=p.load("salinity_climatology")[0];self.assertEqual(d["reference_period"],"1991–2020 December");self.assertEqual(d["returned_depth_m"],1.25);self.assertTrue(all(r["time"].startswith("climatology") for r in d["rows"]))
    def test_mhw_category(self):
        d=p.load("mhw")[0];self.assertTrue(all(0<=r["category"]<=5 for r in d["rows"]));self.assertEqual(len(d["files"])+len(d["failures"]),7)
    def marine_fixture(self):
        t=[f"2025-01-01T{i:02}:00" for i in range(24)]
        return {"latitude":12.0,"longitude":72.0,"utc_offset_seconds":0,"hourly_units":p.VARS.copy(),"hourly":{"time":t,**{k:[1.0]*24 for k in p.VARS}}}
    def test_marine_parser(self):
        r,e=p.parse_marine(json.dumps(self.marine_fixture()).encode(),[("p",12,72)],1);self.assertEqual(len(r),24);self.assertFalse(e)
    def test_marine_reject_unit(self):
        f=self.marine_fixture();f["hourly_units"]["ocean_current_velocity"]="km/h"
        with self.assertRaises(ValueError):p.parse_marine(json.dumps(f).encode(),[("p",12,72)],1)
    def test_marine_reject_offset(self):
        f=self.marine_fixture();r,e=p.parse_marine(json.dumps(f).encode(),[("p",0,0)],1);self.assertFalse(r);self.assertEqual(len(e),1)
    def test_marine_reject_non_utc(self):
        f=self.marine_fixture();f["utc_offset_seconds"]=3600
        with self.assertRaises(ValueError):p.parse_marine(json.dumps(f).encode(),[("p",12,72)],1)
    def test_marine_bad_time(self):
        f=self.marine_fixture();f["hourly"]["time"][3]=f["hourly"]["time"][2]
        with self.assertRaises(ValueError):p.parse_marine(json.dumps(f).encode(),[("p",12,72)],1)
    def test_checksum(self):
        with tempfile.TemporaryDirectory() as t,patch.object(p,"DATA",Path(t)):
            p.save("sla",{"rows":[{"time":"2025"}]},Path(t)/"archive");(Path(t)/"archive/sla.json").write_text("{}")
            with self.assertRaises(ValueError):p.load("sla")
    def test_refresh_failure(self):
        def bad():raise OSError("offline")
        with tempfile.TemporaryDirectory() as t,patch.object(p,"DATA",Path(t)),patch.object(p,"jobs",return_value={"sla":bad}):
            p.save("sla",{"rows":[{"time":"2025"}]},Path(t)/"archive");self.assertIn("failed",p.refresh()["sla"]["state"]);self.assertEqual(p.load("sla")[0]["rows"][0]["time"],"2025")
    def test_refresh_rollback(self):
        with tempfile.TemporaryDirectory() as t,patch.object(p,"DATA",Path(t)),patch.object(p,"jobs",return_value={"sla":lambda:{"rows":[{"time":"2024"}]}}):
            p.save("sla",{"rows":[{"time":"2025"}]},Path(t)/"archive");self.assertIn("failed",p.refresh()["sla"]["state"]);self.assertEqual(p.load("sla")[0]["rows"][0]["time"],"2025")
    def test_refresh_success(self):
        with tempfile.TemporaryDirectory() as t,patch.object(p,"DATA",Path(t)),patch.object(p,"jobs",return_value={"sla":lambda:{"rows":[{"time":"2026"}]}}):
            p.save("sla",{"rows":[{"time":"2025"}]},Path(t)/"archive");self.assertEqual(p.refresh()["sla"]["state"],"success");self.assertEqual(p.load("sla")[1],"latest")
    def test_retain_mhw_verified_prior_day(self):
        new={"rows":[{"time":"2026-12-21T12:00:00Z","grid":"regional","lat":1,"lon":2}],"files":[{"date":"2026-12-21"}],"failures":[{"date":"2026-12-20"},{"date":"2026-12-19"}]}
        old={"rows":[{"time":"2026-12-20T12:00:00Z","grid":"regional","lat":1,"lon":2}],"files":[{"date":"2026-12-20"}]}
        q=p.retain_mhw_days(new,old);self.assertEqual(q["retained_dates"],["2026-12-20"]);self.assertEqual(len(q["rows"]),2)
    def test_smap_bad_metadata_rejected(self):
        from netCDF4 import Dataset
        with tempfile.TemporaryDirectory() as t:
            f=Path(t)/"time.nc"
            with Dataset(f,"w") as ds:
                ds.createDimension("time",1);v=ds.createVariable("time","f8",("time",));v.units="seconds since 1970-01-01 00:00:00Z";v[:]=[-48408408000]
            with self.assertRaises(ValueError):p.parse_smap(f.read_bytes(),date(2026,12,10))
    def test_woa_no_timestamp_in_kml(self):
        b=e.build("WOA","Climatology",[dict(lat=12,lon=72,time="climatology_1991-2020-12",salinity=34)],"salinity","1")
        with zipfile.ZipFile(io.BytesIO(b)) as z:
            q=ET.fromstring(z.read("doc.kml"));self.assertIsNone(q.find(".//{"+e.K+"}TimeStamp"))
    def test_kmz_vector(self):
        b=e.build("vector","source",[dict(lat=12,lon=72,time="2025-01-01T12:00:00Z",speed=1,u=1,v=0)],"speed","m/s",True)
        with zipfile.ZipFile(io.BytesIO(b)) as z:
            self.assertIsNone(z.testzip());q=ET.fromstring(z.read("doc.kml"));self.assertIsNotNone(q.find(".//{"+e.K+"}LineString"));self.assertIsNotNone(q.find(".//{"+e.K+"}TimeStamp"))
    def test_dateline_vector_omitted_without_empty_placemark(self):
        rows=[dict(lat=0,lon=179.8,speed=1,u=1,v=0),dict(lat=0,lon=20,speed=1,u=1,v=0)]
        with zipfile.ZipFile(io.BytesIO(e.build("vector","source",rows,"speed","m/s",True))) as z:
            root=ET.fromstring(z.read("doc.kml"));pm=root.findall(".//{"+e.K+"}Placemark")
            self.assertEqual(len(pm),1);self.assertIsNotNone(pm[0].find(".//{"+e.K+"}LineString"))
if __name__=="__main__":unittest.main()
