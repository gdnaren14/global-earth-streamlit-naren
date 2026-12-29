import unittest,json,tempfile,io,zipfile,math,sys
from pathlib import Path
from unittest.mock import patch
from xml.etree import ElementTree as ET
import pandas as pd
import numpy as np
from live_engine.coastal_v10k import providers as p,analysis as a,exports as e
NS={'k':e.K}
class ArchiveTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.micro=p.checked(p.ARCH/'microplastics.json');cls.river=p.checked(p.ARCH/'river_plastic.json');cls.m=a.frame(cls.micro);cls.r=a.frame(cls.river)
    def test_micro_count(self):self.assertEqual(len(self.m),22530)
    def test_unique_ids(self):self.assertEqual(self.m.id.nunique(),22530)
    def test_numeric(self):self.assertEqual(self.m.value.notna().sum(),16713)
    def test_nulls(self):self.assertEqual(self.m.value.isna().sum(),5817)
    def test_zero_preserved(self):self.assertGreater((self.m.value==0).sum(),0)
    def test_units(self):self.assertEqual(set(self.m.unit),p.UNITS)
    def test_dates(self):self.assertEqual((self.micro['first_sample'],self.micro['valid_through']),('1972-04-20','2023-02-12'))
    def test_karnataka_gap(self):self.assertEqual(len(a.region(self.m,'Karnataka-region window')),0)
    def test_india_window(self):self.assertEqual(len(a.region(self.m,'India-region window')),369)
    def test_single_medium(self):
        z=a.micro_filter(self.m,'Ocean sediment','pieces kg-1 d.w.')
        self.assertEqual(len(z),508);self.assertEqual(z.medium.nunique(),1)
    def test_year_filter(self):
        z=a.micro_filter(self.m,'Ocean water','pieces/m3',years=(1990,2000));self.assertTrue(z.date.str[:4].astype(int).between(1990,2000).all())
    def test_timeline_counts(self):
        z=a.micro_filter(self.m,'Ocean water','pieces/m3');self.assertEqual(a.count_timeline(z).records.sum(),len(z))
    def test_empty_timeline(self):self.assertTrue(a.count_timeline(self.m.iloc[:0]).empty)
    def test_river_count(self):self.assertEqual(len(self.r),31819)
    def test_model_sum(self):self.assertAlmostEqual(self.r.tonnes_per_year.sum(),1005984.146652,places=4)
    def test_river_zero(self):self.assertTrue((self.r.tonnes_per_year==0).any())
    def test_river_k(self):self.assertEqual(len(a.region(self.r,'Karnataka-region window')),141)
    def test_river_india(self):self.assertEqual(len(a.region(self.r,'India-region window')),3679)
    def test_sort(self):self.assertTrue(a.ranked_rivers(self.r,500).tonnes_per_year.is_monotonic_decreasing)
    def test_bad_top(self):
        with self.assertRaises(ValueError):a.ranked_rivers(self.r,0)
    def test_country_india(self):
        d=a.frame(p.checked(p.ARCH/'country_plastic.json'));self.assertEqual(int(d[d.code=='IND'].tonnes_per_year.iloc[0]),126513)
    def test_cwqi_k(self):
        d=a.frame(p.checked(p.ARCH/'cwqi.json'));r=d[(d.state=='Karnataka')&(d.year=='2023-24')].iloc[0];self.assertEqual([r.shore,r.nearshore,r.offshore],[65,65,73])
    def test_cwqi_missing(self):
        d=a.frame(p.checked(p.ARCH/'cwqi.json'));self.assertTrue(pd.isna(d[(d.state=='Lakshadweep')&(d.year=='2023-24')].shore.iloc[0]))
    def test_ospar(self):
        d=a.frame(p.checked(p.ARCH/'ospar_beach_litter.json'));self.assertEqual(len(d),114);self.assertTrue((d.median_total_count>=0).all())
    def test_sar_scene_count(self):self.assertEqual(len(p.checked(p.ARCH/'sar_catalogue.json')['rows']),20)
    def test_sar_timestamp(self):self.assertTrue(p.checked(p.ARCH/'sar_catalogue.json')['valid_through'].startswith('2026-12-18'))
