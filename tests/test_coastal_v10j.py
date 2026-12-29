import unittest,tempfile,zipfile,io,json
from pathlib import Path
from unittest.mock import patch
from xml.etree import ElementTree as ET
import numpy as np,pandas as pd
from live_engine.coastal_v10j import providers as p,analysis as a,exports as e
from live_engine.coastal_v10j.xlsx_reader import xlsx
ARCH=p.ARCH
class Calculation(unittest.TestCase):
    def test_gmw_delta(self):
        d=pd.DataFrame(dict(code=['a','a'],name=['A','A'],year=[1996,2020],area_km2=[100.,90.]))
        r=a.gmw_delta(d).iloc[0];self.assertEqual(r.change_km2,-10);self.assertEqual(r.change_pct,-10)
    def test_gmw_delta_zero(self):
        d=pd.DataFrame(dict(code=['a','a'],name=['A','A'],year=[1996,2020],area_km2=[0.,90.]))
        self.assertTrue(np.isnan(a.gmw_delta(d).iloc[0].change_pct))
    def test_gmw_bad_epoch(self):
        with self.assertRaises(ValueError):a.gmw_delta(pd.DataFrame(),2020,1996)
    def test_fsi(self):
        d=pd.DataFrame(dict(area_2023_km2=[1.27],area_2021_km2=[.61],change_km2=[.66]));self.assertAlmostEqual(a.fsi_delta(d).computed_change_km2.iloc[0],.66)
    def test_fsi_invalid(self):
        with self.assertRaises(ValueError):a.fsi_delta(pd.DataFrame(dict(area_2023_km2=[1],area_2021_km2=[1],change_km2=[5])))
    def test_e_fold(self):np.testing.assert_allclose(a.e_fold([.2,.5]),[5,2])
    def test_e_fold_invalid(self):self.assertTrue(np.isnan(a.e_fold([0,-1,np.nan])).all())
    def test_pair_toy(self):
        m={'sources':[{'transform':[.001,0,74,0,-.001,13],'shape':[2,2]}]*2}
        ar={'classes_1996':np.array([[1,0],[1,0]],np.uint8),'classes_2020':np.array([[0,1],[1,0]],np.uint8)}
        s,lat,lon,stats=a.gmw_masks(ar,m);np.testing.assert_array_equal(s,[[2,1],[3,0]]);self.assertEqual(stats['both']['pixels'],1);self.assertGreater(stats['both']['approx_km2'],0);self.assertAlmostEqual(lat[0],12.9995)
    def test_pair_class_bad(self):
        m={'sources':[{'transform':[.001,0,74,0,-.001,13],'shape':[1,1]}]*2}
        with self.assertRaises(ValueError):a.gmw_masks({'classes_1996':np.array([[2]]),'classes_2020':np.array([[1]])},m)
    def test_pair_shape_bad(self):
        m={'sources':[{'transform':[.001,0,74,0,-.001,13],'shape':[1,1]}]*2}
        with self.assertRaises(ValueError):a.gmw_masks({'classes_1996':np.array([[1]]),'classes_2020':np.array([[1,0]])},m)
    def test_colocation_exact(self):
        o=lambda t,v:dict(rows=[dict(time=t,lat=12.,lon=74.,value=v)])
        r=a.exact_colocation(o('d',1),o('d',2),o('d',3));self.assertEqual(len(r),1);self.assertEqual(r.spm_mg_l.iloc[0],3)
    def test_colocation_mismatch(self):
        o=lambda t,v:dict(rows=[dict(time=t,lat=12.,lon=74.,value=v)])
        self.assertTrue(a.exact_colocation(o('d',1),o('d2',2),o('d',3)).empty)
    def test_screen(self):
        rows=[dict(time=str(i),lat=12,lon=74,value=v) for i,v in enumerate([1,1,2,4])]
        d=a.chlorophyll_screen(dict(rows=rows),'3');self.assertTrue(d.screened.iloc[0]);self.assertAlmostEqual(d.ratio_to_earlier_samples.iloc[0],4)
    def test_screen_insufficient(self):
        d=a.chlorophyll_screen(dict(rows=[dict(time=str(i),lat=12,lon=74,value=v) for i,v in enumerate([1,2,5])]),'2');self.assertTrue(d.empty)
    def test_screen_zero(self):
        d=a.chlorophyll_screen(dict(rows=[dict(time=str(i),lat=12,lon=74,value=v) for i,v in enumerate([0,0,0,5])]),'3');self.assertTrue(d.empty)
    def test_screen_bad(self):
        with self.assertRaises(ValueError):a.chlorophyll_screen({},'d',ratio=0)
    @staticmethod
    def csv(text):return ('time_utc,lat,lon,temperature_c,salinity_psu,ph,dissolved_oxygen_mg_l\n'+text).encode()
    def test_sensor(self):self.assertEqual(len(a.sensor_csv(self.csv('2026-01-01T00:00:00Z,12,74,26,35,8.1,6'))),1)
    def test_sensor_bad_ph(self):
        with self.assertRaises(ValueError):a.sensor_csv(self.csv('2026-01-01T00:00:00Z,12,74,26,35,15,6'))
    def test_sensor_bad_lat(self):
        with self.assertRaises(ValueError):a.sensor_csv(self.csv('2026-01-01T00:00:00Z,99,74,26,35,8,6'))
    def test_sensor_duplicate(self):
        with self.assertRaises(ValueError):a.sensor_csv(self.csv('2026-01-01,12,74,26,35,8,6\n2026-01-01,12,74,26,35,8,6'))
    def test_sensor_missing(self):
        with self.assertRaises(ValueError):a.sensor_csv(b'x,y\n1,2')
