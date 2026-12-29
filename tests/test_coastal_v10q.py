import unittest, tempfile,json,math
from pathlib import Path
import numpy as np,pandas as pd
from live_engine.coastal_v10q import providers as p,analysis as a
class TestQ(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.o,_=p.load(p.daykey(p.ocean_dates()[-1]));cls.s,_=p.load(p.gfs_key(p.gfs_dates()[-1]))
        cls.g,_=p.load('glaciers');cls.l,_=p.load('lakes');cls.glo,_=p.load('glo');cls.pf,_=p.load('permafrost');cls.hist,_=p.load('snow')
    def test_checksum(self):
        with tempfile.TemporaryDirectory() as td:
            f=Path(td)/'x.json';p.save(f,{'a':1});self.assertEqual(p.read(f),{'a':1})
            q=json.loads(f.read_text());q['payload']['a']=2;f.write_text(json.dumps(q))
            with self.assertRaises(ValueError):p.read(f)
    def test_valid_dates(self):
        self.assertGreaterEqual(len(p.ocean_dates()),7);self.assertGreaterEqual(len(p.gfs_dates()),3)
        for d in p.ocean_dates()+p.gfs_dates():self.assertEqual(p.dated(d),d)
    def test_coordinates(self):
        for region in p.OCEANS:
            for field in ['sst','anomaly','category','duration','uncertainty']:
                d=a.ocean_frame(self.o,region,field);self.assertGreater(len(d),100)
                self.assertEqual(len(a.subset(d,p.OCEANS[region])),len(d))
    def test_sst_values(self):
        for r in p.OCEANS:
            d=a.ocean_frame(self.o,r,'sst');self.assertTrue(d.sst.between(-3,45).all());self.assertTrue(-3<=a.weighted(d,'sst')<=45)
    def test_category(self):
        for r in p.OCEANS:
            d=a.ocean_frame(self.o,r,'category');self.assertTrue(d.category.isin(range(6)).all())
    def test_duration(self):
        for r in p.OCEANS:
            self.assertTrue(a.ocean_frame(self.o,r,'duration').duration.ge(0).all())
            self.assertTrue(a.ocean_frame(self.o,r,'uncertainty').uncertainty.between(0,6).all())
    def test_missing_mask(self):
        d=self.o['regions']['Arabian Sea'];v=np.array(d['fields']['sst'],float);self.assertTrue(np.isnan(v).any());self.assertEqual(len(a.points(d,'sst')),np.isfinite(v).sum())
    def test_weighted(self):
        d=pd.DataFrame({'latitude':[0,60,30],'v':[10,20,np.nan]});self.assertAlmostEqual(a.weighted(d,'v'),40/3)
    def test_ocean_time_series(self):
        for r in p.OCEANS:
            d=a.ocean_trend(r,'sst');self.assertTrue(d.index.is_monotonic_increasing);self.assertEqual(len(d),len(p.ocean_dates()))
    def test_snow_presence(self):
        d=a.points(a.gfs_grid(self.s,'presence',10),'presence');self.assertTrue(d.presence.isin([0,1]).all())
        n=np.asarray(self.s['fields']['swe'],float);self.assertEqual(d.presence.sum(),(n>=10).sum())
    def test_snow_depth_swe(self):
        for k in ('swe','depth'):self.assertTrue(a.points(self.s,k)[k].ge(0).all())
    def test_historical_snow(self):
        self.assertEqual(len(self.hist['dates']),len(self.hist['swe']));self.assertEqual(len(self.hist['lat']),94)
        self.assertTrue(a.points(a.old_snow_grid(self.hist,0,'swe'),'swe').swe.ge(0).all())
    def test_swe_decline(self):
        ds=p.gfs_dates();old,_=p.load(p.gfs_key(ds[-2]));d=a.points(a.snow_decline(old,self.s),'decline')
        self.assertTrue(d.decline.ge(0).all())
        with self.assertRaises(ValueError):a.snow_decline(self.s,old)
    def test_scenario(self):
        vol,flow=a.runoff_scenario(10,100,.5,2);self.assertEqual(vol,500000);self.assertAlmostEqual(flow,500000/172800)
        with self.assertRaises(ValueError):a.runoff_scenario(10,100,1.1,2)
    def test_pf_bounds(self):
        for v in self.pf['fields'].values():
            z=np.array(v,float);m=np.isfinite(z);self.assertTrue(((z[m]>=0)&(z[m]<=1)).all());self.assertTrue(np.isnan(z).any())
    def test_glacier_series(self):
        for r in p.MOUNTAINS:
            d=a.glacier_trend(self.g,r);self.assertEqual(d.index[-1],2025);self.assertGreaterEqual(len(d),45)
            z=a.glacier_points(self.g,2025,r);self.assertAlmostEqual(d.iloc[-1].mass_change_gt,z['gt'].sum())
    def test_lake_inventory(self):
        self.assertEqual(len(a.lake_frame(self.l)),31698)
        d=a.lake_filter(self.l,'High Mountain Asia window',.1,3000);self.assertTrue(d.area_km2.ge(.1).all());self.assertTrue(d.elevation_m.ge(3000).all())
    def test_glo(self):
        d=a.lake_frame(self.glo);self.assertEqual(len(d),4150);self.assertEqual(len(self.glo['series']),22294)
        self.assertTrue(d.latitude.between(-90,90).all())
        series=a.glo_series(self.glo,d.lake_id.iloc[0]);self.assertTrue(series.year.is_monotonic_increasing);self.assertFalse(series.outlier.astype(str).str.upper().eq('TRUE').any())
    def test_source_metadata(self):
        for o in [self.o,self.s,self.g,self.l,self.glo,self.pf,self.hist]:
            self.assertTrue(o['citation']);self.assertTrue(o['definition'])
            for info in o['sources'].values():self.assertTrue(info['url'].startswith('https://'));self.assertEqual(len(info['sha256']),64)
    def test_no_future(self):
        with self.assertRaises(ValueError):p.dated('2099-01-01')
if __name__=='__main__':unittest.main()