class ProviderTests(unittest.TestCase):
    def setUp(self):self.stamp='2026-12-25T00:00:00Z'
    def sample(self):
        return {'OBJECTID':1,'Latitude__degree_':13,'Longitude_degree_':74,'Location_Oceans':'Indian Ocean','Location_Regions':None,'Location_SubRegions':None,'Country':None,'State':None,'Beach_Location':None,'Medium':'Ocean water','Sampling_Method':'Net','Mesh_size__mm_':.3,'Water_Sample_Depth__m_':0,'Microplastics_measurement':0,'Unit':'pieces/m3','Short_Reference':'unit-test fixture','DOI':None,'NCEI_Accession_No':1,'Date_m_d_yyyy':1000000000000}
    def raw(self,s):return json.dumps({'features':[{'attributes':x} for x in s]}).encode()
    def test_count(self):self.assertEqual(p.parse_count(b'{"count":10}'),10)
    def test_bad_count(self):
        for b in (b'{"count":100001}',b'{"count":0}',b'{"count":true}',b'{"error":{}}'):
            with self.subTest(b=b),self.assertRaises(ValueError):p.parse_count(b)
    def test_sample_date(self):self.assertEqual(p.parse_micro([self.raw([self.sample()])],1,[],self.stamp)['rows'][0]['date'],'2001-09-09')
    def test_missing_numeric(self):
        s=self.sample();s['Microplastics_measurement']=None;self.assertIsNone(p.parse_micro([self.raw([s])],1,[],self.stamp)['rows'][0]['value'])
    def test_negative_value(self):
        s=self.sample();s['Microplastics_measurement']=-1
        with self.assertRaises(ValueError):p.parse_micro([self.raw([s])],1,[],self.stamp)
    def test_duplicate(self):
        with self.assertRaises(ValueError):p.parse_micro([self.raw([self.sample(),self.sample()])],2,[],self.stamp)
    def test_incomplete(self):
        with self.assertRaises(ValueError):p.parse_micro([self.raw([self.sample()])],2,[],self.stamp)
    def test_unknown_unit(self):
        s=self.sample();s['Unit']='kg'
        with self.assertRaises(ValueError):p.parse_micro([self.raw([s])],1,[],self.stamp)
    def test_future(self):
        s=self.sample();s['Date_m_d_yyyy']=4102444800000
        with self.assertRaises(ValueError):p.parse_micro([self.raw([s])],1,[],self.stamp)
    def test_bad_coordinate(self):
        for lat,lon in [(91,0),(0,181),(float('nan'),0)]:
            with self.subTest(lat=lat,lon=lon),self.assertRaises(ValueError):p.point(lat,lon)
    def test_atomic_checksum(self):
        with tempfile.TemporaryDirectory() as td:
            q=Path(td)/'f';p.atomic(q,{'x':1});self.assertEqual(p.checked(q),{'x':1})
            d=json.loads(q.read_text());d['payload']['x']=2;q.write_text(json.dumps(d))
            with self.assertRaises(ValueError):p.checked(q)
    def test_archive_fallback(self):
        with tempfile.TemporaryDirectory() as td,patch.object(p,'DATA',Path(td)),patch.object(p,'ARCH',Path(td)/'archive'):
            q=Path(td);p.atomic(q/'archive/x.json',{'valid_through':'2020','rows':[1]});(q/'latest').mkdir();(q/'latest/x.json').write_text('{}');self.assertEqual(p.load('x')[0]['rows'],[1])
    def test_rollback(self):
        with tempfile.TemporaryDirectory() as td,patch.object(p,'DATA',Path(td)),patch.object(p,'ARCH',Path(td)/'archive'):
            p.atomic(Path(td)/'archive/x.json',{'valid_through':'2020','rows':[1]})
            with self.assertRaises(ValueError):p.retain('x',{'valid_through':'2019','rows':[2]})
    def test_empty_retain(self):
        with self.assertRaises(ValueError):p.retain('x',{'valid_through':'2021','rows':[]})
    def test_path_reject(self):
        with self.assertRaises(ValueError):p.load('../x')
    def test_sar_window_url(self):self.assertIn('SENTINEL-1',p.sar_url('2026-12-01T00:00:00Z','2026-12-25T00:00:00Z'))
    def test_sar_window_invalid(self):
        with self.assertRaises(ValueError):p.sar_url('2026-10-01T00:00:00Z','2026-12-25T00:00:00Z')
    def test_sar_truncation(self):
        with self.assertRaises(ValueError):p.parse_sar(b'{"value":[],"@odata.nextLink":"x"}',[],self.stamp)
    def test_sar_invalid_ring(self):
        o={'Id':'12345678-1234-1234-1234-123456789abc','Name':'S1A_IW_GRDH_A','Online':True,'ContentDate':{'Start':'2026-12-01T00:00:00Z','End':'2026-12-01T00:01:00Z'},'GeoFootprint':{'type':'Polygon','coordinates':[[[0,0],[0,1],[1,1],[1,0]]]}}
        with self.assertRaises(ValueError):p.parse_sar(json.dumps({'value':[o]}).encode(),[],self.stamp)
