import copy,inspect,json,shutil,tempfile,unittest,zipfile
from datetime import datetime,timezone
from pathlib import Path
import numpy as np
import xarray as xr
from live_engine import marine_live as M,marine_request as R,marine_decode as D
from live_engine.marine_catalog import DATASETS,FIELDS,OCEAN_FIELDS,TEMPERATURE_FIELDS,SALINITY_FIELDS
from live_engine._core import grid,store
from live_engine.data_validator import validate_store
from live_engine.kml_exporter import export
from live_engine.frontend_payload import build
from live_engine.grid_interpolator import sample
from scripts.build_marine_fixtures import make
ROOT=Path(__file__).resolve().parents[1]
DEMO=ROOT/"data/demo/marine"
FIX=ROOT/"fixtures/marine"
DATE="2000-01-02"
class FakeOpen:
    """Mock remote xarray source, never authenticates or contacts Copernicus."""
    def __init__(self,bad_group=None,bad_date=None):self.calls=[];self.bad_group=bad_group;self.bad_date=bad_date
    def __call__(self,**kw):
        self.calls.append(copy.deepcopy(kw));g=next(k for k in DATASETS if DATASETS[k][0]==kw["dataset_id"])
        date=kw["start_datetime"][:10]
        ds=make(g,self.bad_date if g==self.bad_group and self.bad_date else date)
        # Deliberate mock transport only: drop fixture marker inside temporary test.
        ds.attrs.clear()
        if g==self.bad_group and self.bad_date is None:ds=ds.drop_vars(DATASETS[g][1][0])
        return ds
