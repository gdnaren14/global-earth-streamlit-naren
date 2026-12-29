import unittest,tempfile,math,json
from pathlib import Path
from unittest.mock import patch
import numpy as np
import pandas as pd
from live_engine.coastal_v10n import providers as p,analysis as a

class GridChecks(unittest.TestCase):
    @classmethod
    def setUpClass(self):self.data={k:p.read(p.ARCH/(k+'.json')) for k in a.NAMES}
    def test_woa_depths(self):
        for k in p.WOA_KEYS:self.assertEqual(self.data[k]['global_grid']['depths'],list(p.DEPTHS))
    def test_woa_period(self):
        for k in p.WOA_KEYS:self.assertEqual(self.data[k]['period'],'1965–2022')
    def test_glodap_surface(self):
        for k in p.CARB:self.assertEqual(self.data[k]['global_grid']['depths'],[0])
    def test_ph_scale(self):self.assertIn('total scale, 25 °C',self.data['ph']['unit'])
    def test_carbon_normalized(self):
        for k in ('ph','dic'):self.assertIn('normalized to 2002',self.data[k]['period'])
    def test_native_region(self):
        for k in p.WOA_KEYS:
            g=self.data[k]['arabian_grid'];np.testing.assert_allclose(np.diff(g['lat']),1.);np.testing.assert_allclose(np.diff(g['lon']),1.)
    def test_oxygen_depth(self):self.assertEqual(self.data['oxygen']['arabian_grid']['depths'][-1],1500)
    def test_transect(self):
        o=self.data['oxygen'];x,z,y,v=a.transect(o,65.5);self.assertEqual(x,65.5);self.assertEqual(v.shape,(len(z),len(y)));self.assertTrue(np.isfinite(v).any())
    def test_profile(self):
        o=self.data['oxygen'];y,x,d=a.nearest_profile(o,15.5,65.5);self.assertEqual((y,x),(15.5,65.5));self.assertEqual(len(d),len(o['arabian_grid']['depths']))
        _,z,ys,v=a.transect(o,65.5);np.testing.assert_allclose(d.value,v[:,list(ys).index(15.5)],equal_nan=True)
    def test_profile_outside(self):
        with self.assertRaises(ValueError):a.nearest_profile(self.data['oxygen'],-10,65.5)
    def test_transect_outside(self):
        with self.assertRaises(ValueError):a.transect(self.data['oxygen'],100)
    def test_invalid_depth(self):
        with self.assertRaises(ValueError):a.matrix(self.data['ph'],100)
    def test_invalid_grid_coordinates(self):
        with self.assertRaises(ValueError):p.grid_data([91],[0],[0],{'0':[[1]]})
    def test_invalid_grid_shape(self):
        with self.assertRaises(ValueError):p.grid_data([1,2],[0],[0],{'0':[[1]]})
    def test_invalid_grid_empty(self):
        with self.assertRaises(ValueError):p.grid_data([1],[0],[0],{'0':[[None]]})
    def test_invalid_grid_axis(self):
        with self.assertRaises(ValueError):p.grid_data([1,1],[0],[0],{'0':[[1],[2]]})
    def test_mask(self):self.assertEqual(p.masked_grid(np.ma.array([[1.,1000.]],mask=[[False,True]]),(0,10)),[[1.,None]])
    def test_nan(self):self.assertEqual(p.masked_grid([[np.nan,1]],(0,10)),[[None,1.]])
    def test_bad_range(self):
        with self.assertRaises(ValueError):p.masked_grid([[999]],(0,10))
    def test_stats(self):
        o=self.data['nitrate'];d=a.points(o);s=a.stats(o);self.assertEqual(s['cells'],len(d));self.assertAlmostEqual(s['median'],d.value.median())
    def test_native_vs_global(self):
        o=self.data['oxygen'];y,x,v=a.matrix(o,200);yr,xr,vr=a.matrix(o,200,'Arabian')
        for yy in set(y)&set(yr):
            for xx in set(x)&set(xr):
                np.testing.assert_allclose(v[list(y).index(yy),list(x).index(xx)],vr[list(yr).index(yy),list(xr).index(xx)],equal_nan=True)
def field_test(key,check):
    def f(self):
        o=p.read(p.ARCH/(key+'.json'));y,x,v=a.matrix(o)
        if check=='axes':self.assertEqual(v.shape,(90,180));self.assertTrue(np.allclose(np.diff(y),2));self.assertTrue(np.allclose(np.diff(x),2))
        elif check=='mask':self.assertTrue(np.isnan(v).any());self.assertTrue(np.isfinite(v).any())
        elif check=='range':
            lo,hi=p.RANGES[key] if key in p.RANGES else p.CARB[key][2]
            self.assertGreaterEqual(np.nanmin(v),lo);self.assertLessEqual(np.nanmax(v),hi)
        elif check=='source':
            self.assertEqual(len(o['sources'][0]['sha256']),64);self.assertTrue(o['sources'][0]['url'].startswith('https://'));self.assertTrue(o['citation'])
    return f
for k in a.NAMES:
    for check in ('axes','mask','range','source'):setattr(GridChecks,'test_'+k+'_'+check,field_test(k,check))

class MooringChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.o=p.read(p.ARCH/'mooring.json');cls.d=a.moor_df(cls.o)
    def test_archive_count(self):self.assertGreater(len(self.d),20000)
    def test_archive_period(self):self.assertEqual(self.d.time.max().strftime('%Y-%m-%dT%H:%M:%SZ'),self.o['valid_through'])
    def test_station_count(self):self.assertEqual(self.d.station_id.nunique(),13)
    def test_valid_coordinates(self):self.assertTrue(self.d.latitude.between(-90,90).all());self.assertTrue(self.d.longitude.between(-180,180).all())
    def test_dedup(self):self.assertFalse(self.d.duplicated(['station_id','time','latitude','longitude']).any())
    def test_ph(self):self.assertGreater(self.d.pH_sw.notna().sum(),5000)
    def test_station_latest(self):
        q=a.last_stations(self.d,'pH_sw');self.assertEqual(len(q),q.station_id.nunique());self.assertFalse(q.pH_sw.isna().any())
        for row in q.itertuples():self.assertEqual(row.time,self.d[(self.d.station_id==row.station_id)&self.d.pH_sw.notna()].time.max())
    def test_daily(self):
        d=self.d[self.d.station_id=='whots'];daily=a.daily_series(d,'pH_sw');self.assertEqual(daily['count'].sum(),d.pH_sw.notna().sum())
    def test_paired(self):
        q=a.exchange(self.d,2,30);self.assertFalse(q[['pCO2_sw','pCO2_air']].isna().any().any());np.testing.assert_allclose(q.flux,q.delta_uatm*.06)
    def test_schema(self):
        with self.assertRaises(ValueError):p.parse_mooring(b'not,data\n',{})
    def test_bad_coordinate(self):
        with self.assertRaises(ValueError):p.xy(91,0)
    def test_rollback(self):
        with patch.object(p,'load',return_value=({'valid_through':'2025-08-21'},'archive')):
            with self.assertRaises(ValueError):p.retain('mooring',{'valid_through':'2020-01-01'})
    def test_bad_checksum(self):
        with tempfile.TemporaryDirectory() as td:
            f=Path(td)/'data.json';p.save(f,{'x':1});j=json.loads(f.read_text());j['payload']['x']=2;f.write_text(json.dumps(j))
            with self.assertRaises(ValueError):p.read(f)
    def test_failed_refresh_retention(self):
        with patch.object(p,'download',side_effect=OSError('offline')),patch.object(p,'retain') as retain:
            with self.assertRaises(OSError):p.refresh_mooring()
            retain.assert_not_called()
    def test_duplicate_policy(self):
        header=','.join(self.o['columns'])+'\n,degrees_east,degrees_north,UTC,deg C,,uatm,uatm,\n'
        raw=header+'one,10,20,2024-01-01T00:00:00Z,20,34,400,410,8.1\none,10,20,2024-01-01T00:00:00Z,20,34,401,410,8.1\ntwo,10,20,2024-01-01T00:00:00Z,20,34,400,410,8.1\n'
        o=p.parse_mooring(raw.encode(),{});self.assertEqual(len(o['rows']),1);self.assertEqual(o['rows'][0][0],'two');self.assertEqual(o['conflicting_keys_excluded'],1)

class ScienceChecks(unittest.TestCase):
    def test_ph_decline(self):self.assertAlmostEqual(a.hydrogen_ratio(8.2,8.1),10**.1)
    def test_ph_equal(self):self.assertEqual(a.hydrogen_ratio(8,8),1.)
    def test_ph_rise(self):self.assertLess(a.hydrogen_ratio(8.1,8.2),1)
    def test_ph_range(self):
        with self.assertRaises(ValueError):a.hydrogen_ratio(15,8)
    def test_flux_units(self):
        d=pd.DataFrame({'pCO2_sw':[420.,380.,400.,np.nan],'pCO2_air':[400.,400.,400.,400.]})
        q=a.exchange(d,2,30);np.testing.assert_allclose(q.flux,[1.2,-1.2,0])
    def test_flux_zero(self):
        q=a.exchange(pd.DataFrame({'pCO2_sw':[420.],'pCO2_air':[400.]}),0,30);self.assertEqual(q.flux.iloc[0],0.)
    def test_flux_negative_k(self):
        with self.assertRaises(ValueError):a.exchange(pd.DataFrame(),-1,30)
    def test_flux_invalid_k0(self):
        with self.assertRaises(ValueError):a.exchange(pd.DataFrame(),1,0)
    def test_cycle_mass(self):
        d=a.carbon_cycle([300,100,1000,0],365,.03,.02,.025,.01,.002);np.testing.assert_allclose(d.sum(axis=1),1400,atol=1e-9)
    def test_cycle_nonnegative(self):
        d=a.carbon_cycle([300,100,1000,0],365,.03,.02,.025,.01,.002);self.assertTrue((d>=0).all().all())
    def test_cycle_no_transfer(self):
        d=a.carbon_cycle([1,2,3,4],10,0,0,0,0,0);np.testing.assert_allclose(d.iloc[-1],[1,2,3,4])
    def test_cycle_transfer(self):
        d=a.carbon_cycle([100,0,0,0],1,.5,0,0,0,0);np.testing.assert_allclose(d.iloc[-1],[50,50,0,0])
    def test_cycle_burial(self):
        d=a.carbon_cycle([0,0,100,0],3,0,0,0,0,.5);np.testing.assert_allclose(d.iloc[-1],[0,0,12.5,87.5])
    def test_cycle_outflow(self):
        with self.assertRaises(ValueError):a.carbon_cycle([1,2,3,4],10,0,.8,.5,0,0)
    def test_cycle_initial(self):
        with self.assertRaises(ValueError):a.carbon_cycle([1,-2,3,4],10,0,0,0,0,0)
if __name__=='__main__':unittest.main()