class ResearchTests(unittest.TestCase):
    def sar(self,water=1):
        return pd.DataFrame({'lat':np.linspace(12,12.1,25),'lon':np.linspace(73,73.1,25),'sigma0_db':[-10]*24+[-18],'water_mask':[water]*25}).to_csv(index=False).encode()
    def test_sar_screen(self):
        q,m=a.sar_screen(self.sar(),5);self.assertEqual(m,-10);self.assertEqual(q.candidate.sum(),1)
    def test_sar_mask(self):
        with self.assertRaises(ValueError):a.sar_screen(self.sar(0))
    def test_sar_threshold(self):
        with self.assertRaises(ValueError):a.sar_screen(self.sar(),0)
    def test_sar_duplicate(self):
        d=pd.read_csv(io.BytesIO(self.sar()));d.iloc[-1]=d.iloc[0]
        with self.assertRaises(ValueError):a.sar_screen(d.to_csv(index=False).encode())
    def test_no_data_csv(self):
        with self.assertRaises(ValueError):a.beach_csv(b'survey_id,time_utc,lat,lon,transect_m,category,item_count\n')
    def beach(self):
        return b'survey_id,time_utc,lat,lon,transect_m,category,item_count\ns1,2020-01-01T00:00:00Z,13,74,50,plastic,10\ns1,2020-01-01T00:00:00Z,13,74,50,metal,5\n'
    def test_beach_scaling(self):self.assertEqual(a.beach_csv(self.beach()).items_per_100m.sum(),30)
    def test_beach_duplicate(self):
        with self.assertRaises(ValueError):a.beach_csv(self.beach().replace(b',metal,',b',plastic,'))
    def test_beach_integer(self):
        with self.assertRaises(ValueError):a.beach_csv(self.beach().replace(b'plastic,10',b'plastic,1.5'))
    def test_beach_time(self):
        with self.assertRaises(ValueError):a.beach_csv(self.beach().replace(b'00:00:00Z',b'00:00:00'))
    def test_beach_conflict(self):
        with self.assertRaises(ValueError):a.beach_csv(self.beach().replace(b'50,metal',b'100,metal'))
    def discharge(self):
        return b'sample_id,time_utc,lat,lon,analyte,concentration_mg_l,flow_m3_s,source\ns1,2020-01-01T00:00:00Z,13,74,tracer,2,3,test fixture\n'
    def test_discharge_units(self):self.assertAlmostEqual(a.discharge_csv(self.discharge()).instantaneous_load_kg_day.iloc[0],518.4)
    def test_discharge_negative(self):
        with self.assertRaises(ValueError):a.discharge_csv(self.discharge().replace(b',2,3,',b',-2,3,'))
    def test_discharge_missing_source(self):
        with self.assertRaises(ValueError):a.discharge_csv(self.discharge().replace(b'test fixture',b''))
    def test_mass_balance(self):
        v=a.transport(2,3,2,2,.2);self.assertAlmostEqual(v['delivered_kg_day'],207.36);self.assertAlmostEqual(sum(v[k] for k in ('retained_kg_day','decayed_kg_day','delivered_kg_day')),v['source_kg_day'])
    def test_zero_q(self):self.assertEqual(a.transport(0,4,3,4,.2)['delivered_kg_day'],0)
    def test_retention(self):self.assertEqual(a.transport(1,1,1,1,1)['delivered_kg_day'],0)
    def test_decay_invalid(self):
        with self.assertRaises(ValueError):a.transport(1,1,1,0,.3)
    def test_zero_drift(self):
        d=a.drift(13,74,0,0,0,0,0,6);self.assertTrue((d.lon==74).all());self.assertEqual(len(d),7)
    def test_east_drift(self):
        d=a.drift(0,0,1,0,0,0,0,1);self.assertAlmostEqual(d.lon.iloc[-1],3600/6371008.8*180/math.pi,places=8);self.assertAlmostEqual(d.lat.iloc[-1],0)
    def test_dateline(self):
        d=a.drift(0,179.99,2,0,0,0,0,1);self.assertTrue(d.lon.iloc[-1]<-179)
    def test_drift_windage(self):
        d=a.drift(0,0,0,0,10,0,.03,1);self.assertAlmostEqual(d.step_path_km.iloc[-1],1.08)
    def test_drift_bounds(self):
        with self.assertRaises(ValueError):a.drift(0,0,0,0,0,0,.2,24)
