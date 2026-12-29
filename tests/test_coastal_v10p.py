import unittest,math,tempfile,json,zipfile
from pathlib import Path
from unittest.mock import patch
from xml.etree import ElementTree as E
import numpy as np
import netCDF4 as nc
import pandas as pd
from live_engine.coastal_v10p import providers as p,analysis as a,exports
class TestPolar(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.e=p.read(p.ARCH/'extent.json');cls.t=p.read(p.ARCH/'piomas.json');cls.age=p.read(p.ARCH/'age.json');cls.g=p.read(p.ARCH/'glaciers.json');cls.s=p.read(p.ARCH/'sheets.json')
    def test_extent_rows_north(self):
        self.assertEqual(len(self.e['rows']['Arctic']),15940);self.assertEqual(self.e['rows']['Arctic'][-1],['2026-12-23',11.737,0.0])
    def test_extent_rows_south(self):
        self.assertEqual(len(self.e['rows']['Antarctic']),15940);self.assertEqual(self.e['rows']['Antarctic'][-1],['2026-12-23',6.902,0.0])
    def test_extent_date_order(self):
        for h in p.EXT:
            f=a.extent_frame(self.e,h);self.assertTrue(f.index.is_monotonic_increasing and f.index.is_unique)
    def test_recent_window(self):
        self.assertEqual(len(a.recent_compare(self.e,'Arctic',30)),30)
    def test_season(self):
        self.assertEqual(len(a.recent_compare(self.e,'Arctic',year=2024)),366)
    def test_month_coverage(self):
        d=a.monthly_means(self.e,'Arctic',9);self.assertFalse(d.empty);self.assertLess(d.year.min(),1981);self.assertGreaterEqual(d.coverage.min(),.45)
    def test_incomplete_month(self):
        d=a.monthly_means(self.e,'Arctic',12);self.assertNotIn(2026,d.year.tolist())
    def test_trend_known(self):
        d=pd.DataFrame({'year':[1980,1990,2000],'mean_extent_million_km2':[10,9,8]});self.assertAlmostEqual(a.fit_trend(d)['slope_per_decade'],-1)
    def test_trend_insufficient(self):
        with self.assertRaises(ValueError):a.fit_trend(pd.DataFrame({'year':[2000,2001],'mean_extent_million_km2':[1,2]}))
    def test_piomas_thickness(self):
        self.assertEqual(len(self.t['series']['thickness']),17214);self.assertEqual(self.t['series']['thickness'][-1],['2026-02-28',1.473])
    def test_piomas_volume(self):
        self.assertEqual(self.t['series']['volume'][-1],['2026-02-28',18.934])
    def test_age_sum(self):
        d=a.age_frame(self.age,True);np.testing.assert_allclose(d.sum(axis=1),100)
    def test_age_units(self):
        d=a.age_frame(self.age);self.assertAlmostEqual(d.iloc[0,0],self.age['rows'][0][1]*2.589988110336/1e6)
    def test_age_archive(self):
        self.assertEqual(len(self.age['rows']),33);self.assertEqual(self.age['valid_through'],'2015')
    def test_age_invalid(self):
        with self.assertRaises(ValueError):p.age_rows(b'Year,1YI,2YI,3YI,4YI,5+YI\n2000,-2,5,6,7,8\n')
    def test_glacier_coverage(self):
        self.assertEqual(len(self.g['regions']),20);self.assertEqual(len(self.g['grid']),4692);self.assertEqual(self.g['grid_year'],2025)
    def test_glacier_latest(self):
        self.assertEqual(self.g['global_series'][-1]['gt'],-408.101);self.assertEqual(self.g['global_series'][-1]['gt_sigma'],67.223)
    def test_glacier_region(self):
        f=a.glacier_frame(self.g,'ALA');self.assertEqual(int(f.index.max()),2025);self.assertGreater(len(f),40)
    def test_glacier_finite(self):
        f=a.glacier_points(self.g);self.assertTrue(np.isfinite(f).all().all());self.assertTrue((f.gt_sigma>=0).all() and (f.mwe_sigma>=0).all())
    def test_glacier_xyz(self):
        f=a.glacier_points(self.g);self.assertTrue(f.latitude.between(-90,90).all() and f.longitude.between(-180,180).all())
    def test_sheets_greenland(self):
        d=a.sheet_frame(self.s,'Greenland');self.assertEqual(len(d),213);self.assertAlmostEqual(d.mass_change_gt.iloc[-1],-5338.2)
    def test_sheets_antarctica(self):
        d=a.sheet_frame(self.s,'Antarctica');self.assertAlmostEqual(d.mass_change_gt.iloc[-1],-2364.59);self.assertTrue((d.uncertainty_gt>=0).all())
    def test_different_observation_dates(self):
        self.assertEqual(len({self.e['valid_through'],self.t['valid_through'],self.age['valid_through'],self.g['valid_through'],self.s['valid_through']}),5)
    def test_age_netcdf_import(self):
        with tempfile.TemporaryDirectory() as dr:
            path=Path(dr)/'age.nc'
            with nc.Dataset(path,'w') as d:
                d.createDimension('week',2);d.createDimension('y',722);d.createDimension('x',722)
                t=d.createVariable('week','i4',('week',));t.units='days since 2025-01-01';t[:]=[0,7]
                v=d.createVariable('ice_age','i1',('week','y','x'),zlib=True,fill_value=-99);v[0,:]=0;v[0,20,30]=5;v[0,30,40]=21;v[1,:]=16
            b=path.read_bytes();self.assertEqual(p.age_grid_info(b),('ice_age',2));v,label=p.age_grid_week(b,0);self.assertEqual(v[20,30],5);self.assertEqual(v[30,40],21);self.assertIn('2025-01-01',label);self.assertEqual(v.shape,(722,722))
            with self.assertRaises(ValueError):p.age_grid_week(b,2)
    def test_invalid_age_netcdf(self):
        with self.assertRaises((ValueError,OSError)):p.age_grid_info(b'not netcdf')
    def test_snapshot_checksum(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'x.json';p.save(path,{'key':1});self.assertEqual(p.read(path),{'key':1});q=json.loads(path.read_bytes());q['payload']['key']=2;path.write_text(json.dumps(q))
            with self.assertRaises(ValueError):p.read(path)
    def test_archive_fallback(self):
        with tempfile.TemporaryDirectory() as tmp:
            data=Path(tmp);(data/'archive').mkdir();p.save(data/'archive'/'x.json',{'valid_through':'2025'})
            with patch.object(p,'DATA',data),patch.object(p,'ARCH',data/'archive'):
                self.assertEqual(p.load('x')[1],'Bundled provider archive')
                p.retain('x',{'valid_through':'2026'});self.assertEqual(p.load('x')[0]['valid_through'],'2026')
                with self.assertRaises(ValueError):p.retain('x',{'valid_through':'2024'})
                (data/'latest'/'x.json').write_text('invalid');self.assertEqual(p.load('x')[0]['valid_through'],'2025')
    def test_refresh_isolation(self):
        with patch.object(p,'refresh_extent',side_effect=ValueError('offline')),patch.object(p,'refresh_polar',return_value={'valid_through':'2026-12-23'}),patch.object(p,'refresh_piomas',side_effect=OSError('offline')),patch.object(p,'retain') as r:
            z=p.refresh_all();self.assertFalse(z['extent']['ok']);self.assertTrue(z['polar']['ok']);self.assertFalse(z['piomas']['ok']);r.assert_called_once()
    def test_future_date(self):
        with self.assertRaises(ValueError):p.dated('9999-12-01')
    def test_reject_unknown_key(self):
        with self.assertRaises(ValueError):p.load('../x')
    def test_overlay_index(self):
        q={'k':exports.NS};path=exports.ROOT
        for name in ('local_index.kml','live_network.kml'):
            d=E.parse(path/name);links=[v.text for v in d.findall('.//k:Link/k:href',q)];self.assertEqual(len(links),13);self.assertTrue(all((path/x.split('/')[-1]).is_file() for x in links))
    def test_glacier_kmz(self):
        with zipfile.ZipFile(exports.ROOT/'glacier_mass_change.kmz') as z:
            self.assertIsNone(z.testzip());d=E.fromstring(z.read('doc.kml'));self.assertEqual(len(d.findall('.//{'+exports.NS+'}Placemark')),4692)
def daily(day,hemisphere,key):
    def test(self):
        o=p.read(p.ARCH/(p.polar_key(day)+'.json'));y,x,v=a.grid(o,hemisphere,key)
        self.assertEqual(o['valid_through'],day);self.assertEqual(v.shape,(40,360));self.assertTrue(np.isfinite(v).any());self.assertTrue(np.isnan(v).any())
        self.assertTrue(np.all(np.diff(x)>0));self.assertTrue((np.abs(y)>=50).all());z=a.points(o,hemisphere,key);self.assertEqual(len(z),np.isfinite(v).sum())
        if key=='ice_fraction':self.assertTrue(z[key].between(0,100).all())
        elif key=='sst_c':self.assertTrue(z[key].between(-3,45).all())
        else:self.assertTrue(z[key].between(-12,12).all())
        self.assertTrue(math.isfinite(a.sampled_mean(o,hemisphere,key)))
    return test
for day in range(17,24):
    for hem in p.EXT:
        for k in ('ice_fraction','sst_c','anomaly_c'):
            setattr(TestPolar,f'test_{day}_{hem}_{k}',daily(f'2026-12-{day}',hem,k))
if __name__=='__main__':unittest.main()
