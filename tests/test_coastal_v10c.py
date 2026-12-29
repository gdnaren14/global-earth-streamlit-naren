"""CH001–CH012 bounded regression, fixtures explicitly synthetic."""
import unittest,io,json,zipfile
from unittest.mock import patch
import numpy as np,pandas as pd,h5py
from shapely.geometry import box,mapping
from live_engine.coastal_v10c import providers as p,models as m,gis,imerg,exports
class Hydro(unittest.TestCase):
 def test_discharge_archive(self):
  obj,_=p.snapshot("discharge");self.assertEqual(len(p.rows(obj)),112)
 def test_ensemble_archive(self):
  obj,_=p.snapshot("ensemble");d=p.rows(obj);self.assertTrue((d.river_discharge_p25<=d.river_discharge_p75).all())
 def test_discharge_bad_unit(self):
  obj={"latitude":12,"longitude":74,"daily":{"time":["2025-01-01"],"river_discharge":[1]},"daily_units":{"river_discharge":"cm"}}
  with self.assertRaises(ValueError):p.parse_discharge(obj,[("x",12,74)],["river_discharge"],"test")
 def test_discharge_missing(self):
  raw={"latitude":12,"longitude":74,"daily":{"time":["2025-01-01"],"river_discharge":[None]},"daily_units":{"river_discharge":"m³/s"}}
  a=p.parse_discharge(raw,[("x",12,74)],["river_discharge"],"test");self.assertIsNone(a[0]["series"]["river_discharge"][0])
 def test_non_negative(self):
  raw={"latitude":12,"longitude":74,"daily":{"time":["2025-01-01"],"river_discharge":[-1]},"daily_units":{"river_discharge":"m³/s"}}
  with self.assertRaises(ValueError):p.parse_discharge(raw,[("x",12,74)],["river_discharge"],"test")
 def test_basin_match(self):self.assertEqual(len(gis.basin_membership([({},box(70,10,80,20))],12,74)),1)
 def test_rivers(self):self.assertEqual(len(gis.load_layer("rivers")),1455)
 def test_reservoir_geometry(self):self.assertEqual(len(gis.load_layer("reservoirs")),230)
 def test_area_change(self):
  a=box(0,0,1,1);b=box(.5,0,1.5,1);r=gis.compare(a,b)
  self.assertAlmostEqual(r["before_km2"],12363,delta=5);self.assertAlmostEqual(r["added_km2"],r["overlap_km2"],places=4)
 def test_polygon_union(self):
  f={"type":"FeatureCollection","features":[{"type":"Feature","properties":{},"geometry":mapping(box(1,1,2,2))}]}
  g=gis.flood_polygon(json.dumps(f).encode());self.assertGreater(gis.area_km2(g),10000)
 def test_reservoir_import(self):
  raw=b"site,lat,lon,time_utc,level_m,datum,source,storage_m3,capacity_m3\nTEST,12,74,2025-01-01T00:00:00Z,2,A,fixture,500,1000\n"
  self.assertEqual(m.reservoir(raw).storage_pct.iloc[0],50)
  with self.assertRaises(ValueError):m.reservoir(raw.replace(b",1000",b",0"))
 def test_reservoir_timestamp(self):
  raw=b"site,lat,lon,time_utc,level_m,datum,source\nT,12,74,2025-01-01,2,A,fixture\n"
  with self.assertRaises(ValueError):m.reservoir(raw)
 def test_rain_gap(self):
  with self.assertRaises(ValueError):m.rainfall(b"day_utc,rain_mm\n2025-01-01,5\n2025-01-03,0\n")
 def test_dam_import(self):
  self.assertEqual(len(m.dam_points(b"name,lat,lon,source\nTEST,10,20,fixture\n")),1)
 def test_runoff_mass(self):
  a=m.simulate([0,10,100,150,0,0],100,80,30,2,2)
  self.assertLess(a.balance_error_mm.abs().max(),1e-10)
  self.assertTrue((a.discharge_m3s>=0).all())
  self.assertAlmostEqual(30+a.rain_mm.sum(),a.evap_mm.sum()+a.outflow_mm.sum()+a.soil_mm.iloc[-1]+a.routing_mm.iloc[-1])
 def test_runoff_dry(self):
  self.assertTrue((m.simulate([0,0],10,20,0,2,1).discharge_m3s==0).all())
 def test_runoff_invalid(self):
  with self.assertRaises(ValueError):m.simulate([1],10,20,25,2,1)
 def test_tide_surge(self):
  r=m.tide_surge(b"time_utc,lat,lon,surge_m,tide_m,vertical_reference,surge_source,tide_source\n2025-01-01T00:00:00Z,10,20,-.3,1.5,TEST,A,B\n")
  self.assertAlmostEqual(r.still_water_estimate_m.iloc[0],1.2)
 def test_rise_fixture(self):
  df=p.parse_rise({"data":[{"attributes":{"dateTime":"2025-01-01T00:00:00Z","resultValue":100.2}}]})
  self.assertEqual(df.elevation_ft.iloc[0],100.2)
 def test_imerg_axes_mask(self):
  buf=io.BytesIO()
  with h5py.File(buf,"w") as f:
   g=f.create_group("Grid");g["lat"]=[10,11];g["lon"]=[70,71,72]
   d=g.create_dataset("precipitation",data=np.array([[[10,20],[30,-9999],[50,60]]],dtype="i2"))
   d.attrs["units"]="mm/day";d.attrs["_FillValue"]=-9999;d.attrs["scale_factor"]=.1
  data=buf.getvalue();self.assertEqual(len(imerg.dataset_inventory(data)),3)
  df,u=imerg.parse(data,"/Grid/lat","/Grid/lon","/Grid/precipitation","time,lon,lat",0,(69,9,73,12),1)
  self.assertEqual(u,"mm/day");self.assertEqual(df.precipitation.notna().sum(),5)
  self.assertEqual(df.loc[(df.lon==72)&(df.lat==11),"precipitation"].iloc[0],6)
  with self.assertRaises(ValueError):imerg.parse(data,"/Grid/lat","/Grid/lon","/Grid/precipitation","time,lat,lon",0,(69,9,73,12),1)
 def test_kmz(self):
  df=pd.DataFrame({"lat":[12],"lon":[74],"v":[2],"t":["2025-01-01"]})
  z=zipfile.ZipFile(io.BytesIO(exports.samples(df,"test","v","m","synthetic",stamp="t")));self.assertIn(b"2025-01-01",z.read("doc.kml"))
 def test_rainfall_archive(self):self.assertEqual(len(p.rows(p.snapshot("rainfall")[0])),28)
 def test_surge_archive(self):self.assertEqual(len(p.rows(p.snapshot("surge")[0])),72)
if __name__=="__main__":unittest.main()
