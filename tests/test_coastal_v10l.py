import json,tempfile,unittest,math
from pathlib import Path
from unittest.mock import patch
import numpy as np
from live_engine.coastal_v10l import providers as p,analysis as a,exports as e
class ArchiveTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.data={k:p.load(k)[0] for k in ('capture','aquaculture','sst','oxygen','chl_global','chl_karnataka','cmfri','cmfri_headlines','fao_marine')}
    def test_capture_actual(self):
        o=self.data['capture'];self.assertGreater(len(o['rows']),12000);self.assertEqual(o['valid_through'],'2024');self.assertIn('WLD',o['countries']);self.assertIn('IND',o['countries'])
    def test_aqua_actual(self):self.assertGreater(len(self.data['aquaculture']['rows']),12000)
    def test_wb_unique(self):
        for k in ('capture','aquaculture'):
            r=self.data[k]['rows'];self.assertEqual(len({(q['code'],q['year']) for q in r}),len(r));self.assertTrue(all(q['value']>=0 for q in r))
    def test_wb_aggregate(self):self.assertEqual(len(a.stats(self.data['capture'],2024).query("code=='WLD'")),1)
    def test_wb_india_history(self):self.assertGreater(len(a.trend(self.data['capture'],'IND')),50)
    def test_wb_annual_sorted(self):self.assertTrue(a.trend(self.data['aquaculture'],'IND').year.is_monotonic_increasing)
    def test_india_table(self):self.assertEqual(sum(i['value'] for i in self.data['cmfri']['rows'] if i['year']==2024),3450105)
    def test_india_2023_reported(self):self.assertEqual(self.data['cmfri']['reported_totals']['2023'],3530491)
    def test_karnataka_2024(self):self.assertEqual(next(q['value'] for q in self.data['cmfri']['rows'] if q['state']=='Karnataka' and q['year']==2024),400270)
    def test_karnataka_2023(self):self.assertEqual(next(q['value'] for q in self.data['cmfri']['rows'] if q['state']=='Karnataka' and q['year']==2023),603658)
    def test_cmfri_2025(self):self.assertEqual(self.data['cmfri_headlines']['rows'][-1]['value'],3.57)
    def test_fao_marine(self):self.assertEqual(self.data['fao_marine']['rows'][0]['value'],81)
    def test_sst_date(self):self.assertEqual(self.data['sst']['valid_through'],'2026-12-22')
    def test_sst_mask(self):
        for reg,v in self.data['sst']['regions'].items():
            self.assertEqual(v['requested_cells'],v['missing_cells']+len(v['rows']));self.assertTrue(all(-3<=r['value']<=45 for r in v['rows']))
    def test_sst_unique(self):
        for v in self.data['sst']['regions'].values():self.assertEqual(len(v['rows']),len({(r['lat'],r['lon']) for r in v['rows']}))
    def test_oxygen_depths(self):self.assertEqual(self.data['oxygen']['depths'],[0,50,100,200,500,1000])
    def test_oxygen_units(self):self.assertEqual(self.data['oxygen']['unit'],'µmol/kg')
    def test_oxygen_dates(self):self.assertEqual(self.data['oxygen']['valid_through'],'2022')
    def test_oxygen_layer(self):
        for v in self.data['oxygen']['layers'].values():
            self.assertTrue(all(0<=r['value']<=650 for r in v['rows']));self.assertEqual(len(v['rows'])+v['missing_cells'],v['requested_cells'])
    def test_chl_mask(self):
        for k in ('chl_global','chl_karnataka'):
            o=self.data[k];self.assertEqual(len(o['rows'])+o['missing_cells'],o['requested_cells']);self.assertGreater(o['missing_cells'],0)
    def test_chl_time(self):self.assertEqual(self.data['chl_karnataka']['valid_through'][:10],self.data['sst']['valid_through'])
    def test_all_coordinates(self):
        for k in ('chl_global','chl_karnataka','cmfri'):
            for row in self.data[k]['rows']:p.xy(row['lat'],row['lon'])
    def test_provenance(self):
        for o in self.data.values():
            for s in o['sources']:
                self.assertTrue(s['url'].startswith('https://'))
                if 'sha256' in s:self.assertRegex(s['sha256'],r'^[0-9a-f]{64}$')
