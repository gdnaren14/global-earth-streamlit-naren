import json,tempfile,unittest,math
from pathlib import Path
from unittest.mock import patch
from live_engine.coastal_v10m import providers as p,analysis as a
class ArchiveTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.d={k:p.load(k)[0] for k in ['obis_'+x for x in p.GRID_KEYS]+['turtle_decades','mpa_coverage','us_mpa','ca_mpa','reef_stations','gmw_history','gmw_v4','fsi_karnataka']}
    def test_global_record_count(self):self.assertEqual(self.d['obis_global']['statistics']['records'],167456213)
    def test_global_species(self):self.assertEqual(self.d['obis_global']['statistics']['species'],140049)
    def test_india_record_count(self):self.assertEqual(self.d['obis_india']['statistics']['records'],436661)
    def test_india_species(self):self.assertEqual(self.d['obis_india']['statistics']['species'],18136)
    def test_karnataka_records(self):self.assertEqual(self.d['obis_karnataka']['statistics']['records'],56991)
    def test_karnataka_species(self):self.assertEqual(self.d['obis_karnataka']['statistics']['species'],4437)
    def test_grid_conservation(self):
        for k in p.GRID_KEYS:
            o=self.d['obis_'+k];self.assertEqual(sum(r['value'] for r in o['rows'])+o['suppressed_record_total'],o['grid_record_total']);self.assertEqual(len(o['rows'])+o['suppressed_cells'],o['provider_cell_count'])
    def test_grid_suppression(self):
        for k in p.GRID_KEYS:self.assertTrue(all(r['value']>=10 for r in self.d['obis_'+k]['rows']))
    def test_grid_no_individual_fields(self):
        for k in p.GRID_KEYS:
            for r in self.d['obis_'+k]['rows']:self.assertEqual(set(r),{'west','east','south','north','lat','lon','value'})
    def test_grid_taxon_spatial_privacy(self):
        for k in p.TAXA:self.assertEqual((self.d['obis_'+k]['width_deg'],self.d['obis_'+k]['height_deg']),(11.25,5.625))
    def test_grid_regional_precision(self):
        for k in p.WINDOWS:self.assertEqual((self.d['obis_'+k]['width_deg'],self.d['obis_'+k]['height_deg']),(1.40625,1.40625))
    def test_grid_historical_cutoff(self):
        for k in p.GRID_KEYS:self.assertEqual(self.d['obis_'+k]['valid_through'],'2020-12-31')
    def test_grid_coordinates(self):
        for k in p.GRID_KEYS:
            for r in self.d['obis_'+k]['rows']:p.xy(r['south'],r['west']);p.xy(r['north'],r['east'])
    def test_cetacea_count(self):self.assertEqual(self.d['obis_cetacea']['grid_record_total'],1914245)
    def test_turtle_count(self):self.assertEqual(self.d['obis_turtle']['grid_record_total'],420497)
    def test_seagrass_actual(self):self.assertGreater(self.d['obis_seagrass_zoster']['grid_record_total'],50000)
    def test_contributor_url(self):
        for k in p.GRID_KEYS:self.assertIn('/dataset?',self.d['obis_'+k]['contributor_query'])
    def test_credit_counts_reconcile(self):
        for k in p.GRID_KEYS:
            o=self.d['obis_'+k];c=o['contributors'];self.assertEqual(c['records'],o['grid_record_total']);self.assertEqual(sum(x['records'] for x in c['rows']),c['records'])
    def test_credit_ids_unique(self):
        for k in p.GRID_KEYS:
            c=self.d['obis_'+k]['contributors'];self.assertEqual(c['returned_dataset_count'],len({r['id'] for r in c['rows']}))
    def test_credit_no_contact_fields(self):
        for k in p.GRID_KEYS:
            for r in self.d['obis_'+k]['contributors']['rows']:self.assertEqual(set(r),{'id','title','citation','rights','url','records'})
    def test_credit_declared_mismatch_retained(self):
        c=self.d['obis_global']['contributors'];self.assertEqual((c['declared_dataset_total'],c['returned_dataset_count']),(6175,6221))
    def test_turtle_credits_reconciled(self):self.assertEqual(self.d['turtle_decades']['record_total'],self.d['turtle_decades']['contributors']['records'])
    def test_turtle_decades(self):
        d=self.d['turtle_decades']['rows'];self.assertTrue(all(r['decade']%10==0 and r['decade']<=2020 and r['value']>=10 for r in d))
    def test_mpa_latest(self):self.assertEqual(self.d['mpa_coverage']['valid_through'],'2025')
    def test_mpa_india_latest(self):self.assertEqual(a.coverage_history(self.d['mpa_coverage'],'IND').iloc[-1].value,.3)
    def test_mpa_bounds(self):self.assertTrue(all(0<=r['value']<=100 for r in self.d['mpa_coverage']['rows']))
    def test_mpa_world_aggregate(self):self.assertGreater(len(a.coverage_history(self.d['mpa_coverage'],'WLD')),0)
    def test_mpa_us_count(self):self.assertEqual(len(self.d['us_mpa']['rows']),981)
    def test_mpa_ca_count(self):self.assertEqual(len(self.d['ca_mpa']['rows']),197)
    def test_ca_geom(self):
        from shapely.geometry import shape
        for r in self.d['ca_mpa']['rows']:
            g=shape(r['geometry']);self.assertFalse(g.is_empty);self.assertIn(g.geom_type,('Polygon','MultiPolygon'))
    def test_reef_date(self):self.assertEqual(self.d['reef_stations']['valid_through'],'2026-12-23')
    def test_reef_count(self):self.assertEqual(len(self.d['reef_stations']['rows']),214)
    def test_gmw_history(self):self.assertEqual(len(a.mangrove_trend(self.d['gmw_history'],'IND')),11)
    def test_gmw_baseline(self):self.assertEqual(self.d['gmw_v4']['valid_through'],'2020')
    def test_fsi_districts(self):self.assertEqual(len(self.d['fsi_karnataka']['rows']),3)
    def test_provenance(self):
        for o in self.d.values():
            for s in o['sources']:self.assertTrue(s['url'].startswith('https://'))
