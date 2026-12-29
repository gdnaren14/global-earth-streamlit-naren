import unittest,tempfile,json,math
from pathlib import Path
from unittest.mock import patch
import numpy as np,pandas as pd
from live_engine.coastal_v10o import providers as p,analysis as a

class DailyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.days=[p.read(f) for f in sorted(p.ARCH.glob('daily_*.json'))]
        cls.o=cls.days[-1]
    def test_days(self):self.assertEqual([o['valid_through'] for o in self.days],[f'2026-12-{d}' for d in range(17,24)])
    def test_regions(self):self.assertEqual(set(self.o['grids']),set(p.REGIONS))
    def test_source_status(self):self.assertEqual(self.o['sst_status'],'Preliminary')
    def test_baseline(self):self.assertIn('1971–2000',self.o['sst_anomaly_baseline'])
    def test_crw_rule(self):self.assertIn('5 consecutive',self.o['crw_method']);self.assertIn('2 gap days',self.o['crw_method'])
    def test_sources(self):
        for o in self.days:
            self.assertEqual(set(o['sources']),{'sst','category','duration'})
            for s in o['sources'].values():self.assertTrue(s['url'].startswith('https://'));self.assertEqual(len(s['sha256']),64);self.assertTrue(o['valid_through'].replace('-','') in s['url'])
    def test_global_shape(self):self.assertEqual(a.arrays(self.o,'Global','sst')[2].shape,(90,180))
    def test_arabian_shape(self):self.assertEqual(a.arrays(self.o,'Arabian Sea','sst')[2].shape,(100,132))
    def test_bay_shape(self):self.assertEqual(a.arrays(self.o,'Bay of Bengal','sst')[2].shape,(76,88))
    def test_event_state(self):
        y,x,d=a.arrays(self.o,'Global','duration');_,_,u=a.arrays(self.o,'Global','uncertainty');_,_,v=a.event_state(self.o,'Global')
        valid=np.isfinite(d)&np.isfinite(u)
        np.testing.assert_array_equal(v[valid&(u>0)],2)
        np.testing.assert_array_equal(v[valid&(u==0)&(d>=5)],1)
        np.testing.assert_array_equal(v[valid&(u==0)&(d>0)&(d<5)],3)
        np.testing.assert_array_equal(v[valid&(u==0)&(d==0)],0)
        self.assertTrue(np.isnan(v[~valid]).all())
    def test_event_share(self):
        s=a.event_summary(self.o,'Global');self.assertGreater(s['valid'],0);self.assertGreaterEqual(s['ongoing'],0);self.assertLessEqual(s['ongoing']+s['uncertain']+s['candidate'],1+1e-12)
    def test_weighting(self):
        v=np.array([[1.,np.nan],[0.,0.]]);y=np.array([0.,60.])
        self.assertAlmostEqual(a.weighted_share(y,v,v==1),.5)
    def test_weighting_empty(self):self.assertIsNone(a.weighted_share(np.array([0]),np.array([[np.nan]]),np.array([[False]])))
    def test_date_key(self):self.assertEqual(p.day_key('2026-12-23'),'daily_20261223')
    def test_bad_date_key(self):
        with self.assertRaises(ValueError):p.day_key('../bad')
    def test_url_date(self):
        u=p.daily_urls('2026-12-23');self.assertTrue(u['sst'].endswith('20261223_preliminary.nc'));self.assertTrue(u['duration'].endswith('20261223.nc'))
    def test_mask(self):self.assertEqual(p.pack(np.ma.array([[2,255]],mask=[[False,True]]),'category'),[[2,None]])
    def test_invalid_category(self):
        with self.assertRaises(ValueError):p.pack([[6]],'category')
    def test_noninteger_duration(self):
        with self.assertRaises(ValueError):p.pack([[4.2]],'duration')
    def test_invalid_uncertainty(self):
        with self.assertRaises(ValueError):p.pack([[7]],'uncertainty')
    def test_bad_shape(self):
        with self.assertRaises(ValueError):p.pack([1,2],'sst')
    def test_negative_anomaly(self):self.assertEqual(p.pack([[-1.25]],'anomaly'),[[-1.25]])
    def test_invalid_sst(self):
        with self.assertRaises(ValueError):p.pack([[99]],'sst')
    def test_rollback(self):
        with patch.object(p,'load',return_value=({'valid_through':'2026-12-24'},'latest')):
            with self.assertRaises(ValueError):p.retain('x',{'valid_through':'2026-12-23'})
    def test_checksum(self):
        with tempfile.TemporaryDirectory() as td:
            f=Path(td)/'x.json';p.save(f,{'a':1});o=json.loads(f.read_text());o['payload']['a']=2;f.write_text(json.dumps(o))
            with self.assertRaises(ValueError):p.read(f)
    def test_refresh_partial(self):
        with patch.object(p,'refresh_daily',side_effect=OSError('offline')),patch.object(p,'refresh_indices',return_value={'valid_through':'2026-10-01'}),patch.object(p,'refresh_rain',side_effect=ValueError('bad')):
            q=p.refresh_all();self.assertFalse(q['Daily CRW/OISST']['ok']);self.assertTrue(q['CPC/PSL climate indices']['ok']);self.assertFalse(q['NASA POWER rainfall']['ok'])
def region_field_test(region,key):
    def test(self):
        for o in self.days:
            y,x,v=a.arrays(o,region,key);lo,hi=p.FIELDS[key][2]
            self.assertEqual(v.shape,(len(y),len(x)));self.assertTrue(np.isfinite(v).any());self.assertTrue(np.isnan(v).any())
            self.assertGreaterEqual(np.nanmin(v),lo);self.assertLessEqual(np.nanmax(v),hi)
            self.assertTrue(np.allclose(np.diff(y),o['grids'][region]['display_spacing_deg']))
            self.assertTrue(np.allclose(np.diff(x),o['grids'][region]['display_spacing_deg']))
    return test
