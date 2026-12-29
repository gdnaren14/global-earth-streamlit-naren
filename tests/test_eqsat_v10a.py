import copy,json,unittest
from datetime import timedelta
from xml.etree import ElementTree as ET
from live_engine.eqsat_v10a import catalogue as c,ground as g,kml,registry
class SatelliteTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.d=c.read(c.ARCH);cls.a=cls.d['areas'][0];cls.r=next(p['rows'][0] for p in cls.d['packets'] if p['rows'])
 def test_snapshot(self):self.assertEqual(c.validate(self.d),self.d)
 def test_only_real_sources(self):self.assertEqual(set(p['source'] for p in self.d['packets']),set(c.SOURCES))
 def test_five_catalogues(self):self.assertEqual(len(c.SOURCES),5)
 def test_four_areas(self):self.assertEqual(len(self.d['areas']),4)
 def test_karnataka(self):self.assertEqual(self.a['center'],[75.77,13.32])
 def test_dateline(self):self.assertEqual(len(c.box(179.7,0)),2)
 def test_polar_bounds(self):self.assertEqual(c.box(1,89)[0][-1],90)
 def test_geom_open(self):
  with self.assertRaises(ValueError):c.geom_polygons({'type':'Polygon','coordinates':[[[0,0],[0,1],[1,1],[1,0]]]})
 def test_geo_invalid_coord(self):
  with self.assertRaises(ValueError):c.geom_polygons({'type':'Polygon','coordinates':[[[0,0],[0,91],[1,1],[0,0]]]})
 def test_url_signed(self):self.assertEqual(c.https_public('https://datapool.asf.alaska.edu/x?secret=1'),'')
 def test_url_wrong(self):self.assertEqual(c.https_public('https://example.com/file'),'')
 def test_url_valid(self):self.assertEqual(c.https_public('https://datapool.asf.alaska.edu/x'),'https://datapool.asf.alaska.edu/x')
 def test_checksum(self):
  q=json.loads(c.wrap(self.d));q['payload']['areas'][0]['label']='changed'
  with self.assertRaises(ValueError):c.unwrap(q)
 def test_checksum_roundtrip(self):self.assertEqual(c.unwrap(json.loads(c.wrap(self.d))),self.d)
 def test_duplicates(self):
  v=copy.deepcopy(self.d);v['packets'][1]=v['packets'][0]
  with self.assertRaises(ValueError):c.validate(v)
 def test_retained(self):
  def fail(*args):raise ValueError('network unavailable')
  v=c.refresh(self.d['areas'],g.now(),self.d,fail)
  self.assertTrue(all(p['status']=='retained' for p in v['packets']))
  self.assertEqual(v['packets'][0]['retrieved_utc'],self.d['packets'][0]['retrieved_utc'])
 def test_empty_on_failure(self):
  def fail(*args):raise ValueError('network unavailable')
  v=c.refresh([self.a],g.now(),None,fail)
  self.assertTrue(all(p['status']=='unavailable' and not p['rows'] for p in v['packets']))
 def test_new_region_no_old(self):
  a=copy.deepcopy(self.a);a['boxes']=c.box(0,0)
  self.assertIsNone(c.select_packet(self.d,a,'sentinel1_slc'))
 def test_relation(self):
  ev={'time_utc':'2026-01-02T00:00:00Z'}
  r={'start_utc':'2026-01-01T00:00:00Z','end_utc':'2026-01-01T00:01:00Z'}
  self.assertEqual(c.relation(r,ev),'Before event')
  self.assertEqual(c.relation(r,None),'No earthquake anchor')
  r={'start_utc':'2026-01-03T00:00:00Z','end_utc':'2026-01-03T00:01:00Z'}
  self.assertEqual(c.relation(r,ev),'After event')
 def test_pairs(self):
  base=dict(source='sentinel1_slc',path='42',direction='ASCENDING',beam='IW',polarization='VV')
  a=dict(base,id='before',start_utc='2026-01-01T00:00:00Z',end_utc='2026-01-01T00:00:00Z')
  b=dict(base,id='after',start_utc='2026-01-03T00:00:00Z',end_utc='2026-01-03T00:00:00Z')
  event={'time_utc':'2026-01-02T00:00:00Z'}
  self.assertEqual(len(c.pair_candidates([a,b],event)),1)
  b['path']='43';self.assertEqual(c.pair_candidates([a,b],event),[])
 def test_kml_scene_count(self):
  t=ET.fromstring(kml.footprints(self.d,{'sentinel1_slc'},self.a['id']))
  self.assertEqual(len(t.findall('.//'+kml.tag('TimeSpan'))),len(next(p for p in self.d['packets'] if p['source']=='sentinel1_slc' and p['region_id']==self.a['id'])['rows']))
 def test_network(self):
  root=ET.fromstring(kml.network())
  self.assertEqual(len(root.findall('.//'+kml.tag('NetworkLink'))),4)
 def test_registry(self):self.assertEqual(len(registry.REGISTRY),40)
 def test_ground_snapshot(self):
  for key in g.TTL:self.assertGreaterEqual(len(g.read(g.ARCH/(key+'.json'),key)['events']),0)
 def test_ground_staleness(self):
  d=g.read(g.ARCH/'global.json','global')
  self.assertEqual(g.freshness(d,g.parse_time(d['retrieved_utc'])+timedelta(days=1)),'Stale snapshot')
 def test_page_count(self):
  self.assertEqual(len(list((c.ROOT/'pages').glob('64[0-5]_*.py'))),6)
if __name__=='__main__':unittest.main()
