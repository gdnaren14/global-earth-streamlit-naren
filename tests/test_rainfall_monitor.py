"""Offline regression using the bundled NOAA archive and explicit test fixtures."""
import io,json,tempfile,unittest,zipfile
from datetime import timedelta
from pathlib import Path
from unittest.mock import patch
from xml.etree import ElementTree as ET
import numpy as np
from live_engine import rainfall_monitor as R,imerg_rainfall as I
from live_engine._core.grid import Snapshot,iso
from live_engine._core.store import publish
from live_engine._core.render import kmz_bytes
from live_engine.timeline_archive import load_series
from live_engine.timeline_exporter import kmz

class RainTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.s=R.load_noaa(R.HIST)

    def rate_fixture(self,cycle,work,lead,resolution):
        run=R.noaa.cycle_parse(cycle)
        return Snapshot("rainfall",self.s.lon,self.s.lat,self.s.values.copy(),{**self.s.meta,"run_time":iso(run),"valid_time":iso(run+timedelta(hours=lead))})

    def test_historical_provider_archive(self):
        s=self.s;self.assertEqual(s.meta["valid_time"],"2026-12-14T00:00:00Z")
        self.assertEqual(s.values.shape,(180,360));self.assertGreater(s.values.max(),30)
        self.assertEqual(s.meta["units"],"mm/h")

    def test_snapshot_kmz(self):
        with zipfile.ZipFile(io.BytesIO(kmz_bytes(self.s))) as z:
            self.assertEqual(set(z.namelist()),{"doc.kml","west.png","east.png","legend.png"})
            doc=ET.fromstring(z.read("doc.kml"))
            self.assertEqual(len(doc.findall(".//{*}GroundOverlay")),2)
            self.assertEqual(doc.find(".//{*}when").text,self.s.meta["valid_time"])

    def test_synthetic_rejected(self):
        with self.assertRaises(ValueError):R.validate_noaa(Snapshot("rainfall",self.s.lon,self.s.lat,self.s.values,{**self.s.meta,"kind":"synthetic"}),"rainfall")

    def test_forecast_transaction_and_kmz(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t)/"f"
            idx=R.forecast(root,"2026121400",[0,6,12],fetcher=self.rate_fixture)
            self.assertEqual(len(idx["frames"]),3)
            idx,frames=load_series(root)
            with zipfile.ZipFile(io.BytesIO(kmz(idx,frames,"rainfall"))) as z:
                doc=ET.fromstring(z.read("doc.kml"))
                self.assertEqual(len(doc.findall(".//{*}GroundOverlay")),6)
                self.assertEqual(len(doc.findall(".//{*}GroundOverlay/{*}TimeSpan")),6)
            old=(root/"index.json").read_bytes()
            def fail(c,w,h,r):
                if h>0:raise RuntimeError("mock unavailable")
                return self.rate_fixture(c,w,h,r)
            with self.assertRaises(RuntimeError):R.forecast(root,"2026121406",[0,6],fetcher=fail)
            self.assertEqual(old,(root/"index.json").read_bytes())

    def test_wrong_forecast_timestamp(self):
        with tempfile.TemporaryDirectory() as t:
            def wrong(c,w,h,r):return self.rate_fixture(c,w,0,r)
            with self.assertRaises(RuntimeError):R.forecast(t,"2026121400",[0,6],fetcher=wrong)
            self.assertFalse((Path(t)/"index.json").exists())

    def test_forecast_invalid_lead(self):
        with self.assertRaises(ValueError):R.forecast("unused","2026121400",[0,7],fetcher=self.rate_fixture)

    def test_direct_apcp_only(self):
        with self.assertRaises(ValueError):R.validate_noaa(self.s,"hydro_total_precip")

    def test_apcp_six_hour_metadata(self):
        def apcp(c,l,p,r):
            run=R.noaa.cycle_parse(c);end=run+timedelta(hours=l);start=end-timedelta(hours=6)
            m={**self.s.meta,"units":"mm","native_variable":"APCP","hydro_source_id":"noaa_gfs","provider_product_id":"NOAA APCP","run_time":iso(run),"valid_time":iso(end),"period_start":iso(start),"period_end":iso(end),"source_time":iso(end),"time_reference":"end","time_semantics":"interval_total","source_digest_scope":"test fixture","provenance_note":"test fixture"}
            return Snapshot("hydro_total_precip",self.s.lon,self.s.lat,np.full_like(self.s.values,6),m)
        with tempfile.TemporaryDirectory() as t:
            s=R.accumulation(t,"2026121400",6,fetcher=apcp)
            self.assertEqual(s.meta["period_end"],"2026-12-14T06:00:00Z")
            self.assertEqual(R.load_noaa(t,"hydro_total_precip").values.max(),6)

    def test_imerg_period(self):
        self.assertEqual(I.period("3B-HHR-E.MS.MRG.3IMERG.20261214-S233000-E235959.1410.V07B.RT-H5"),("2026-12-14T23:30:00Z","2026-12-15T00:00:00Z"))
        with self.assertRaises(ValueError):I.period("3B-HHR-E.MS.MRG.3IMERG.20261214-S000000-E005959.0000.V07B.RT-H5")

    def test_imerg_grid_mask_and_units(self):
        x=np.arange(3600)*.1-179.95;y=np.arange(1800)*.1-89.95
        a=np.full((1800,3600),4,np.float32);a[0,0]=np.nan
        result=I.aggregate(x,y,a)
        self.assertTrue(np.isnan(result[0,0]));self.assertEqual(result[1,0],4)
        with self.assertRaises(ValueError):I.aggregate(x[:-1],y,a)

    def test_imerg_netcdf_import_and_export(self):
        import netCDF4 as nc
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/"3B-HHR-E.MS.MRG.3IMERG.20261214-S000000-E002959.0000.V07B.RT-H5"
            # Synthetic NetCDF test fixture; never distributed as NASA output.
            with nc.Dataset(p,"w") as ds:
                g=ds.createGroup("Grid")
                for k,n in (("time",1),("lat",1800),("lon",3600),("nv",2)):g.createDimension(k,n)
                x=g.createVariable("lon","f4",("lon",));x[:]=np.arange(3600)*.1-179.95
                y=g.createVariable("lat","f4",("lat",));y[:]=np.arange(1800)*.1-89.95
                ts=g.createVariable("time","f8",("time",));ts.units="seconds since 2026-12-14 00:00:00";ts[:]=0;ts.bounds="time_bnds"
                tb=g.createVariable("time_bnds","f8",("time","nv"));tb[:]=[[0,1800]]
                a=g.createVariable("precipitation","f4",("time","lon","lat"),fill_value=-9999,zlib=True);a.units="mm/hr";a[:]=8;a[0,0,0]=-9999
            dest=I.import_file(p,Path(t)/"out")
            rate=I.load(dest);total=I.load(dest,True)
            self.assertEqual(rate.values[2,2],8);self.assertEqual(total.values[2,2],4)
            self.assertTrue(np.isnan(total.values[0,0]))
            with zipfile.ZipFile(io.BytesIO(I.kmz(total))) as z:
                doc=ET.fromstring(z.read("doc.kml"))
                self.assertEqual(len(doc.findall(".//{*}GroundOverlay/{*}TimeSpan")),2)
                self.assertIn("30-minute precipitation total",z.read("doc.kml").decode())
            # Reject mismatched time metadata even with a plausible filename.
            with nc.Dataset(p,"a") as ds:ds.groups["Grid"].variables["time"][:]=3600
            with self.assertRaises(ValueError):I.import_file(p,Path(t)/"out2")

if __name__=="__main__":unittest.main()
