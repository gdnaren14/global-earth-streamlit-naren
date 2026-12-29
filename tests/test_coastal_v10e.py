import unittest,io,json,tempfile
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile
from xml.etree import ElementTree as ET
import numpy as np
import pandas as pd
from live_engine.coastal_v10e import providers as p,analysis as a,imd,exports as e
D=p.DATA
def series(days,values):return pd.DataFrame({"time_utc":days,"precipitation_sum":values})
def pulse():return pd.read_csv(D/"templates/hourly_rain_template.csv")
class Rain(unittest.TestCase):
    def test_known_season(self):
        t=pd.date_range("2025-01-01","2025-12-31");d=series(t,np.ones(len(t)));q=a.seasonal(d,[6,7,8,9]).iloc[0]
        self.assertEqual(q.complete_sum_mm,122);self.assertEqual(q.coverage,1)
    def test_missing_season_day(self):
        t=pd.date_range("2025-06-01","2025-09-30");d=series(t,np.ones(len(t))).drop(index=5);q=a.seasonal(d,[6,7,8,9]).iloc[0]
        self.assertEqual(q.valid_days,121);self.assertTrue(np.isnan(q.complete_sum_mm))
    def test_leap_month(self):
        t=pd.date_range("2024-02-01","2024-02-29");self.assertEqual(a.monthly(series(t,np.ones(29))).rainfall_mm.iloc[0],29)
    def test_partial_month(self):
        d=series(["2025-02-01","2025-02-02"],[5,6]);self.assertTrue(np.isnan(a.monthly(d).rainfall_mm.iloc[0]))
    def test_threshold_group_and_gap(self):
        d=series(["2025-07-01","2025-07-02","2025-07-04","2025-07-05"],[60,80,70,10]);m,s,z=a.extremes(d,50,2)
        self.assertEqual(len(z),2);self.assertEqual(z.days.tolist(),[2,1]);self.assertEqual(s["missing_days"],1);self.assertEqual(s["max_rolling_mm"],140)
    def test_negative_rejected(self):
        with self.assertRaises(ValueError):a.extremes(series(["2025-01-01"],[-1]))
    def test_duplicate_rejected(self):
        with self.assertRaises(ValueError):a.regular(series(["2025-01-01","2025-01-01"],[2,3]),"precipitation_sum")
    def test_archive_rain(self):
        o,_=p.read_snapshot("global_rainfall");self.assertEqual(len(o["series"]),16);self.assertEqual(sum(len(x["time_utc"]) for x in o["series"]),5840)
        self.assertEqual(sum(sum(v is not None for v in x["values"]["precipitation_sum"]) for x in o["series"]),5840)
    def test_transect(self):
        o,_=p.read_snapshot("ghats_transect");r=a.transect(o,[6,7,8,9]);self.assertEqual(len(r),8);self.assertEqual(r.rainfall_mm.notna().sum(),8)
class Moisture(unittest.TestCase):
    def test_from_direction(self):
        q,u,v=a.moisture(20,100,10,270,850);self.assertGreater(q,0);self.assertAlmostEqual(float(u),float(q)*10);self.assertAlmostEqual(float(v),0,places=12)
    def test_dry(self):
        q,u,v=a.moisture(10,0,5,0,700);self.assertEqual(float(q),0)
    def test_invalid_mask(self):
        for rh in (-1,101,np.nan):self.assertTrue(np.isnan(a.moisture(20,rh,10,90,850)[0]))
    def test_integral(self):
        vals={"surface_pressure":[900],"total_column_integrated_water_vapour":[30]}
        for h in p.PRESSURES:
            for k,v in (("temperature",20),("relative_humidity",50),("wind_speed",10),("wind_direction",270)):vals[f"{k}_{h}hPa"]=[v]
        obj={"series":[dict(site="test",grid=[12,75],time_utc=["2025-01-01T00:00"],values=vals)]};r=a.partial_transport(obj).iloc[0]
        q=[float(a.moisture(20,50,10,270,h)[0]) for h in p.PRESSURES];expected=(.5*(q[0]+q[1])*15000+.5*(q[1]+q[2])*20000)*10/9.80665
        self.assertAlmostEqual(r.partial_east_kg_m_s,expected);self.assertAlmostEqual(r.partial_north_kg_m_s,0,places=10)
        vals["surface_pressure"]=[800];self.assertTrue(np.isnan(a.partial_transport(obj).iloc[0].partial_magnitude_kg_m_s))
    def test_actual_arrays(self):
        obj,_=p.read_snapshot("regional_moisture");d=a.partial_transport(obj);self.assertEqual(len(d),1152);self.assertTrue(d.partial_magnitude_kg_m_s.notna().any());self.assertTrue((d.tcwv_kg_m2.dropna()>=0).all())
