import unittest,tempfile,json,zipfile,io
from pathlib import Path
import numpy as np
from live_engine._core import decode,grid,store
from live_engine.data_validator import validate_store
from live_engine.vector_field import merge_components,direction_toward
from live_engine.grid_interpolator import sample
from live_engine.particle_advection import advance
from live_engine.kml_exporter import export
from live_engine.frontend_payload import build
from live_engine import earthquake_live,cyclone_live,space_weather_live
from live_engine.cache_manager import write_event,read_event
from live_engine._core.render import kmz_bytes
ROOT=Path(__file__).resolve().parents[1]
HIST=ROOT/"data/historical/20261214_00Z"
class TestLive(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.f=validate_store(HIST)
    def test_fields(self):self.assertEqual(set(self.f),{"wind","u10","v10","temperature","wave","rainfall","clouds","pressure"})
    def test_grid(self):self.assertEqual(self.f["wind"].values.shape,(180,360))
    def test_date(self):self.assertEqual(self.f["temperature"].meta["valid_time"],"2026-12-14T00:00:00Z")
    def test_wind(self):np.testing.assert_allclose(self.f["wind"].values,np.hypot(self.f["u10"].values,self.f["v10"].values))
    def test_wave_mask(self):self.assertTrue(np.isnan(self.f["wave"].values).any())
    def test_cloud_range(self):self.assertTrue(0<=np.nanmin(self.f["clouds"].values)<=np.nanmax(self.f["clouds"].values)<=100)
    def test_pressure(self):self.assertTrue(850<np.nanmin(self.f["pressure"].values)<1100)
    def test_rain(self):self.assertGreaterEqual(np.nanmin(self.f["rainfall"].values),0)
    def test_no_fake_pm(self):self.assertNotIn("pm25",self.f)
    def test_decode_atmos(self):
        out=decode.decode_grib(ROOT/"fixtures/noaa/atmos.grib2","atmos")
        np.testing.assert_array_equal(out["temperature"].values,self.f["temperature"].values)
    def test_decode_extras(self):
        out=decode.decode_grib(ROOT/"fixtures/noaa/extras.grib2","extras")
        for k in out:np.testing.assert_array_equal(out[k].values,self.f[k].values)
    def test_decode_wave(self):
        out=decode.decode_grib(ROOT/"fixtures/noaa/wave.grib2","wave")
        np.testing.assert_array_equal(out["wave"].values,self.f["wave"].values)
    def test_cams_fixture(self):
        out=decode.decode_grib(ROOT/"fixtures/cams_synthetic.grib2","cams",kind="synthetic")
        self.assertEqual(set(out),{"pm25","pm10"});self.assertEqual(out["pm25"].meta["kind"],"synthetic")
    def test_reject_synthetic_import(self):
        from live_engine.air_quality_live import import_grib
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError):import_grib(ROOT/"fixtures/cams_synthetic.grib2",d)
    def test_seam(self):self.assertAlmostEqual(float(sample(self.f["temperature"],-180,0)),float(sample(self.f["temperature"],180,0)))
    def test_interpolation_exact(self):
        s=self.f["temperature"];self.assertAlmostEqual(float(sample(s,s.lon[15],s.lat[30])),float(s.values[30,15]))
    def test_advection(self):
        x,y=advance(self.f["u10"],self.f["v10"],np.array([0,179,0]),np.array([0,0,90]),100)
        self.assertTrue(np.isfinite(x[:2]).all());self.assertTrue(np.isnan(x[2]))
    def test_direction(self):self.assertEqual(float(direction_toward(1,0)),90)
    def test_kmz(self):
        with zipfile.ZipFile(io.BytesIO(kmz_bytes(self.f["wind"],self.f["u10"],self.f["v10"]))) as z:
            self.assertTrue({"doc.kml","west.png","east.png","legend.png"}<=set(z.namelist()))
            self.assertIn(b"2026-12-14",z.read("doc.kml"))
    def test_export(self):
        with tempfile.TemporaryDirectory() as d:
            export(self.f,d)
            p=Path(d);self.assertTrue((p/"live_wind.kmz").exists())
            self.assertFalse((p/"live_pm25.kmz").exists());self.assertIn("Unavailable",(p/"live_pm25.kml").read_text())
            self.assertIn("live_waves.kmz",(p/"network_links.kml").read_text())
    def test_payload(self):
        obj=build(self.f);json.dumps(obj,allow_nan=False);self.assertEqual(len(obj["fields"]["wind"]["lon"]),180)
    def test_usgs(self):
        obj=earthquake_live.parse({"type":"FeatureCollection","metadata":{"generated":1700000000000},"features":[{"geometry":{"type":"Point","coordinates":[77,13,10]},"properties":{"mag":2.2,"place":"Example","time":1700000000000},"id":"x"}]})
        self.assertEqual(obj["records"][0]["depth_km"],10)
    def test_nhc_empty(self):self.assertEqual(cyclone_live.parse({"activeStorms":[]})["records"],[])
    def test_swpc(self):
        obj=space_weather_live.parse([{"time_tag":"2026-12-14T00:00:00","Kp":2.33}])
        self.assertEqual(obj["records"][0]["kp"],2.33)
    def test_cache(self):
        with tempfile.TemporaryDirectory() as d:
            obj=cyclone_live.parse({"activeStorms":[]});write_event(d,"cyclone",obj);self.assertEqual(read_event(d,"cyclone"),obj)
    def test_ocean_import(self):
        import xarray as xr
        from live_engine.ocean_live import import_netcdf
        x,y=grid.target_axes(5)
        ds=xr.Dataset({"uo":(("lat","lon"),np.ones((len(y),len(x))),{"units":"m/s"}),"vo":(("lat","lon"),np.ones((len(y),len(x)))*2,{"units":"m/s"})},coords={"lat":y,"lon":x})
        # This is a synthetic unit-test dataset only; temporary store discarded.
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"fixture.nc";ds.to_netcdf(p)
            import_netcdf(p,Path(d)/"out","2026-12-14T00:00:00Z","2026-12-14T00:00:00Z",resolution=5)
            fields=validate_store(Path(d)/"out")
            np.testing.assert_allclose(fields["ocean_speed"].values,np.sqrt(5))
    def test_checksum(self):
        with tempfile.TemporaryDirectory() as d:
            m=store.publish(d,{"temperature":self.f["temperature"]});p=Path(d)/m["layers"]["temperature"]["file"]
            p.write_bytes(b"corrupted")
            with self.assertRaises(ValueError):store.read_field(d,"temperature")
if __name__=="__main__":unittest.main()
