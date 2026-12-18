import unittest, tempfile, copy, json, zipfile, io, shutil
from pathlib import Path
from datetime import timedelta
import numpy as np
import xarray as xr
from live_engine import hydro_catalog as H,hydro_import as I,hydro_science as S,hydro_noaa as N,hydro_cds as C,hydro_basin as B,hydro_export as E
from live_engine._core.grid import Snapshot,sha256
from live_engine._core.store import read_field,manifest
from live_engine._core.render import kmz_bytes
from live_engine.data_validator import validate_store
from live_engine._core.decode import decode_grib
from xml.etree import ElementTree as ET
ROOT=Path(__file__).resolve().parents[1]
FIX=ROOT/"fixtures/hydro"
DEMO=ROOT/"data/demo/hydro"
START="2000-01-01T00:00:00Z";END="2000-01-02T00:00:00Z"
def fixture(field):
    return read_field(DEMO,field)
def change(s,**m):
    return Snapshot(s.field,s.lon,s.lat,s.values.copy(),{**s.meta,**m})
def nextday(s):
    a=H.t(s.meta["period_start"])+timedelta(days=1);b=H.t(s.meta["period_end"])+timedelta(days=1)
    return change(s,period_start=H.z(a),period_end=H.z(b),source_time=H.z(b),valid_time=H.z(b))