class Formulas(unittest.TestCase):
    def test_example(self):self.assertEqual(a.coverage_scenario(1000,150,200,50),dict(before_pct=15.,after_pct=30.,additional_pct=15.,additional_area=150.))
    def test_overlap(self):self.assertEqual(a.coverage_scenario(100,30,20,20)['after_pct'],30)
    def test_full(self):self.assertEqual(a.coverage_scenario(100,40,60,0)['after_pct'],100)
    def test_zero_domain(self):self.assertRaises(ValueError,a.coverage_scenario,0,0,0,0)
    def test_negative(self):self.assertRaises(ValueError,a.coverage_scenario,100,-1,10,0)
    def test_overlapping_too_much(self):self.assertRaises(ValueError,a.coverage_scenario,100,10,10,11)
    def test_union_exceeds_domain(self):self.assertRaises(ValueError,a.coverage_scenario,100,80,40,0)
    def test_nonfinite(self):self.assertRaises(ValueError,a.coverage_scenario,float('nan'),10,10,0)
    def test_grid_threshold(self):
        o,_=p.load('obis_karnataka');d=a.grid_stats(o,1000);self.assertTrue(all(r['value']>=1000 for r in d['rows']));self.assertEqual(d['cells'],len(d['rows']))
    def test_suppression_guard(self):
        o,_=p.load('obis_karnataka');self.assertRaises(ValueError,a.grid_stats,o,0)