class TestMarine(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.f=M.demo_fields()
    def test_catalog(self):self.assertEqual(len(OCEAN_FIELDS),16);self.assertEqual(sum(len(v[1]) for v in DATASETS.values()),7)
    def test_plan(self):
        plan=R.plan(DATE);self.assertEqual(set(plan),set(DATASETS))
        for g,kw in plan.items():self.assertEqual(kw["start_datetime"],DATE+"T00:00:00");self.assertEqual(kw["end_datetime"],DATE+"T23:59:59")
        self.assertNotIn("maximum_depth",plan["surface"]);self.assertEqual(plan["currents"]["maximum_depth"],2)
    def test_toolbox_signature(self):
        try:import copernicusmarine
        except ImportError:self.skipTest("Optional Marine Toolbox not installed")
        for kw in R.plan(DATE).values():inspect.signature(copernicusmarine.open_dataset).bind(**kw)
    def test_date_validation(self):
        for d in ("2000-02-30","2000-1-02","2000-01-02T12:00"):
            with self.subTest(d=d),self.assertRaises(ValueError):R.plan(d)
    def test_latest(self):
        now=datetime(2026,1,1,3,tzinfo=timezone.utc)
        self.assertEqual(R.latest_day(now), "2025-12-31")
        with self.assertRaises(ValueError):R.latest_day(now,-1)
    def test_all_fields(self):self.assertEqual(set(self.f),set(OCEAN_FIELDS))
    def test_normalized_grid(self):
        for s in self.f.values():self.assertEqual(s.values.shape,(180,360));self.assertEqual(s.meta["units"],FIELDS[s.field].unit)
    def test_daily_time(self):
        for s in self.f.values():self.assertEqual(s.meta["valid_time"],DATE+"T12:00:00Z");self.assertIsNone(s.meta["run_time"])
    def test_depth_targets(self):
        for key,actual in zip(TEMPERATURE_FIELDS,[.494,10.5,47.4,92.3,193.6]):
            self.assertAlmostEqual(self.f[key].meta["actual_depth_m"],actual)
        for t,s in zip(TEMPERATURE_FIELDS,SALINITY_FIELDS):self.assertEqual(self.f[t].meta["actual_depth_m"],self.f[s].meta["actual_depth_m"])
    def test_speed(self):
        np.testing.assert_allclose(self.f["ocean_speed"].values,np.hypot(self.f["ocean_u"].values,self.f["ocean_v"].values),equal_nan=True)
    def test_ice(self):
        s=self.f["ocean_ice"];self.assertEqual(s.meta["units"],"%");self.assertGreater(np.nanmax(s.values),80);self.assertLessEqual(np.nanmax(s.values),100)
    def test_units(self):
        np.testing.assert_allclose(grid.convert("ocean_sst",[273.15],"K"),[0])
        np.testing.assert_allclose(grid.convert("ocean_sss",[35],"1"),[35])
        np.testing.assert_allclose(grid.convert("ocean_ice",[.2],"1"),[20])
    def test_wrong_units(self):
        for k,u in [("ocean_sss","g/kg"),("ocean_ssh","cm"),("ocean_ice","m")]:
            with self.subTest(k=k),self.assertRaises(ValueError):grid.convert(k,[1],u)
    def test_land_and_polar_masks(self):
        s=self.f["ocean_sst"];self.assertTrue(np.isnan(sample(s,25,15,"nearest")));self.assertTrue(np.isnan(sample(s,0,-88,"nearest")));self.assertTrue(np.isfinite(sample(s,-40,0,"nearest")))
    def test_periodic_seam(self):
        s=self.f["ocean_sst"]
        self.assertEqual(float(sample(s,180,0,"nearest")),float(sample(s,-180,0,"nearest")))
    def test_float32_native_axes(self):
        ds=xr.Dataset(coords={"longitude":np.linspace(-180,180,4320,endpoint=False,dtype=np.float32),"latitude":np.linspace(-80,90,2041,dtype=np.float32)})
        x,y,i,j,mask,shape,spacing,digest=D.spatial_index(ds,1)
        self.assertEqual(shape,(2041,4320));self.assertEqual(len(x),360);self.assertEqual(len(y),180);self.assertTrue(mask[0]);self.assertEqual(len(digest),64)
    def test_axis_order(self):
        ds=make("temperature").sortby("latitude",ascending=False)
        f=D.group_fields(ds,"temperature",DATE,kind="synthetic",file_digest="0"*64)
        np.testing.assert_allclose(f["ocean_sst"].values,self.f["ocean_sst"].values,equal_nan=True)
    def test_date_mismatch(self):
        with self.assertRaisesRegex(ValueError,"timestamp differs"):D.group_fields(make("surface"),"surface","2000-01-03",kind="synthetic",file_digest="0"*64)
    def test_multiple_dates(self):
        ds=xr.concat([make("surface"),make("surface","2000-01-03")],dim="time")
        with self.assertRaisesRegex(ValueError,"one decoded UTC"):D.group_fields(ds,"surface",DATE,kind="synthetic",file_digest="0"*64)
    def test_missing_variable(self):
        with self.assertRaisesRegex(ValueError,"Missing Marine variable"):D.group_fields(make("surface").drop_vars("zos"),"surface",DATE,kind="synthetic",file_digest="0"*64)
    def test_regional_rejected(self):
        ds=make("surface").isel(longitude=slice(0,10))
        with self.assertRaisesRegex(ValueError,"full periodic"):D.group_fields(ds,"surface",DATE,kind="synthetic",file_digest="0"*64)
    def test_lat_coverage(self):
        ds=make("surface").isel(latitude=slice(5,-5))
        with self.assertRaisesRegex(ValueError,"global marine coverage"):D.group_fields(ds,"surface",DATE,kind="synthetic",file_digest="0"*64)
    def test_wrong_depth(self):
        ds=make("temperature").isel(depth=slice(0,1))
        with self.assertRaisesRegex(ValueError,"No suitable native depth"):D.group_fields(ds,"temperature",DATE,kind="synthetic",file_digest="0"*64)
    def test_negative_mld(self):
        ds=make("surface");ds["mlotst"].values[:]=-1
        with self.assertRaisesRegex(ValueError,"Negative physical magnitude"):D.group_fields(ds,"surface",DATE,kind="synthetic",file_digest="0"*64)
    def test_ice_range(self):
        ds=make("surface");ds["siconc"].values[:]=1.2
        with self.assertRaises(ValueError):D.group_fields(ds,"surface",DATE,kind="synthetic",file_digest="0"*64)
    def test_fixture_hash_reject_copy(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/"test.nc";shutil.copyfile(FIX/"surface.nc",p)
            with self.assertRaisesRegex(ValueError,"Synthetic marine fixture"):M.reject_fixture(p)
    def test_fixture_marker(self):
        with self.assertRaisesRegex(ValueError,"synthetic input"):D.group_fields(make("surface"),"surface",DATE,file_digest="0"*64)
    def test_demo_store(self):
        f=validate_store(DEMO);self.assertEqual(set(f),set(OCEAN_FIELDS));self.assertTrue(M.status(store.manifest(DEMO))["coherent"])
    def test_incoherent_batch(self):
        m=copy.deepcopy(store.manifest(DEMO));m["layers"]["ocean_ssh"]["meta"]["marine_batch_id"]="other";self.assertFalse(M.status(m)["coherent"])
    def test_payload(self):
        obj=build(self.f);json.dumps(obj,allow_nan=False)
        self.assertAlmostEqual(obj["fields"]["ocean_sst"]["actual_depth_m"],.494);self.assertEqual(obj["fields"]["ocean_ice"]["units"],"%")
    def test_kmz_demo(self):
        with tempfile.TemporaryDirectory() as t:
            export(self.f,t,allow_synthetic=True);p=Path(t)
            self.assertEqual(len(list(p.glob("demo_*.kmz"))),16)
            with zipfile.ZipFile(p/"demo_ocean_speed.kmz") as z:
                doc=z.read("doc.kml");self.assertIn(b"SYNTHETIC",doc);self.assertIn(b"toward",doc)
    def test_mock_acquisition(self):
        with tempfile.TemporaryDirectory() as t:
            raw=Path(t)/"raw";root=Path(t)/"store";client=FakeOpen()
            m=M.acquire(DATE,raw,root,opener=client)
            self.assertEqual(len(client.calls),4);self.assertEqual(len(m["layers"]),16)
            self.assertTrue(M.already_current(root,DATE,1));self.assertFalse(M.already_current(root,DATE,2))
            fields=validate_store(root)
            for s in fields.values():self.assertEqual(grid.sha256(raw/s.meta["raw_filename"]),s.meta["raw_sha256"])
            self.assertEqual(len(list(raw.rglob("*.npz"))),4)
    def test_failed_refresh_preserves_store(self):
        with tempfile.TemporaryDirectory() as t:
            raw=Path(t)/"raw";root=Path(t)/"store"
            M.acquire(DATE,raw,root,opener=FakeOpen());old=(root/"manifest.json").read_bytes()
            with self.assertRaises(ValueError):M.acquire("2000-01-03",raw,root,opener=FakeOpen(bad_group="surface"))
            self.assertEqual((root/"manifest.json").read_bytes(),old)
            self.assertEqual(len(list(raw.rglob("*.npz"))),4)
    def test_old_day_preserved(self):
        with tempfile.TemporaryDirectory() as t:
            raw=Path(t)/"raw";root=Path(t)/"store";M.acquire(DATE,raw,root,opener=FakeOpen())
            old=(root/"manifest.json").read_bytes()
            with self.assertRaisesRegex(ValueError,"Older marine date"):M.acquire("2000-01-01",raw,root,opener=FakeOpen())
            self.assertEqual((root/"manifest.json").read_bytes(),old)
    def test_local_import(self):
        with tempfile.TemporaryDirectory() as t:
            paths={}
            for g in DATASETS:
                ds=make(g);ds.attrs.clear();paths[g]=Path(t)/(g+".nc");ds.to_netcdf(paths[g]);ds.close()
            m=M.import_files(paths,Path(t)/"store",DATE)
            self.assertTrue(M.status(m)["coherent"])
            self.assertEqual(m["layers"]["ocean_sst"]["meta"]["source_digest_scope"],"local input NetCDF file bytes")
    def test_legacy_partial_guard(self):
        from live_engine.ocean_live import import_netcdf
        with tempfile.TemporaryDirectory() as t:
            root=Path(t)/"store";M.acquire(DATE,Path(t)/"raw",root,opener=FakeOpen())
            with self.assertRaisesRegex(ValueError,"Full marine batch"):import_netcdf(FIX/"currents.nc",root,DATE+"T00:00:00Z",DATE+"T12:00:00Z")
if __name__=="__main__":unittest.main()