class Parsing(unittest.TestCase):
    @staticmethod
    def sample(unit='mg m^-3',bad=None):
        h='time,altitude,latitude,longitude,chlor_a\nUTC,m,degrees_north,degrees_east,'+unit+'\n'
        rows=[f'2026-12-22T12:00:00Z,0,12,{74+i/100},{i+1}' for i in range(12)]
        if bad:rows.append(bad)
        return (h+'\n'.join(rows)).encode()
    def parse(self,b):return p.parse_grid(b,'chlor_a','mg m^-3','test','karnataka')
    def test_grid(self):self.assertEqual(len(self.parse(self.sample())['rows']),12)
    def test_grid_missing(self):self.assertEqual(self.parse(self.sample(bad='2026-12-22T12:00:00Z,0,13,74,NaN'))['missing_cells'],1)
    def test_grid_unit(self):
        with self.assertRaises(ValueError):self.parse(self.sample('m/s'))
    def test_grid_duplicate(self):
        with self.assertRaises(ValueError):self.parse(self.sample(bad='2026-12-22T12:00:00Z,0,12,74.0,10'))
    def test_grid_negative(self):
        with self.assertRaises(ValueError):self.parse(self.sample(bad='2026-12-22T12:00:00Z,0,13,74,-1'))
    def test_grid_coordinates(self):
        with self.assertRaises(ValueError):self.parse(self.sample(bad='2026-12-22T12:00:00Z,0,95,74,2'))
    def test_grid_badtime(self):
        with self.assertRaises(ValueError):self.parse(self.sample(bad='2026-12-22T12:00:00,0,13,74,2'))
    def test_checksum(self):
        with tempfile.TemporaryDirectory() as d:
            f=Path(d)/'a';p.save(f,{'a':2});self.assertEqual(p.loadfile(f),{'a':2})
            z=json.loads(f.read_bytes());z['payload']['a']=3;f.write_text(json.dumps(z))
            with self.assertRaises(ValueError):p.loadfile(f)
    def test_rollback(self):
        with patch.object(p,'load',return_value=({'valid_through':'2026-12-23'},'test')):
            with self.assertRaisesRegex(ValueError,'rollback'):p.retain_latest('test',{'valid_through':'2026-12-22'})
    def test_recent_metadata(self):
        raw=(p.DATA/'source_metadata/chl_recent_info.json').read_bytes();self.assertEqual(p.recent_date(raw),'2026-12-22T12:00:00Z')
    def test_recent_mocked_refresh(self):
        meta=(p.DATA/'source_metadata/chl_recent_info.json').read_bytes()
        with tempfile.TemporaryDirectory() as d,patch.object(p,'DATA',Path(d)),patch.object(p,'download',return_value=self.sample()):
            o=p.refresh_chl('karnataka',meta);self.assertEqual(p.loadfile(Path(d)/'latest/chl_recent_karnataka.json'),o)
    def test_recent_date_mismatch(self):
        meta=(p.DATA/'source_metadata/chl_recent_info.json').read_bytes()
        with patch.object(p,'download',return_value=self.sample().replace(b'12-22',b'12-21')):
            with self.assertRaisesRegex(ValueError,'timestamp'):p.refresh_chl('karnataka',meta)
    def test_xlsx(self):self.assertEqual(len(xlsx(p.DATA/'source_metadata/stations.xlsx')['Sheet1']),216)
    def test_kmz(self):
        with zipfile.ZipFile(io.BytesIO(e.kmz('test','desc',[dict(name='x',lat=12,lon=74,value=1)],'value','m'))) as z:self.assertIn(b'74.0,12.0,0',z.read('doc.kml'))
    def test_tile(self):
        b=e.tile_kmz([dict(name='N13E074',west=74,east=75,south=12,north=13)])
        with zipfile.ZipFile(io.BytesIO(b)) as z:self.assertIn(b'74.0,12.0,0',z.read('doc.kml'))
    def test_tile_invalid(self):
        with self.assertRaises(ValueError):e.tile_kmz([dict(name='x',west=75,east=74,south=12,north=13)])