for r in p.REGIONS:
    for k in p.FIELDS:setattr(DailyTests,'test_'+r.replace(' ','_')+'_'+k,region_field_test(r,k))

class IndexTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.o=p.read(p.ARCH/'indices.json');cls.rain=p.read(p.ARCH/'rain.json')
    def test_latest_oni(self):self.assertEqual(self.o['latest']['oni'],'2026-10-01')
    def test_latest_roni(self):self.assertEqual(self.o['latest']['roni'],'2026-10-01')
    def test_latest_dmi(self):self.assertEqual(self.o['latest']['dmi'],'2026-07-01')
    def test_oni(self):self.assertEqual(len(a.timeseries(self.o,'oni')),922)
    def test_roni(self):self.assertEqual(len(a.timeseries(self.o,'roni')),922)
    def test_dmi(self):self.assertEqual(len(a.timeseries(self.o,'dmi')),1879)
    def test_different_indices(self):self.assertNotEqual(a.timeseries(self.o,'oni').iloc[-1].value,a.timeseries(self.o,'roni').iloc[-1].value)
    def test_center_month(self):self.assertEqual(a.timeseries(self.o,'oni').iloc[-1].season,'SON')
    def test_dmi_no_fill(self):self.assertGreater(min(v[1] for v in self.o['series']['dmi']),-8)
    def test_warm(self):
        e=a.episodes(a.timeseries(self.o,'oni'),1);self.assertTrue((e.seasons>=5).all());self.assertTrue((e.peak>=.5).all())
    def test_cold(self):
        e=a.episodes(a.timeseries(self.o,'oni'),-1);self.assertTrue((e.seasons>=5).all());self.assertTrue((e.peak<=-.5).all())
    def test_missing_break(self):
        t=pd.date_range('2000-01-01',periods=7,freq='MS');d=pd.DataFrame({'value':[.6]*6},index=t.delete(3));self.assertTrue(a.episodes(d).empty)
    def test_4_seasons(self):self.assertTrue(a.episodes(pd.DataFrame({'value':[.5]*4},index=pd.date_range('2000-01-01',periods=4,freq='MS'))).empty)
    def test_5_seasons(self):
        e=a.episodes(pd.DataFrame({'value':[.5]*5},index=pd.date_range('2000-01-01',periods=5,freq='MS')));self.assertEqual(len(e),1);self.assertTrue(e.iloc[0].open_at_archive_end)
    def test_negative_threshold(self):
        with self.assertRaises(ValueError):a.episodes(a.timeseries(self.o,'oni'),threshold=-1)
    def test_invalid_cpc(self):
        with self.assertRaises(ValueError):p.parse_cpc(b'not an index','oni')
    def test_invalid_dmi(self):
        with self.assertRaises(ValueError):p.parse_dmi(b'1870 2026\n1871 0')
    def test_rain_months(self):self.assertEqual(len(self.rain['series']),540);self.assertEqual(self.rain['valid_through'],'2025-12-01')
    def test_rain_coords(self):self.assertEqual(self.rain['points'],[list(x) for x in p.RAIN_POINTS])
    def test_rain_unit(self):self.assertEqual(self.rain['unit'],'mm/month')
    def test_rain_avg(self):
        d=self.rain['point_series'];ids=list(d)
        for i,(dt,x) in enumerate(self.rain['series']):
            self.assertAlmostEqual(sum(dict(d[k])[dt] for k in ids)/4,x,delta=.000501)
    def test_rain_nonnegative(self):self.assertTrue(all(v>=0 for _,v in self.rain['series']))
    def test_jjas_count(self):
        for k in ('oni','roni','dmi'):
            d=a.seasonal_join(self.o,self.rain,k);self.assertEqual(len(d),45);self.assertEqual(d.year.min(),1981);self.assertEqual(d.year.max(),2025)
    def test_jjas_sum(self):
        d=a.seasonal_join(self.o,self.rain,'oni');rr=dict(self.rain['series']);self.assertAlmostEqual(d.iloc[0].rain_mm,sum(rr[f'1981-0{m}-01'] for m in range(6,10)))
    def test_incomplete_year(self):
        rain=dict(self.rain);rain['series']=[q for q in rain['series'] if q[0]!='1981-06-01']
        d=a.seasonal_join(self.o,rain,'dmi');self.assertEqual(len(d),44)
    def test_pearson(self):
        d=pd.DataFrame({'index':range(10),'rain_mm':range(10)});r,n=a.pearson(d);self.assertAlmostEqual(r,1);self.assertEqual(n,10)
    def test_pearson_negative(self):
        d=pd.DataFrame({'index':range(10),'rain_mm':list(reversed(range(10)))});self.assertAlmostEqual(a.pearson(d)[0],-1)
    def test_small_sample(self):self.assertEqual(a.pearson(pd.DataFrame({'index':[1,2],'rain_mm':[2,3]})),(None,2))
    def test_constant_sample(self):self.assertIsNone(a.pearson(pd.DataFrame({'index':[1]*10,'rain_mm':range(10)}))[0])
    def test_actual_pearson(self):
        r,n=a.pearson(a.seasonal_join(self.o,self.rain,'oni'));self.assertEqual(n,45);self.assertAlmostEqual(r,-.14744512797037845)
if __name__=='__main__':unittest.main()
