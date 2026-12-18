import copy,io,json,shutil,tempfile,unittest,zipfile
from datetime import datetime,timezone
from pathlib import Path
from unittest.mock import patch
import numpy as np
from live_engine.cams_catalog import SPECIES,COMPOSITION_FIELDS,DATASET
from live_engine import cams_request as R,atmospheric_composition as C
from live_engine._core import grid,store,decode
from live_engine.data_validator import validate_store
from live_engine.kml_exporter import export
from live_engine.frontend_payload import build
from scripts.build_cams_fixtures import make
ROOT=Path(__file__).resolve().parents[1]
FIX=ROOT/"fixtures/cams_composition_synthetic.grib1"
FIX2=ROOT/"fixtures/cams_composition_synthetic.grib2"
DEMO=ROOT/"data/demo/cams_composition"
class FakeClient:
    """Fake local transport. Does not contact ADS."""
    def __init__(self,source):self.source=source;self.call=None
    def retrieve(self,dataset,req):
        self.call=(dataset,copy.deepcopy(req));return self
    def download(self,target):shutil.copyfile(self.source,target)
class TestCams(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.f=C.decode_fields(FIX,kind="synthetic");cls.req=R.build_request("2000-01-01","00:00",12)
    def test_catalog(self):
        self.assertEqual(len(SPECIES),7);self.assertEqual(SPECIES["ozone_column"].param_id,210206)
    def test_request(self):
        self.assertEqual(set(self.req["variable"]),{s.ads_name for s in SPECIES.values()})
        self.assertEqual(self.req["format"],"grib");self.assertEqual(self.req["leadtime_hour"],"12")
    def test_request_times(self):self.assertEqual(R.times(self.req),("2000-01-01T00:00:00Z","2000-01-01T12:00:00Z"))
    def test_analysis(self):
        self.assertEqual(R.build_request("2000-01-01","06:00",0,"analysis")["type"],"analysis")
        with self.assertRaises(ValueError):R.build_request("2000-01-01","06:00",1,"analysis")
    def test_invalid_forecast_cycle(self):
        with self.assertRaises(ValueError):R.build_request("2000-01-01","06:00",0)
    def test_bad_lead(self):
        for lead in (-1,121,1.5):
            with self.subTest(lead=lead),self.assertRaises(ValueError):R.build_request("2000-01-01","00:00",lead)
    def test_bad_dates(self):
        for date in ("2000-02-30","2000-1-1","2000-01-01/2000-01-02"):
            with self.subTest(date=date),self.assertRaises(ValueError):R.build_request(date)
    def test_region_rejected(self):
        with self.assertRaises(ValueError):R.validate_request({**self.req,"area":[90,0,-90,359]})
    def test_multi_time_rejected(self):
        with self.assertRaises(ValueError):R.validate_request({**self.req,"time":["00:00","12:00"]})
    def test_missing_or_duplicate_species(self):
        for variables in (self.req["variable"][:-1],self.req["variable"]+[self.req["variable"][0]]):
            with self.assertRaises(ValueError):R.validate_request({**self.req,"variable":variables})
    def test_netcdf_rejected(self):
        with self.assertRaises(ValueError):R.validate_request({**self.req,"format":"netcdf_zip"})
    def test_latest_midnight(self):
        now=datetime(2026,12,15,3,0,tzinfo=timezone.utc)
        req=R.latest_request(now,lag_hours=11)
        self.assertEqual((req["date"],req["time"]),("2026-12-14","12:00"))
    def test_latest_midday(self):
        now=datetime(2026,12,15,11,0,tzinfo=timezone.utc)
        self.assertEqual(R.latest_request(now,lag_hours=11)["time"],"00:00")
    def test_request_roundtrip(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/"r.json";R.write_request(p,self.req);self.assertEqual(R.read_request(p),self.req)
    def test_grib1_all(self):
        self.assertEqual(set(self.f),set(COMPOSITION_FIELDS))
        for s in self.f.values():self.assertEqual(s.meta["grib_edition"],1);self.assertEqual(s.values.shape,(180,360))
    def test_grib2_equivalence(self):
        f2=C.decode_fields(FIX2,kind="synthetic")
        for k,s in f2.items():
            self.assertEqual(s.meta["grib_edition"],2);np.testing.assert_allclose(s.values,self.f[k].values,rtol=1e-5)
    def test_units(self):
        np.testing.assert_allclose(grid.convert("pm25",[1e-9],"kg m**-3"),[1.0])
        np.testing.assert_allclose(grid.convert("co_column",[1e-6],"kg m**-2"),[1.0])
        np.testing.assert_allclose(grid.convert("aod550",[.5],"~"),[.5])
        for k,s in self.f.items():self.assertEqual(s.meta["units"],SPECIES[k].units)
    def test_reject_mixing_ratio_column(self):
        with self.assertRaises(ValueError):grid.convert("no2_column",[1.0],"kg kg**-1")
        with self.assertRaises(ValueError):grid.convert("ozone_column",[1.0],"kg m**-3")
    def test_reject_bad_aod_units(self):
        with self.assertRaises(ValueError):grid.convert("aod550",[1.0],"kg m**-2")
    def test_wrong_level(self):
        with self.assertRaises(ValueError):decode.classify("cams_composition","pm2p5",210073,"isobaricInhPa",1000)
    def test_wrong_short_name(self):
        with self.assertRaises(ValueError):decode.classify("cams_composition","o3",210206,"surface",0)
    def test_ozone_wrong_id(self):self.assertIsNone(decode.classify("cams_composition","o3",203,"surface",0))
    def test_mixed_valid_time(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/"mixed.grib";make(p,mixed=True)
            with self.assertRaisesRegex(ValueError,"Mixed model times"):C.decode_fields(p,kind="synthetic")
    def test_missing_layer(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/"incomplete.grib";make(p,ids=list(COMPOSITION_FIELDS)[:-1])
            with self.assertRaisesRegex(ValueError,"Missing fields"):C.decode_fields(p,kind="synthetic")
    def test_duplicate_layer(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/"duplicate.grib";make(p,ids=list(COMPOSITION_FIELDS)+["pm25"])
            with self.assertRaisesRegex(ValueError,"Multiple pm25"):C.decode_fields(p,kind="synthetic")
    def test_native_negative(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/"negative.grib";make(p,negative=True)
            with self.assertRaisesRegex(ValueError,"Negative native"):C.decode_fields(p,kind="synthetic")
    def test_request_mismatch(self):
        with self.assertRaisesRegex(ValueError,"Unexpected GRIB valid time"):C.decode_fields(FIX,req=R.build_request("2000-01-01","00:00",0),kind="synthetic")
    def test_request_match(self):
        fields=C.decode_fields(FIX,req=self.req,kind="synthetic")
        self.assertEqual(fields["aod550"].meta["ads_request"],self.req)
    def test_fixture_reject_copy(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/"renamed.grib";shutil.copyfile(FIX,p)
            with self.assertRaisesRegex(ValueError,"synthetic"):C.import_grib(p,Path(t)/"out")
    def test_demo_store(self):
        fields=validate_store(DEMO);self.assertEqual(set(fields),set(COMPOSITION_FIELDS))
        self.assertTrue(C.status(store.manifest(DEMO))["coherent"])
        self.assertEqual(store.manifest(DEMO)["kind"],"synthetic")
    def test_manifest_coherence(self):
        m=copy.deepcopy(store.manifest(DEMO));m["layers"]["pm10"]["meta"]["valid_time"]="2000-01-02T12:00:00Z"
        self.assertFalse(C.status(m)["coherent"])
        self.assertFalse(C.status({"layers":{}})["coherent"])
    def test_manifest_digest_mismatch(self):
        m=copy.deepcopy(store.manifest(DEMO));m["layers"]["pm10"]["meta"]["raw_sha256"]="0"*64
        self.assertFalse(C.status(m)["coherent"])
    def test_synthetic_export_guard(self):
        with tempfile.TemporaryDirectory() as t:
            with self.assertRaises(ValueError):export(self.f,t)
            with self.assertRaises(ValueError):export(self.f,t,"https://test.example",allow_synthetic=True)
    def test_demo_kmz(self):
        with tempfile.TemporaryDirectory() as t:
            export(self.f,t,allow_synthetic=True)
            p=Path(t);self.assertEqual(len(list(p.glob("demo_*.kmz"))),7);self.assertFalse(list(p.glob("live_*.kmz")))
            with zipfile.ZipFile(p/"demo_no2_column.kmz") as z:
                kml=z.read("doc.kml");self.assertIn(b"SYNTHETIC",kml);self.assertIn(b"Not a ground-level concentration",kml)
                self.assertTrue({"doc.kml","west.png","east.png","legend.png"}<=set(z.namelist()))
    def test_payload(self):
        obj=build(self.f);json.dumps(obj,allow_nan=False)
        self.assertEqual(obj["fields"]["aod550"]["kind"],"synthetic")
        self.assertIn("Not a ground-level",obj["fields"]["no2_column"]["interpretation"])
    def test_mock_transport(self):
        # Deliberately bypass known-fixture guard in an isolated temporary mock test only.
        with tempfile.TemporaryDirectory() as t,patch.object(C,"reject_fixture",return_value=None):
            root=Path(t)/"out";p=Path(t)/"raw.grib";client=FakeClient(FIX)
            m=C.acquire(self.req,p,root,client=client)
            self.assertEqual(client.call,(DATASET,self.req))
            self.assertEqual(len(m["layers"]),7);self.assertTrue(C.already_current(root,self.req,1))
            self.assertEqual(p.read_bytes(),FIX.read_bytes())
    def test_mock_transport_failure_retains_files(self):
        with tempfile.TemporaryDirectory() as t,patch.object(C,"reject_fixture",return_value=None):
            root=Path(t)/"out";p=Path(t)/"raw.grib"
            C.acquire(self.req,p,root,client=FakeClient(FIX))
            old=(root/"manifest.json").read_bytes();old_raw=p.read_bytes()
            bad=Path(t)/"bad.grib";bad.write_bytes(b"not GRIB payload")
            with self.assertRaises(ValueError):C.acquire(self.req,p,root,client=FakeClient(bad))
            self.assertEqual((root/"manifest.json").read_bytes(),old);self.assertEqual(p.read_bytes(),old_raw)
    def test_mock_valid_time_failure_retains_manifest(self):
        with tempfile.TemporaryDirectory() as t,patch.object(C,"reject_fixture",return_value=None):
            root=Path(t)/"out";p=Path(t)/"raw.grib";C.acquire(self.req,p,root,client=FakeClient(FIX))
            old=(root/"manifest.json").read_bytes()
            with self.assertRaises(ValueError):C.acquire(R.build_request("2000-01-01","00:00",0),p,root,client=FakeClient(FIX))
            self.assertEqual((root/"manifest.json").read_bytes(),old)
    def test_old_run_rejected(self):
        with tempfile.TemporaryDirectory() as t,patch.object(C,"reject_fixture",return_value=None):
            root=Path(t)/"out";p=Path(t)/"raw.grib";C.acquire(self.req,p,root,client=FakeClient(FIX))
            older=C.decode_fields(FIX,kind="model")
            for s in older.values():s.meta["run_time"]="1999-12-31T00:00:00Z"
            with self.assertRaisesRegex(ValueError,"Older CAMS run"):C._check_publish(root,older)
    def test_decline_partial_update(self):
        from live_engine.air_quality_live import import_grib
        with tempfile.TemporaryDirectory() as t,patch.object(C,"reject_fixture",return_value=None):
            root=Path(t)/"out";C.acquire(self.req,Path(t)/"raw.grib",root,client=FakeClient(FIX))
            with patch("live_engine.air_quality_live.reject_fixture",return_value=None):
                with self.assertRaisesRegex(ValueError,"Full CAMS store"):import_grib(ROOT/"fixtures/cams_synthetic.grib2",root)
if __name__=="__main__":unittest.main()
