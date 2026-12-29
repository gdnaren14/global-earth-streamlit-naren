from pathlib import Path
from datetime import date
import unittest,io,json,zipfile,tempfile
from unittest.mock import patch
from xml.etree import ElementTree as ET
import numpy as np,pandas as pd
from live_engine.coastal_v10h import providers as p,analysis as a,exports as e
class Data(unittest.TestCase):
    def test_catalog(self):
        x,_=p.load('psmsl',archive_only=True);self.assertGreater(len(x['catalog']),1000);self.assertEqual(len({r['id'] for r in x['catalog']}),len(x['catalog']))
    def test_india(self):
        x,_=p.load('psmsl',archive_only=True);q=[r for r in x['catalog'] if r['india']];self.assertEqual(len(q),29);self.assertTrue(all(r['id'] in x['series'] for r in q))
    def test_mangalore(self):
        x,_=p.load('psmsl',archive_only=True);r=x['series']['1423'];self.assertEqual(r[0]['month'],'1976-05');self.assertEqual(r[-1]['month'],'2024-12');self.assertEqual(len(r),462)
    def test_rlr_missing(self):self.assertEqual(p.parse_rlr(b'2000.0417; -99999; 0;000\n'),[])
    def test_rlr_months(self):
        r=p.parse_rlr(b'2000.0417;7001;0;000\n2000.9583;7002;1;001\n');self.assertEqual([x['month'] for x in r],['2000-01','2000-12']);self.assertEqual(r[1]['flag'],'001')
    def test_rlr_duplicate(self):
        with self.assertRaises(ValueError):p.parse_rlr(b'2000.0417;7001;0;000\n2000.0417;7002;0;000\n')
    def test_station_observations(self):
        for k in p.STATIONS:
            o,_=p.load('tide_'+k,archive_only=True);self.assertEqual(o['station']['id'],k);self.assertEqual(len(o['obs']),720);self.assertEqual(len(o['pred']),1440);self.assertEqual(o['last_obs'],'2026-12-24T23:54:00Z')
    def test_noaa_matched(self):
        for k in p.STATIONS:self.assertEqual(len(a.matched(p.load('tide_'+k,archive_only=True)[0])),720)
    def test_historical(self):
        o,_=p.load('historical',archive_only=True);self.assertEqual(len(a.matched(o)),192);self.assertAlmostEqual(a.stats(a.matched(o))['max_residual_m'],2.79)
    def test_noaa_url(self):
        u=p.noaa_url('9414290','predictions',date(2025,1,1),date(2025,1,2));self.assertIn('datum=MSL',u);self.assertIn('time_zone=gmt',u);self.assertIn('interval=6',u)
    def noaa(self,t='2025-01-01 01:06',code='9414290',v='1.0'):
        return json.dumps({'metadata':{'id':code,'name':'Fixture','lat':'1','lon':'2'},'data':[{'t':t,'v':v,'q':'p','f':'2,0,0,0'}]}).encode()
    def test_noaa_quality(self):
        r,m=p.parse_noaa(self.noaa(),'9414290','water_level',date(2025,1,1),date(2025,1,1));self.assertEqual(r[0]['quality'],'preliminary');self.assertEqual(r[0]['flags'],'2,0,0,0')
    def test_refresh_uses_current_utc_date(self):
        from datetime import datetime,timezone
        with patch.object(p,'utcnow',return_value=datetime(2025,2,3,12,tzinfo=timezone.utc)),patch.object(p,'download',return_value=b'fixture'),patch.object(p,'noaa_bundle',return_value={'obs':[{'time':'a'}]*240,'pred':[{'time':'a'}]}) as bundle:
            p.fetch_station('9414290');self.assertEqual(bundle.call_args.args[3],date(2025,2,1));self.assertEqual(bundle.call_args.args[4],date(2025,2,3))
    def test_noaa_wrong_station(self):
        with self.assertRaises(ValueError):p.parse_noaa(self.noaa(code='wrong'),'9414290','water_level',date(2025,1,1),date(2025,1,1))
    def test_noaa_wrong_time(self):
        with self.assertRaises(ValueError):p.parse_noaa(self.noaa(t='2025-01-01 01:07'),'9414290','water_level',date(2025,1,1),date(2025,1,1))
    def test_noaa_nan(self):
        with self.assertRaises(ValueError):p.parse_noaa(self.noaa(v='nan'),'9414290','water_level',date(2025,1,1),date(2025,1,1))
    def test_noaa_duplicate(self):
        x=json.loads(self.noaa());x['data']*=2
        with self.assertRaises(ValueError):p.parse_noaa(json.dumps(x).encode(),'9414290','water_level',date(2025,1,1),date(2025,1,1))
    def test_noaa_provider_error(self):
        with self.assertRaises(ValueError):p.parse_noaa(b'{"error":{"message":"No data"}}','9414290','water_level',date(2025,1,1),date(2025,1,1))
    def test_sla(self):
        o,_=p.load('altimetry',archive_only=True);self.assertEqual(len(o['rows']),11419);self.assertEqual(set(r['grid'] for r in o['rows']),{'global','regional'})
    def test_checksum(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(p,'DATA',Path(tmp)):
            p.save('altimetry',{'rows':[]},p.DATA/'archive');f=p.DATA/'archive/altimetry.json';x=json.loads(f.read_text());x['payload']='{}';f.write_text(json.dumps(x))
            with self.assertRaises(ValueError):p.load('altimetry')
    def test_rollback(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(p,'DATA',Path(tmp)),patch.object(p,'jobs',return_value={'altimetry':lambda:{'last_time':'2020'}}):
            p.save('altimetry',{'last_time':'2021'},p.DATA/'archive');s=p.refresh();self.assertIn('failed',s['altimetry']['state']);self.assertEqual(p.load('altimetry')[0]['last_time'],'2021')
    def test_refresh_success(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(p,'DATA',Path(tmp)),patch.object(p,'jobs',return_value={'altimetry':lambda:{'last_time':'2022'}}):
            p.save('altimetry',{'last_time':'2021'},p.DATA/'archive');self.assertEqual(p.refresh()['altimetry']['state'],'success');self.assertEqual(p.load('altimetry')[1],'latest')
    def test_refresh_partial(self):
        def bad():raise OSError('offline')
        with tempfile.TemporaryDirectory() as tmp,patch.object(p,'DATA',Path(tmp)),patch.object(p,'jobs',return_value={'altimetry':bad,'tide_9414290':lambda:{'last_obs':'2022'}}):
            p.save('altimetry',{'last_time':'2021'},p.DATA/'archive');s=p.refresh();self.assertIn('failed',s['altimetry']['state']);self.assertEqual(s['tide_9414290']['state'],'success');self.assertEqual(p.load('altimetry')[1],'archive')
class Analysis(unittest.TestCase):
    def setUp(self):
        self.obj={'obs':[dict(time='2025-01-01T00:00:00Z',value_m=1.,quality='preliminary',flags='1,0,0,0'),dict(time='2025-01-01T00:06:00Z',value_m=3.,quality='preliminary',flags='0,1,0,0')],'pred':[dict(time='2025-01-01T00:00:00Z',value_m=.5),dict(time='2025-01-01T00:06:00Z',value_m=1.)]}
    def test_residual(self):
        q=a.matched(self.obj);self.assertEqual(len(q),1);self.assertAlmostEqual(q.residual_m.iloc[0],.5)
    def test_flag_toggle(self):self.assertEqual(len(a.matched(self.obj,False)),2)
    def test_no_imputation(self):
        self.obj['pred']=self.obj['pred'][1:];self.assertTrue(a.matched(self.obj).empty)
    def test_stats(self):
        s=a.stats(pd.DataFrame({'residual_m':[-1,2]}));self.assertEqual(s['bias_m'],.5);self.assertEqual(s['mae_m'],1.5);self.assertAlmostEqual(s['rmse_m'],np.sqrt(2.5))
    def test_extreme(self):
        q=pd.DataFrame(dict(observed_m=[1,2,3],time=['a','b','c']));s=a.extremes(q,2);self.assertEqual(s['above_samples'],1);self.assertEqual(s['peak_utc'],'c')
    def test_annual_complete(self):
        r=[dict(month=f'2020-{m:02}',rlr_mm=m,flag='000') for m in range(1,13)];q=a.annual_rlr(r);self.assertEqual(q.annual_mm.iloc[0],6.5)
    def test_annual_incomplete(self):
        r=[dict(month=f'2020-{m:02}',rlr_mm=m,flag='000') for m in range(1,12)];self.assertTrue(a.annual_rlr(r).empty)
    def test_annual_flagged(self):
        r=[dict(month=f'2020-{m:02}',rlr_mm=m,flag='001' if m==1 else '000') for m in range(1,13)];self.assertTrue(a.annual_rlr(r).empty)
    def test_ols(self):
        d=pd.DataFrame(dict(year=np.arange(2000,2012),annual_mm=2*np.arange(12)+7000));self.assertAlmostEqual(a.trend(d)['rate_mm_year'],2)
    def test_short_trend(self):self.assertIsNone(a.trend(pd.DataFrame(dict(year=[2000,2001],annual_mm=[1,2]))))
    def test_mangalore_trend(self):
        r=a.annual_rlr(p.load('psmsl',archive_only=True)[0]['series']['1423']);self.assertEqual(len(r),30);self.assertAlmostEqual(a.trend(r)['rate_mm_year'],2.4936931071532733)
    def test_pressure_reference(self):self.assertAlmostEqual(a.pressure_response(1013.25),0)
    def test_pressure_low(self):self.assertGreater(a.pressure_response(990),0)
    def test_pressure_high(self):self.assertLess(a.pressure_response(1030),0)
    def test_pressure_bad(self):
        with self.assertRaises(ValueError):a.pressure_response(2)
    def test_connectivity_barrier(self):
        z=np.array([[0,2,0],[0,2,0.]]);s=np.array([[1,0,0],[1,0,0]],bool);w,d=a.connected_inundation(z,s,1);self.assertEqual(w.sum(),2);self.assertTrue(np.isnan(d[:,2]).all())
    def test_connectivity_diagonal_not_connected(self):
        z=np.array([[0,2],[2,0.]]);s=np.array([[1,0],[0,0]],bool);self.assertEqual(a.connected_inundation(z,s,1)[0].sum(),1)
    def test_connectivity_missing(self):
        z=np.array([[0,np.nan,0.]]);s=np.array([[1,0,0]],bool);self.assertEqual(a.connected_inundation(z,s,1)[0].sum(),1)
    def test_connectivity_above_seed(self):
        z=np.array([[1,0.]]);s=np.array([[1,0]],bool);self.assertFalse(a.connected_inundation(z,s,.5)[0].any())
    def test_demo_deterministic(self):
        z,s=a.demo_grid();self.assertEqual(z.shape,(65,100));self.assertTrue(s[:,0].all());self.assertGreater(a.connected_inundation(z,s,1)[0].sum(),0)
    def test_dem(self):
        z,s=a.parse_dem((p.DATA/'dem_template.csv').read_bytes());self.assertEqual(z.shape,(2,2));self.assertEqual(s.sum(),2)
    def test_dem_duplicate(self):
        with self.assertRaises(ValueError):a.parse_dem(b'row,col,elevation_m,sea_seed\n0,0,0,1\n0,0,1,0\n')
    def test_dem_seed_required(self):
        with self.assertRaises(ValueError):a.parse_dem(b'row,col,elevation_m,sea_seed\n0,0,0,0\n')
    def forecast(self,station='9414290',datum='NOAA station-local MSL',issue='2024-12-31T23:00:00Z'):
        return f'station_id,datum,valid_utc,issue_utc,forecast_m\n{station},{datum},2025-01-01T00:00:00Z,{issue},0.7\n'.encode()
    def test_forecast_match(self):
        d=a.import_forecast(self.forecast(),'9414290','NOAA station-local MSL');q=a.compare_forecast(self.obj,d);self.assertAlmostEqual(q.residual_m.iloc[0],.3);self.assertEqual(q.lead_h.iloc[0],1)
    def test_forecast_bad_datum(self):
        with self.assertRaises(ValueError):a.import_forecast(self.forecast(datum='MLLW'),'9414290','NOAA station-local MSL')
    def test_forecast_bad_station(self):
        with self.assertRaises(ValueError):a.import_forecast(self.forecast(station='1234567'),'9414290','NOAA station-local MSL')
    def test_forecast_future_issue(self):
        with self.assertRaises(ValueError):a.import_forecast(self.forecast(issue='2025-01-01T01:00:00Z'),'9414290','NOAA station-local MSL')
    def test_local(self):
        d=a.import_local(b'time_utc,observed_m,predicted_m,datum,source\n2025-01-01T00:00:00Z,1,0.5,local,fixture\n');self.assertEqual(d.residual_m.iloc[0],.5)
    def test_local_datum(self):
        with self.assertRaises(ValueError):a.import_local(b'time_utc,observed_m,predicted_m,datum,source\n2025-01-01T00:00:00Z,1,0.5,local,fixture\n2025-01-01T00:06:00Z,1,0.5,other,fixture\n')
    def test_kmz_timestamp(self):
        b=e.kmz('test','fixture',[dict(lat=1,lon=2,name='A',time='2025-01-01T00:00:00Z',v=1.)],'v','m')
        with zipfile.ZipFile(io.BytesIO(b)) as z:
            self.assertIsNone(z.testzip());r=ET.fromstring(z.read('doc.kml'));self.assertEqual(r.find('.//{'+e.K+'}coordinates').text,'2.0,1.0,0');self.assertIsNotNone(r.find('.//{'+e.K+'}TimeStamp'))
    def test_kmz_no_month_midpoint(self):
        b=e.kmz('test','historical RLR',[dict(lat=1,lon=2,month='2024-12',rlr_mm=7000)],'rlr_mm','mm')
        with zipfile.ZipFile(io.BytesIO(b)) as z:self.assertIsNone(ET.fromstring(z.read('doc.kml')).find('.//{'+e.K+'}TimeStamp'))
if __name__=='__main__':unittest.main()
