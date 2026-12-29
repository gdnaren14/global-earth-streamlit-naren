import json,unittest,tempfile,zipfile,io,math
from pathlib import Path
from xml.etree import ElementTree as ET
from unittest.mock import patch
import numpy as np,pandas as pd
from live_engine.coastal_v10i import analysis as a,providers as p,exports as e
class Calculations(unittest.TestCase):
    def test_power_formula(self):self.assertAlmostEqual(float(a.wave_power(2,8)),1025*9.80665**2*4*8/(64*math.pi)/1000)
    def test_power_zero(self):self.assertEqual(float(a.wave_power(0,8)),0)
    def test_power_scaling(self):self.assertAlmostEqual(float(a.wave_power(2,8)/a.wave_power(1,8)),4)
    def test_power_rejects_period(self):
        with self.assertRaises(ValueError):a.wave_power(2,0)
    def test_power_rejects_negative(self):
        with self.assertRaises(ValueError):a.wave_power(-1,8)
    def test_power_rejects_nan(self):
        with self.assertRaises(ValueError):a.wave_power(np.nan,8)
    def test_alongshore_normal(self):self.assertAlmostEqual(float(a.alongshore(10,270,270)),0)
    def test_alongshore_positive(self):self.assertAlmostEqual(float(a.alongshore(10,315,270)),5)
    def test_alongshore_negative(self):self.assertAlmostEqual(float(a.alongshore(10,225,270)),-5)
    def test_alongshore_outgoing(self):self.assertTrue(np.isnan(a.alongshore(10,90,270)))
    def test_alongshore_wrap(self):self.assertAlmostEqual(float(a.alongshore(10,25,340)),5)
    def test_alongshore_negative_power(self):
        with self.assertRaises(ValueError):a.alongshore(-10,270,270)
    def test_estuary_fresh(self):self.assertEqual(a.estuary(86400,1,0,35,0),dict(flushing_days=1.,freshwater_fraction=1.))
    def test_estuary_salt(self):self.assertEqual(a.estuary(86400,1,0,35,35)['freshwater_fraction'],0)
    def test_estuary_mid(self):self.assertEqual(a.estuary(86400,1,2,32,17)['freshwater_fraction'],.5)
    def test_estuary_rejects_zero(self):
        with self.assertRaises(ValueError):a.estuary(1,0,0,35,15)
    def test_estuary_rejects_salinity(self):
        with self.assertRaises(ValueError):a.estuary(1,1,0,35,45)
    def test_sediment_formula(self):self.assertAlmostEqual(float(a.sediment(100,50)),432.)
    def test_sediment_zero(self):self.assertEqual(float(a.sediment(0,50)),0)
    def test_sediment_negative(self):
        with self.assertRaises(ValueError):a.sediment(1,-50)
    def test_sediment_csv(self):
        d=a.sediment_csv(b'time_utc,discharge_m3_s,ssc_mg_l\n2025-01-01T00:00:00Z,100,50\n');self.assertAlmostEqual(d.iloc[0].instantaneous_equivalent_t_day,432)
    def test_sediment_bad_csv(self):
        with self.assertRaises(ValueError):a.sediment_csv(b'foo,bar\n1,2')
    def test_sediment_duplicate(self):
        with self.assertRaises(ValueError):a.sediment_csv(b'time_utc,discharge_m3_s,ssc_mg_l\n2025-01-01,1,1\n2025-01-01,2,2')
    def test_ndwi(self):
        ind,v,w=a.ndwi([[2,1]],[[1,2]],[[6,5]],1,0);np.testing.assert_allclose(ind,[[1/3,-1/3]]);self.assertEqual(w.tolist(),[[True,False]])
    def test_ndwi_cloud(self):
        _,v,w=a.ndwi([[2]],[[1]],[[9]],1,0);self.assertFalse(v[0,0])
    def test_ndwi_negative(self):
        _,v,w=a.ndwi([[2]],[[1]],[[6]],1,-2);self.assertFalse(v[0,0])
    def test_ndwi_shape(self):
        with self.assertRaises(ValueError):a.ndwi([[1,2]],[[3]],[[6]],1,0)
    def test_boundary(self):
        w=np.array([[1,1,0,0,0],[1,1,0,0,0]],bool);np.testing.assert_array_equal(a.seaward_boundary(w,np.ones_like(w)),[2,2])
    def test_boundary_cloud(self):
        w=np.array([[1,1,0,0,0]],bool);v=np.ones_like(w);v[0,2]=False;self.assertEqual(a.seaward_boundary(w,v)[0],-1)
    def test_boundary_no_ocean(self):
        w=np.array([[0,1,1,0,0,0]],bool);self.assertEqual(a.seaward_boundary(w,np.ones_like(w))[0],-1)
    def test_boundary_small_island(self):
        w=np.array([[1,1,0,1,0,0,0]],bool);self.assertEqual(a.seaward_boundary(w,np.ones_like(w))[0],-1)
    def test_trend_classes(self):
        d=pd.DataFrame(dict(linearity=['StrongLin']*3+['NonLin'],rate_m_year=[-1,0,1,-5]));self.assertEqual(a.trend_classes(d).tolist(),['Recessional','Within threshold','Depositional','Not strong linear'])
    def test_slope_flat(self):
        o=dict(lat=[0,1],lon=[0,1],z=[[4,4],[4,4]]);np.testing.assert_array_equal(a.slope_grid(o),[[0,0],[0,0]])