class Hydro(unittest.TestCase):
    def test_all_layers(self):
        fs=validate_store(DEMO);self.assertEqual(set(fs),set(H.FIELDS));self.assertTrue(all(s.meta["kind"]=="synthetic" for s in fs.values()))
    def test_real_noaa(self):
        s=N.from_noaa_rate(ROOT/"data/historical/20261214_00Z")
        r=read_field(ROOT/"data/hydro/archived_noaa","hydro_precip_rate")
        self.assertEqual(s.meta["kind"],"model");self.assertEqual(s.meta["period_start"],s.meta["period_end"])
        self.assertTrue(np.array_equal(s.values,r.values,equal_nan=True))
        raw=ROOT/"fixtures/noaa/extras.grib2";self.assertEqual(s.meta["raw_sha256"],sha256(raw))
        fs=decode_grib(raw,"extras",1);self.assertTrue(np.array_equal(fs["rainfall"].values,s.values,equal_nan=True))
    def test_conversions(self):
        self.assertEqual(H.convert("hydro_total_precip",[.001],"m","era5_land")[0],1)
        self.assertEqual(H.convert("hydro_et",[-.003],"m","era5_land")[0],3)
        self.assertEqual(H.convert("hydro_et",[.002],"m","era5_land")[0],-2)
        self.assertEqual(H.convert("hydro_snow_cover",[.5],"1","era5_land")[0],50)
        self.assertEqual(H.convert("hydro_total_precip",[7],"mm/day","imerg_daily",24)[0],7)
    def test_reject_rate_as_accum(self):
        with self.assertRaises(ValueError):H.convert("hydro_total_precip",[1],"mm/h","era5_land")
        with self.assertRaises(ValueError):H.convert("hydro_total_precip",[1],"mm/day","imerg_daily",12)
    def test_reject_depth_as_swe(self):
        with self.assertRaises(ValueError):I.read_netcdf(FIX/"era5_land_synthetic.nc","era5_land",["hydro_precip_rate"],START,END,kind="synthetic")
    def test_era_daily_state_and_accum(self):
        fs=I.read_netcdf(FIX/"era5_land_synthetic.nc","era5_land",list(H.SOURCES["era5_land"][3]),START,END,kind="synthetic")
        self.assertEqual(fs["hydro_total_precip"].meta["period_start"],START)
        self.assertEqual(fs["hydro_soil_moisture"].meta["period_start"],END)
        self.assertTrue(np.isnan(fs["hydro_soil_moisture"].values).any())
    def test_bad_era_time(self):
        with self.assertRaises(ValueError):I.read_netcdf(FIX/"era5_land_synthetic.nc","era5_land",["hydro_total_precip"],"2000-01-01T06:00:00Z",END,kind="synthetic")
    def test_wrong_source_timestamp(self):
        with self.assertRaises(ValueError):I.read_netcdf(FIX/"glofas_synthetic.nc","glofas",["hydro_discharge"],"2000-01-02T00:00:00Z","2000-01-03T00:00:00Z",kind="synthetic")
    def test_reject_fixture(self):
        with tempfile.TemporaryDirectory() as temp:
            p=Path(temp)/"copied.nc";shutil.copyfile(FIX/"era5_land_synthetic.nc",p)
            with self.assertRaises(ValueError):I.read_netcdf(p,"era5_land",["hydro_total_precip"],START,END)
    def test_harmonized_require_provenance(self):
        with self.assertRaises(ValueError):I.read_netcdf(FIX/"flood_fraction_synthetic.nc","gfm",["hydro_flood_fraction"],START,END,kind="synthetic")
    def test_missing_quality_note(self):
        s=fixture("hydro_flood_fraction")
        with self.assertRaises(ValueError):change(s,quality_mask_note=None).validate()
    def test_missing_groundwater_baseline(self):
        with self.assertRaises(ValueError):change(fixture("hydro_groundwater_anomaly"),anomaly_baseline=None).validate()
    def test_invalid_ratio(self):
        s=fixture("hydro_soil_moisture");s.values[0,0]=1.2
        with self.assertRaises(ValueError):s.validate()
    def test_negative_precip(self):
        s=fixture("hydro_total_precip");s.values[0,0]=-1
        with self.assertRaises(ValueError):s.validate()
    def test_masked_flood_not_dry(self):
        self.assertTrue(np.isnan(fixture("hydro_flood_fraction").values).any())
    def test_accumulation_contiguous(self):
        a=fixture("hydro_total_precip");b=nextday(a);out=S.accumulate([a,b])
        self.assertTrue(np.allclose(out.values,2*a.values,equal_nan=True))
        self.assertEqual(out.meta["period_end"],b.meta["period_end"])
    def test_accumulation_mask(self):
        a=fixture("hydro_total_precip");b=nextday(a);b.values[0,0]=np.nan
        self.assertTrue(np.isnan(S.accumulate([a,b]).values[0,0]))
    def test_accumulation_overlap_gap(self):
        a=fixture("hydro_total_precip")
        with self.assertRaises(ValueError):S.accumulate([a,a])
        with self.assertRaises(ValueError):S.accumulate([a,nextday(nextday(a))])
    def test_accumulation_rate_rejected(self):
        a=fixture("hydro_precip_rate")
        with self.assertRaises(ValueError):S.accumulate([a,a])
    def test_drought_30yr(self):
        z=fixture("hydro_drought_z");self.assertEqual(len(z.meta["baseline_years"]),30)
        b=fixture("hydro_total_precip")
        with self.assertRaises(ValueError):S.drought_z(b,[b]*29)
    def test_drought_math_and_gaps(self):
        t=fixture("hydro_total_precip")
        def monthly(y,a):
            start=f"{y}-01-01T00:00:00Z";end=f"{y}-02-01T00:00:00Z"
            s=change(t,period_start=start,period_end=end,valid_time=end,source_time=end)
            s.values[np.isfinite(s.values)]=a;return s
        base=[monthly(y,y-1970) for y in range(1970,2000)];target=monthly(2000,30)
        out=S.drought_z(target,base);expected=(30-np.mean(range(30)))/np.std(range(30),ddof=1)
        self.assertTrue(np.allclose(out.values[np.isfinite(out.values)],expected))
        with self.assertRaises(ValueError):S.drought_z(target,base[:-1]+[base[-2]])
    def test_drought_zero_std_rejected_all_missing(self):
        t=fixture("hydro_total_precip")
        def monthly(y):
            start=f"{y}-01-01T00:00:00Z";end=f"{y}-02-01T00:00:00Z";return change(t,period_start=start,period_end=end,valid_time=end,source_time=end)
        with self.assertRaises(ValueError):S.drought_z(monthly(2000),[monthly(y) for y in range(1970,2000)])
    def test_plan_rollover(self):
        q,a,b=C.era5_daily_request("2025-12-31");self.assertEqual(q["year"],["2026"]);self.assertEqual(q["day"],["01"]);self.assertEqual(b,"2026-01-01T00:00:00Z")
        self.assertIn("snow_depth_water_equivalent",q["variable"]);self.assertNotIn("snow_depth",q["variable"])
    def test_distinct_data_classes(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            with self.assertRaises(ValueError):I.publish_hydro(root,{"hydro_total_precip":fixture("hydro_total_precip")})
            I.publish_hydro(root,{"hydro_total_precip":fixture("hydro_total_precip")},True)
            with self.assertRaises(ValueError):I.publish_hydro(root,{"hydro_precip_rate":N.from_noaa_rate(ROOT/"data/historical/20261214_00Z")})
    def test_kmz_timespan(self):
        s=fixture("hydro_total_precip")
        with zipfile.ZipFile(io.BytesIO(kmz_bytes(s))) as z:
            d=ET.fromstring(z.read("doc.kml"));ns={"k":"http://www.opengis.net/kml/2.2"}
            spans=d.findall(".//k:GroundOverlay/k:TimeSpan",ns);self.assertEqual(len(spans),2)
            self.assertEqual(spans[0].find("k:begin",ns).text,START)
    def test_basin(self):
        b=B.load(DEMO)
        d=ET.fromstring(B.kml(b));ns={"k":"http://www.opengis.net/kml/2.2"}
        self.assertEqual(len(d.findall(".//k:Polygon",ns)),3);self.assertEqual(len(d.findall(".//k:innerBoundaryIs",ns)),1)
    def test_basin_no_fake_provider(self):
        with self.assertRaises(ValueError):B.read(FIX/"basins_synthetic.geojson","model","fake","https://example.org","not real")
    def test_basin_invalid(self):
        b=B.load(DEMO)["geojson"];b["features"][0]["geometry"]["coordinates"][0][1]=[190,10]
        with self.assertRaises(ValueError):B.validate_geojson(b)
    def test_export_guard(self):
        with tempfile.TemporaryDirectory() as temp:
            with self.assertRaises(ValueError):E.export({"hydro_total_precip":fixture("hydro_total_precip")},temp)
    def test_exact_inventory(self):
        from live_engine._core.noaa import parse_index
        idx="1:0:d=2026121400:APCP:surface:0-6 hour acc fcst:\n2:10:d=2026121400:APCP:surface:3-6 hour acc fcst:\n"
        e=parse_index(idx,20);self.assertEqual(N.select_apcp(6)(e,idx),[e[0]])
    def test_mock_cds_wrong_fixture_atomic(self):
        class Client:
            def retrieve(self,d,q):return self
            def download(self,p):shutil.copyfile(FIX/"era5_land_synthetic.nc",p)
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)/"archive"
            with self.assertRaises(ValueError):C.retrieve("era5_land",{},Path(temp)/"file.nc",START,END,root,["hydro_total_precip"],client=Client())
            self.assertFalse((root/"manifest.json").exists())
if __name__=="__main__":unittest.main()