class Hydrology(unittest.TestCase):
    def test_mass_runoff(self):
        d=a.runoff_reference(pulse(),20,5,3);self.assertAlmostEqual(d.rain_mm.sum(),d.loss_mm.sum()+d.routed_out_mm.sum()+d.storage_mm.iloc[-1],places=9)
    def test_mass_urban(self):
        d=a.waterlogging_reference(pulse(),.7,5,12,10);self.assertAlmostEqual(d.rain_mm.sum(),d.loss_mm.sum()+d.drained_mm.sum()+d.overflow_mm.sum()+d.storage_equivalent_mm.iloc[-1],places=9);self.assertGreater(d.overflow_mm.sum(),0)
    def test_no_rain(self):
        d=pulse();d.rain_mm=0;self.assertEqual(a.runoff_reference(d,20,5,3).routed_out_mm.sum(),0)
    def test_no_missing_hour(self):
        with self.assertRaises(ValueError):a.runoff_reference(pulse().drop(index=3),20,5,3)
    def test_waterlogging_full_drain(self):
        d=a.waterlogging_reference(pulse(),1.,0,100,0);self.assertEqual(d.overflow_mm.sum(),0);self.assertEqual(d.storage_equivalent_mm.sum(),0)
    def test_invalid_param(self):
        with self.assertRaises(ValueError):a.waterlogging_reference(pulse(),1.1,0,10,20)
    def test_cyclone(self):
        obj,_=p.read_snapshot("fengal_rainfall");t=pd.read_csv(D/"archive/ibtracs_NI_2015_2024.csv");d=a.cyclone_rain(t[t.NAME=="FENGAL"],obj["series"][0],300)
        self.assertEqual(len(d),12);self.assertTrue(d.min_sampled_track_distance_km.notna().any())
    def test_distance(self):self.assertAlmostEqual(float(a.haversine(0,179,0,-179)),222.39,places=1)
    def test_joint(self):
        w={"time_utc":["2025-01-01T00:00","2025-01-01T01:00","2025-01-01T02:00"],"values":{"precipitation":[10,20,None]}}
        m={"time_utc":["2025-01-01T01:00","2025-01-01T02:00"],"values":{"sea_level_height_msl":[1,2],"wave_height":[3,3]}}
        d=a.compound(w,m,10,.5);self.assertEqual(len(d),2);self.assertEqual(int(d.paired_valid.sum()),1);self.assertEqual(d.joint_threshold_exceedance.iloc[0],True);self.assertTrue(pd.isna(d.joint_threshold_exceedance.iloc[1]))
    def test_actual_pair(self):
        w,_=p.read_snapshot("coastal_weather");m,_=p.read_snapshot("coastal_marine");d=a.compound(w["series"][0],m["series"][0],10,.5);self.assertGreater(len(d),0)
class ImportExport(unittest.TestCase):
    def test_csv_missing(self):
        d=imd.csv_grid((D/"templates/imd_grid_template.csv").read_bytes());self.assertEqual(len(d),4);self.assertEqual(d.rain_mm.isna().sum(),1)
    def test_csv_bad_coordinates(self):
        with self.assertRaises(ValueError):imd.csv_grid(b"latitude,longitude,rain_mm\n100,70,5\n")
    def test_nc(self):
        from netCDF4 import Dataset
        with tempfile.TemporaryDirectory() as tmp:
            f=Path(tmp)/"fixture.nc"
            with Dataset(f,"w",format="NETCDF4") as n:
                for k,d in (("time",2),("lat",2),("lon",3)):n.createDimension(k,d)
                t=n.createVariable("time","f8",("time",));t.units="days since 2025-01-01";t[:]=[0,1]
                y=n.createVariable("lat","f4",("lat",));y.units="degrees_north";y[:]=[12,13]
                x=n.createVariable("lon","f4",("lon",));x.units="degrees_east";x[:]=[74,75,76]
                v=n.createVariable("rain","f4",("time","lon","lat"),fill_value=-9999.);v.units="mm";v[:]=np.array([[[1,2],[3,4],[5,6]],[[10,20],[30,40],[50,-9999]]])
            raw=f.read_bytes();self.assertEqual(len(imd.inventory(raw)),4)
            d,dt,md=imd.nc_grid(raw,"rain","lat","lon","time",1,1);self.assertEqual(len(d),6);self.assertEqual(d.rain_mm.isna().sum(),1);self.assertEqual(dt,"2025-01-02T00:00:00");self.assertEqual(d.loc[(d.latitude==13)&(d.longitude==75),"rain_mm"].iloc[0],40)
    def test_kmz_point(self):
        d=pd.DataFrame({"latitude":[12],"longitude":[75],"site":["x"],"v":[10]})
        with ZipFile(io.BytesIO(e.points(d,"test","note","v","mm"))) as z:self.assertIsNone(z.testzip());root=ET.fromstring(z.read("doc.kml"));self.assertEqual(len(root.findall(".//{"+e.NS+"}Placemark")),1)
    def test_kmz_vectors(self):
        d=pd.DataFrame({"latitude":[12],"longitude":[75],"site":["x"],"partial_east_kg_m_s":[100],"partial_north_kg_m_s":[0],"time_utc":["2025-01-01"]})
        with ZipFile(io.BytesIO(e.vectors(d,"test","note"))) as z:self.assertEqual(len(ET.fromstring(z.read("doc.kml")).findall(".//{"+e.NS+"}LineString")),3)
class Provider(unittest.TestCase):
    def test_invalid_units(self):
        raw={"utc_offset_seconds":0,"latitude":12,"longitude":75,"daily":{"time":["2025-01-01"],"precipitation_sum":[5]},"daily_units":{"precipitation_sum":"cm"}}
        with self.assertRaises(ValueError):p.parse(raw,{"x":(12,75)},"daily",{"precipitation_sum":"mm"},["2025-01-01"])
    def test_bad_hour_sequence(self):
        raw={"utc_offset_seconds":0,"hourly":{"time":["2025-01-01T00:00","2025-01-01T02:00"]},"hourly_units":{}}
        with self.assertRaises(ValueError):p.parse(raw,{"x":(12,75)},"hourly",{})
    def test_negative_precip(self):
        with self.assertRaises(ValueError):p.numeric([-1],1,"precipitation")
    def test_all_pairs_archive(self):
        for k in p.NAMES:self.assertTrue(p.read_snapshot(k)[0]["series"])
    def test_bad_point(self):
        with self.assertRaises(ValueError):p.checked_points({"x":(91,75)})