class Archives(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.h=p.loadfile(p.ARCH/'heritage.json');cls.b=p.loadfile(p.ARCH/'bathy.json');cls.w=p.loadfile(p.ARCH/'wave.json');cls.c=p.loadfile(p.ARCH/'catalogue.json')
    def test_heritage_count(self):self.assertEqual(len(self.h['rows']),52033)
    def test_heritage_sites(self):self.assertEqual(len(set(r['name'] for r in self.h['rows'])),67)
    def test_heritage_countries(self):self.assertEqual(len(set(r['country'] for r in self.h['rows'])),45)
    def test_heritage_india(self):
        d=[r for r in self.h['rows'] if r['country']=='India'];self.assertEqual(len(d),837);self.assertEqual({r['name'] for r in d},{'Sundarbans National Park'})
    def test_heritage_linearity(self):self.assertEqual(sum(r['linearity']=='StrongLin' for r in self.h['rows']),7087)
    def test_bathy_shape(self):self.assertEqual(np.shape(self.b['z']),(151,121))
    def test_bathy_range(self):self.assertLess(np.min(self.b['z']),0);self.assertGreater(np.max(self.b['z']),0)
    def test_bathy_spacing(self):np.testing.assert_allclose(np.diff(self.b['lat']),1/60);np.testing.assert_allclose(np.diff(self.b['lon']),1/60)
    def test_wave_sites(self):self.assertEqual(len(set(r['name'] for r in self.w['rows'])),8)
    def test_wave_records(self):self.assertEqual(len(self.w['rows']),576)
    def test_wave_positive(self):self.assertTrue((a.wave_frame(self.w).power_kw_m>=0).all())
    def test_catalogue(self):self.assertTrue(all('_43PDQ_' in r['id'] for r in self.c['rows']))
    def test_crop_hash(self):ar,m=p.load_pair();self.assertEqual(ar['green_0'].shape,(831,544));self.assertEqual(m['pixel_m'],20)
    def test_crop_geographic(self):
        ar,m=p.load_pair();self.assertTrue(np.all((ar['lat']>12.83)&(ar['lat']<13.01)));self.assertTrue(np.all((ar['lon']>74.75)&(ar['lon']<74.89)))
    def test_real_scl_pair(self):
        ar,m=p.load_pair();d,_=a.waterline_pair(ar,m);self.assertEqual(len(d),760);self.assertEqual(d.eastward_m.median(),0)
    def test_real_ndwi_excludes_negative(self):
        ar,m=p.load_pair();d,_=a.waterline_pair(ar,m,method='ndwi');self.assertTrue(d.empty)
    def test_checksum(self):
        with tempfile.TemporaryDirectory() as d:
            f=Path(d)/'a';p.save(f,{'x':1});self.assertEqual(p.loadfile(f),{'x':1});o=json.loads(f.read_bytes());o['payload']['x']=2;f.write_text(json.dumps(o))
            with self.assertRaises(ValueError):p.loadfile(f)
    def test_bathy_duplicate(self):
        with self.assertRaises(ValueError):p.parse_bathy(b'latitude,longitude,z\na,b,c\n0,0,0\n0,0,0\n')
    def test_bad_coordinate(self):
        with self.assertRaises(ValueError):p.paircoords(91,0)
    def test_wave_rollback(self):
        data={'valid_through':'2099-01-01T00:00:00Z'}
        with patch.object(p,'download',return_value=b'{}'),patch.object(p,'parse_wave',return_value=data),patch.object(p,'load',return_value=({'valid_through':'2099-01-02T00:00:00Z'},'test')):
            with self.assertRaisesRegex(ValueError,'rollback'):p.refresh_wave()
    def test_kmz(self):
        v=e.kmz('title','desc',[dict(name='site',lat=12,lon=74,v=2)],'v','m')
        with zipfile.ZipFile(io.BytesIO(v)) as z:self.assertIsNone(z.testzip());self.assertIn(b'74.0,12.0,0',z.read('doc.kml'))
if __name__=='__main__':unittest.main()