class Archives(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.o={k:p.loadfile(ARCH/(k+'.json')) for k in ['gmw_history','gmw_v4','gmw_tiles','fsi_states','fsi_karnataka','reef_stations','reef_lakshadweep','reef_maldives','chlorophyll_global','chlorophyll_karnataka','kd490_karnataka','spm_karnataka','chlorophyll_history','chl_recent_global','chl_recent_karnataka']}
    def test_gmw_count(self):self.assertEqual(len(self.o['gmw_history']['rows']),1353)
    def test_gmw_years(self):self.assertEqual(len(set(r['year'] for r in self.o['gmw_history']['rows'])),11)
    def test_global_estimate(self):
        d=a.frame(self.o['gmw_history']);v=d[(d.code=='GLOBAL')&(d.year==2020)].area_km2.iloc[0];self.assertAlmostEqual(v,147358.99096544881)
    def test_ci_audited(self):self.assertEqual(sum(not r['ci_contains_estimate'] for r in self.o['gmw_history']['rows']),10)
    def test_version4(self):self.assertEqual(len(self.o['gmw_v4']['rows']),129)
    def test_tile_count(self):self.assertEqual(len(self.o['gmw_tiles']['rows']),1521)
    def test_fsi_states(self):self.assertAlmostEqual(sum(r['area_2023_km2'] for r in self.o['fsi_states']['rows']),4991.68)
    def test_fsi_district(self):self.assertAlmostEqual(sum(r['area_2023_km2'] for r in self.o['fsi_karnataka']['rows']),14.20)
    def test_reef_count(self):self.assertEqual(len(self.o['reef_stations']['rows']),214)
    def test_reef_code(self):self.assertTrue(all(p.STRESS[r['stress']]==r['stress_code'] for r in self.o['reef_stations']['rows']))
    def test_reef_date(self):self.assertEqual(self.o['reef_stations']['valid_through'],'2026-12-23')
    def test_rvs_rows(self):self.assertEqual(len(self.o['reef_lakshadweep']['rows'])+len(self.o['reef_maldives']['rows']),30486)
    def test_rvs_end_date(self):self.assertEqual(self.o['reef_lakshadweep']['valid_through'],'2026-12-23')
    def test_colocation_real(self):self.assertEqual(len(a.exact_colocation(*(self.o[k] for k in ['chlorophyll_karnataka','kd490_karnataka','spm_karnataka']))),1393)
    def test_archive_not_current(self):self.assertEqual(self.o['chlorophyll_global']['valid_through'],'2026-11-05T12:00:00Z')
    def test_recent_date(self):self.assertEqual(self.o['chl_recent_global']['valid_through'],'2026-12-22T12:00:00Z')
    def test_recent_gaps(self):self.assertGreater(self.o['chl_recent_karnataka']['missing_cells'],0)
    def test_ocean_count(self):self.assertEqual(len(self.o['chl_recent_karnataka']['rows']),486)
    def test_reviewed_pixels(self):
        ar,m=p.load_pair();s,x,y,z=a.gmw_masks(ar,m);self.assertEqual(z['both']['pixels'],895);self.assertEqual(z['only_1996']['pixels']+z['only_2020']['pixels'],0)
    def test_crop_export(self):
        ar,m=p.load_pair();d=a.mapped_pixels(ar,m,'2020');self.assertEqual(len(d),895);self.assertTrue(d.lat.between(12.8,12.99).all())
    def test_candidate_two(self):
        o=self.o['chlorophyll_history'];self.assertEqual(int(a.chlorophyll_screen(o,o['dates'][-1]).screened.sum()),2)
if __name__=='__main__':unittest.main()