class ExportTests(unittest.TestCase):
    def xml(self,b):
        with zipfile.ZipFile(io.BytesIO(b)) as z:self.assertIsNone(z.testzip());return ET.fromstring(z.read('doc.kml'))
    def test_point_count(self):
        r=self.xml(e.points('test','archived',[{'id':'1','lat':13,'lon':74,'x':1}],'x','unit'));self.assertEqual(len(r.findall('.//k:Placemark',NS)),1)
    def test_no_empty(self):
        with self.assertRaises(ValueError):e.points('x','y',[])
    def test_deterministic(self):
        z=[{'lat':0,'lon':0}];self.assertEqual(e.points('x','y',z),e.points('x','y',z))
    def test_escape(self):
        r=self.xml(e.points('x','y',[{'lat':0,'lon':0,'source':'<script>'}]));self.assertIn('&lt;script&gt;',r.find('.//k:Placemark/k:description',NS).text)
    def test_sar_kml(self):
        r=self.xml(e.scenes(p.checked(p.ARCH/'sar_catalogue.json')['rows']));self.assertEqual(len(r.findall('.//k:Placemark',NS)),20);self.assertGreaterEqual(len(r.findall('.//k:Polygon',NS)),20)
    def test_drift_kml(self):
        r=self.xml(e.drift_path(a.drift(13,74,1,0,0,0,0,2).to_dict('records')));self.assertEqual(len(r.findall('.//k:Point',NS)),3);self.assertIn('Hypothetical',r.find('.//k:Placemark/k:name',NS).text)
    def test_network(self):
        with tempfile.TemporaryDirectory() as t:
            f=Path(t)/'x';e.atlas(f,['a.kmz'],True);self.assertEqual(ET.parse(f).find('.//k:href',NS).text,e.BASE+'a.kmz')
if __name__=='__main__':unittest.main()
