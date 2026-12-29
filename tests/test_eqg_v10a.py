import json,unittest,tempfile,zipfile
from pathlib import Path
from datetime import datetime,timedelta,timezone
from xml.etree import ElementTree as ET
from io import BytesIO
from live_engine.eqg_v10a import events as e,glaciers as g,kml
AT=datetime(2026,12,25,5,tzinfo=timezone.utc)
class TestEqg(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.data={k:e.read(e.ARCH/(k+'.json'),k) for k in e.TTL};cls.d,cls.m=g.load()
 def test_usgs_real(self):self.assertGreater(len(self.data['global']['events']),1000);self.assertTrue(all(r['source']=='USGS' for r in self.data['global']['events']))
 def test_peru(self):
  a=e.filter_events(self.data['global'],'Peru',168,at=AT);self.assertTrue(any('Peru' in r['place'] for r in a));self.assertTrue(all(-20<=r['lat']<=2 and -84<=r['lon']<=-67 for r in a))
 def test_local_ncs(self):
  a=e.filter_events(self.data['ncs'],'Chikkamagaluru',720,at=AT);self.assertTrue(any(r['mag']==4 and 'Dakshina Kannada' in r['place'] for r in a));self.assertTrue(all(r['distance_km']<=200 for r in a))
 def test_local_radius(self):self.assertEqual(e.filter_events(self.data['ncs'],'Chikkamagaluru',720,radius=25,at=AT),[])
 def test_empty_local_not_error(self):self.assertEqual(self.data['local_usgs']['events'],[])
 def test_stale_window(self):self.assertEqual(e.filter_events(self.data['global'],'Global',24,at=AT+timedelta(days=20)),[])
 def test_freshness(self):self.assertEqual(e.freshness(self.data['global'],AT+timedelta(days=1)),'Stale snapshot')
 def test_distance(self):self.assertAlmostEqual(e.distance(0,0,0,1),111.195,places=2)
 def test_usgs_nonquake_excluded(self):
  raw=dict(type='FeatureCollection',metadata={'generated':1798174508000,'count':1},features=[{'properties':{'type':'quarry blast'}}])
  self.assertEqual(e.parse_usgs(json.dumps(raw))[2],1)
 def test_ncs_schema_fail(self):
  with self.assertRaises(ValueError):e.parse_ncs(b'<html>changed</html>')
 def test_checksum(self):
  with tempfile.TemporaryDirectory() as td:
   p=Path(td)/'q.json';e.save('global',self.data['global'],p);self.assertEqual(e.read(p,'global'),self.data['global'])
   d=json.loads(p.read_text());d['payload']['events']=[];p.write_text(json.dumps(d))
   with self.assertRaises(ValueError):e.read(p,'global')
 def test_ttl_failure_retains(self):
  clock=[0];calls=[]
  def fetch(k):
   calls.append(k)
   if len(calls)==1:return self.data[k]
   raise TimeoutError('test')
  s=e.Store(fetch,lambda k:(self.data[k],'archive'),lambda:clock[0]);s.get('global');s.get('global');self.assertEqual(len(calls),1)
  clock[0]=60;obj,mode,err=s.get('global');self.assertEqual(obj,self.data['global']);self.assertIsNotNone(err);self.assertEqual(len(calls),2)
 def test_offline_never_fetch(self):
  def fail(k):self.fail('network attempted')
  s=e.Store(fail,lambda k:(self.data[k],'archive'));self.assertEqual(s.get('global',False)[1],'archive')
 def test_rgi_complete(self):self.assertEqual(len(self.d),131762);self.assertTrue(self.d.rgi_id.is_unique);self.assertEqual(self.d.groupby('o1region').size().to_dict(),{'13':75613,'14':37562,'15':18587})
 def test_positive_area(self):self.assertTrue((self.d.area_km2>0).all());self.assertGreater(len(self.d[self.d.area_km2<.1]),50000)
 def test_india(self):self.assertEqual(len(g.select(self.d,'India')),16596);self.assertEqual(len(g.select(self.d,'India',province='Ladakh')),7729)
 def test_pok(self):self.assertEqual(len(g.select(self.d,list(g.SPECIAL)[0])),8855)
 def test_cok(self):self.assertEqual(len(g.select(self.d,list(g.SPECIAL)[1])),3490)
 def test_tibet(self):self.assertEqual(len(g.select(self.d,'Tibet (Xizang)')),27045)
 def test_bangladesh(self):self.assertEqual(len(g.select(self.d,'Bangladesh')),0)
 def test_burma(self):self.assertEqual(len(g.select(self.d,'Myanmar (Burma)')),139)
 def test_named_search(self):self.assertGreater(len(g.select(self.d,search='Siachen')),0);self.assertEqual(len(g.select(self.d,search='[not-regex')),0)
 def test_all_unnamed_retained(self):self.assertGreater((self.d.glac_name=='').sum(),100000)
 def test_sizes(self):self.assertEqual(g.summary(self.d,'area_band').glaciers.sum(),len(self.d))
 def test_glacier_kml(self):
  data=kml.glacier_kmz(self.d.iloc[:20],'Test')
  with zipfile.ZipFile(BytesIO(data)) as z:
   r=ET.fromstring(z.read('doc.kml'));self.assertEqual(len(r.findall('.//'+kml.t('Placemark'))),20)
 def test_quake_kml(self):
  r=ET.fromstring(kml.quake_kml([(self.data['ncs'],'archive')],'Chikkamagaluru',720,AT));self.assertGreater(len(r.findall('.//'+kml.t('TimeStamp'))),0)
if __name__=='__main__':unittest.main()