class FormulaTests(unittest.TestCase):
    def test_productivity(self):np.testing.assert_allclose(a.productivity([1,2],10,20,.5),[100,200])
    def test_productivity_dark(self):np.testing.assert_allclose(a.productivity([2],10,20,0),[0])
    def test_productivity_negative(self):self.assertRaises(ValueError,a.productivity,[-1],10,20,.5)
    def test_productivity_unbounded(self):self.assertRaises(ValueError,a.productivity,[1],101,20,.5)
    def test_productivity_nan(self):self.assertRaises(ValueError,a.productivity,[np.nan],10,20,.5)
    def test_oxygen_conversion(self):self.assertAlmostEqual(float(a.oxygen_mass(200)),6.55959,places=4)
    def test_oxygen_zero(self):self.assertEqual(float(a.oxygen_mass(0)),0)
    def test_oxygen_negative(self):self.assertRaises(ValueError,a.oxygen_mass,-1)
    def test_oxygen_density(self):self.assertRaises(ValueError,a.oxygen_mass,10,999)
    def test_upwelling_sign(self):
        r=a.upwelling([{'lat':12.5,'lon':71,'value':28},{'lat':12.5,'lon':74,'value':25}])
        self.assertEqual(r.iloc[0].contrast_C,3)
    def test_upwelling_missing(self):
        r=a.upwelling([{'lat':12.5,'lon':71,'value':28}]);self.assertTrue(math.isnan(r.iloc[0].contrast_C))
    def test_foodweb_mass(self):
        for v in (0,.2,1):
            d=a.foodweb(365,[100,20,10,5],v,v,v,v);np.testing.assert_allclose(d.sum(axis=1),135,atol=1e-10);self.assertTrue((d>=-1e-12).all().all())
    def test_foodweb_zero(self):
        d=a.foodweb(5,[1,2,3,4],0,0,0,0);np.testing.assert_allclose(d.values,np.tile([1,2,3,4],(6,1)))
    def test_foodweb_negative(self):self.assertRaises(ValueError,a.foodweb,5,[1,-1,3,4],0,0,0,0)
    def test_foodweb_bad_rate(self):self.assertRaises(ValueError,a.foodweb,5,[1,2,3,4],1.1,0,0,0)
    def test_thermal_inclusive(self):
        d=a.thermal_filter([{'value':24},{'value':30},{'value':32}],24,30);self.assertEqual(d.in_band.tolist(),[True,True,False])
    def test_thermal_bad(self):self.assertRaises(ValueError,a.thermal_filter,[],30,20)
    def test_import_aqua(self):self.assertEqual(len(a.import_aqua(b'site,lat,lon,date,production_t\nA,12,75,2024-01-01,2\n')),1)
    def test_import_bad_coordinates(self):self.assertRaises(ValueError,a.import_aqua,b'site,lat,lon,date,production_t\nA,92,75,2024-01-01,2\n')
    def test_import_duplicate(self):self.assertRaises(ValueError,a.import_aqua,b'site,lat,lon,date,production_t\nA,12,75,2024-01-01,2\nA,12,75,2024-01-01,3\n')
    def test_import_invalid_date(self):self.assertRaises(ValueError,a.import_aqua,b'site,lat,lon,date,production_t\nA,12,75,bad,2\n')
    def test_import_negative(self):self.assertRaises(ValueError,a.import_aqua,b'site,lat,lon,date,production_t\nA,12,75,2024-01-01,-1\n')
class ProviderTests(unittest.TestCase):
    def test_snapshot_roundtrip(self):
        with tempfile.TemporaryDirectory() as td:
            x=Path(td)/'p.json';p.save(x,{'x':5});self.assertEqual(p.read(x),{'x':5})
    def test_checksum_error(self):
        with tempfile.TemporaryDirectory() as td:
            x=Path(td)/'p.json';p.save(x,{'x':5});o=json.loads(x.read_bytes());o['payload']['x']=8;x.write_text(json.dumps(o));self.assertRaises(ValueError,p.read,x)
    def test_invalid_name(self):self.assertRaises(ValueError,p.load,'../x')
    def test_rollback(self):
        with patch.object(p,'load',return_value=({'valid_through':'2026-12-24'},'')):
            self.assertRaises(ValueError,p.retain,'sst',{'valid_through':'2026-12-23'})
    def test_api_pagination(self):self.assertRaises(ValueError,p.api_rows,b'[{"pages":2,"total":1},[{}]]')
    def test_sst_url(self):self.assertTrue(p.sst_url('2026-12-22').endswith('/202612/oisst-avhrr-v02r01.20261222_preliminary.nc'))
    def test_sst_final_url(self):self.assertFalse('preliminary' in p.sst_url('2026-12-22',False))
    def test_xy_invalid(self):self.assertRaises(ValueError,p.xy,91,0)
    def test_xy_nan(self):self.assertRaises(ValueError,p.xy,0,np.nan)
    def test_chl_unit_reject(self):self.assertRaises(ValueError,p.parse_chl,b'time,latitude,longitude,chlor_a\nUTC,degrees_north,degrees_east,wrong\n','global','x',[])
    def test_chl_valid_fixture(self):
        s='2026-12-22T12:00:00Z';b=('time,latitude,longitude,chlor_a\nUTC,degrees_north,degrees_east,mg m^-3\n'+'\n'.join(f'{s},{i},70,1.5' for i in range(10))+'\n'+s+',10,70,NaN\n').encode()
        o=p.parse_chl(b,'global',s,[]);self.assertEqual(o['missing_cells'],1);self.assertEqual(len(o['rows']),10)
    def test_chl_duplicate(self):
        b=b'time,latitude,longitude,chlor_a\nUTC,degrees_north,degrees_east,mg m^-3\nx,10,10,1\nx,10,10,2\n';self.assertRaises(ValueError,p.parse_chl,b,'global','x',[])
    def test_chl_mismatch(self):
        b=b'time,latitude,longitude,chlor_a\nUTC,degrees_north,degrees_east,mg m^-3\ny,10,10,1\n';self.assertRaises(ValueError,p.parse_chl,b,'global','x',[])
    def test_failed_refresh_no_replace(self):
        with patch.object(p,'download',side_effect=OSError('offline')),patch.object(p,'retain') as save:
            self.assertRaises(OSError,p.refresh_wb,'capture');save.assert_not_called()
if __name__=='__main__':unittest.main()