class ValidatorTests(unittest.TestCase):
    def grid(self,n=10):
        return {'type':'FeatureCollection','features':[{'type':'Feature','geometry':{'type':'Polygon','coordinates':[[[0,0],[11.25,0],[11.25,5.625],[0,5.625],[0,0]]]},'properties':{'n':n}}]}
    def test_credit_bad_sum(self):
        d={'total':1,'results':[{'id':'80479e14-2730-436d-acaa-b63bdc7dd06f','records':2}]}
        self.assertRaises(ValueError,p.parse_contributors,json.dumps(d).encode(),3)
    def test_credit_duplicate(self):
        d={'total':2,'results':[{'id':'80479e14-2730-436d-acaa-b63bdc7dd06f','records':2}]*2}
        self.assertRaises(ValueError,p.parse_contributors,json.dumps(d).encode(),4)
    def test_grid_parse_valid(self):self.assertEqual(p.parse_grid(json.dumps(self.grid()).encode(),'global',[])['grid_record_total'],10)
    def test_grid_wrong_precision(self):
        g=self.grid();g['features'][0]['geometry']['coordinates'][0][1][0]=1
        self.assertRaises(ValueError,p.parse_grid,json.dumps(g).encode(),'global',[])
    def test_grid_duplicate(self):
        g=self.grid();g['features']*=2;self.assertRaises(ValueError,p.parse_grid,json.dumps(g).encode(),'global',[])
    def test_grid_bad_n(self):
        self.assertRaises(ValueError,p.parse_grid,json.dumps(self.grid(-1)).encode(),'global',[])
    def test_grid_no_releasable(self):self.assertRaises(ValueError,p.parse_grid,json.dumps(self.grid(3)).encode(),'global',[])
    def test_grid_count_mismatch(self):self.assertRaises(ValueError,p.parse_grid,json.dumps(self.grid()).encode(),'global',[],{'records':9})
    def test_unknown_group(self):self.assertRaises(ValueError,p.obis_url,'Unknown exact species')
    def test_cutoff_url(self):self.assertIn('enddate=2020-12-31',p.obis_url('cetacea'))
    def test_location_query(self):self.assertIn('geometry=POLYGON',p.obis_url('karnataka'))
    def test_bad_api_page(self):self.assertRaises(ValueError,p.api_rows,b'[{"pages":2,"total":3},[]]')
    def test_bad_integer(self):self.assertRaises(ValueError,p.integer,True)
    def test_decades_date(self):self.assertRaises(ValueError,p.parse_years,b'[{"year":2021,"records":1}]',[])
    def test_decades_duplicate(self):self.assertRaises(ValueError,p.parse_years,b'[{"year":2000,"records":1},{"year":2000,"records":2}]',[])
    def test_decadal_bin(self):self.assertEqual(p.parse_years(b'[{"year":2001,"records":4},{"year":2002,"records":6}]',[])['rows'],[{'decade':2000,'value':10}])
    def test_archive_checksum(self):
        with tempfile.TemporaryDirectory() as td:
            f=Path(td)/'test.json';p.save(f,{'x':1});self.assertEqual(p.read(f),{'x':1});o=json.loads(f.read_text());o['payload']['x']=2;f.write_text(json.dumps(o));self.assertRaises(ValueError,p.read,f)
    def test_invalid_key(self):self.assertRaises(ValueError,p.load,'../evil')
    def test_rollback(self):
        with patch.object(p,'load',return_value=({'valid_through':'2025'},'archive')):self.assertRaises(ValueError,p.retain,'mpa_coverage',{'valid_through':'2024'})
    def test_offline_refresh(self):
        with patch.object(p,'download',side_effect=OSError('offline')),patch.object(p,'retain') as save:
            self.assertRaises(OSError,p.refresh_mpa);save.assert_not_called()
    def test_us_incomplete(self):self.assertRaises(ValueError,p.parse_us,b'{"features":[]}',b'{"count":1}',[])
    def test_ca_incomplete(self):self.assertRaises(ValueError,p.parse_ca,b'{"type":"FeatureCollection","features":[]}',b'{"count":1}',[])
if __name__=='__main__':unittest.main()
