import unittest, tempfile, json, copy, io
from pathlib import Path
from datetime import datetime,timezone,timedelta
import numpy as np
from live_engine.eqsat_v10e import DATA,catalog as C,queue as Q,downloads as D,frames as F,science as S,kml as K
T='2026-12-01T00:00:00Z';U='2026-12-20T00:00:00Z'
BOX=[75,12,77,14]
REG={'id':'test','label':'Test','box':BOX}
POLY=[[[[75,12],[77,12],[77,14],[75,14],[75,12]]]]
URL='https://datapool.asf.alaska.edu/SLC/SA/test.zip'
def row(i='a',start=T,end=T,product='SLC',source='sentinel1_slc',url=URL):
 return {'id':i,'source':source,'start_utc':start,'end_utc':end,'product':product,'path':'12','direction':'ASCENDING','beam':'IW','polarization':'VV','url':url,'polygons':copy.deepcopy(POLY),'collection':'fixture'}
def feature():
 return {'type':'Feature','geometry':{'type':'MultiPolygon','coordinates':POLY},'properties':{'platform':'Sentinel-1A','processingLevel':'SLC','fileID':'test','startTime':T,'stopTime':U,'pathNumber':12,'beamModeType':'IW','polarization':'VV','flightDirection':'ASCENDING','url':URL}}
def packet(rows=None):
 return {'region_id':'test','source':'sentinel1_slc','query_box':BOX,'query_start_utc':T,'query_end_utc':U,'checked_utc':U,'retrieved_utc':U,'status':'fetched','raw_sha256':'a'*64,'limited':False,'rows':rows if rows is not None else [row()]}
def snapshot(rows=None):
 return {'schema':'eqsat-v1.0e','checked_utc':U,'regions':[REG],'packets':[packet(rows)],'events':{'status':'fetched','retrieved_utc':U,'rows':[]},'editions':{'status':'fetched','retrieved_utc':U,'rows':[]}}
class Catalogue(unittest.TestCase):
 def test_box(self):self.assertEqual(C.bbox(BOX),[75.,12.,77.,14.])
 def test_bad_box(self):self.assertRaises(ValueError,C.bbox,[179,0,-179,1])
 def test_large_box(self):self.assertRaises(ValueError,C.bbox,[-180,-90,180,90])
 def test_naive_time(self):self.assertRaises(ValueError,C.date,'2025-01-01')
 def test_credential_url(self):self.assertEqual(C.clean_url(URL+'?token=test'),'')
 def test_unknown_host(self):self.assertEqual(C.clean_url('https://example.org/test.zip'),'')
 def test_good_url(self):self.assertEqual(C.clean_url(URL),URL)
 def test_geometry_ring(self):self.assertRaises(ValueError,C.polygons,{'type':'Polygon','coordinates':[[[75,12],[76,12],[76,14],[77,12]]]})
 def test_normalize(self):self.assertEqual(C.normalize('sentinel1_slc',feature())['path'],'12')
 def test_collection_mismatch(self):
  f=feature();f['properties']['processingLevel']='GUNW';self.assertRaises(ValueError,C.normalize,'nisar_gunw',f)
 def test_query(self):
  def get(u,p):
   self.assertEqual(u,C.ASF);self.assertEqual(p['maxResults'],1);return {'type':'FeatureCollection','features':[feature()]},'a'*64
  q=C.query('sentinel1_slc',REG,T,U,1,get);self.assertEqual(len(q['rows']),1);self.assertTrue(q['limited'])
 def test_query_max(self):self.assertRaises(ValueError,C.query,'sentinel1_slc',REG,T,U,51)
 def test_query_zero(self):
  q=C.query('sentinel1_slc',REG,T,U,getter=lambda *_:({'type':'FeatureCollection','features':[]},'a'*64));self.assertEqual(q['status'],'fetched');self.assertEqual(q['rows'],[])
 def test_snapshot_checksum(self):
  with tempfile.TemporaryDirectory() as p:
   f=Path(p)/'x';C.save(snapshot(),f);self.assertEqual(C.load(f)['schema'],'eqsat-v1.0e');q=json.loads(f.read_text());q['sha256']='bad';f.write_text(json.dumps(q));self.assertRaises(ValueError,C.load,f)
 def test_wrong_region_box(self):
  d=snapshot();d['packets'][0]['query_box']=[0,0,1,1];self.assertRaises(ValueError,C.validate,d)
 def test_retention(self):
  def fail(*a):raise ConnectionError()
  d=C.refresh(C.date(U),snapshot(),[REG],['sentinel1_slc'],queryer=fail,events_getter=lambda _:snapshot()['events'],editions_getter=lambda:snapshot()['editions'])
  p=d['packets'][0];self.assertEqual(p['status'],'retained');self.assertEqual(p['retrieved_utc'],U);self.assertEqual(p['query_start_utc'],T)
 def test_unavailable(self):
  def fail(*a):raise ConnectionError()
  d=C.refresh(C.date(U),regions=[REG],sources=['sentinel1_slc'],queryer=fail,events_getter=lambda _:snapshot()['events'],editions_getter=lambda:snapshot()['editions'])
  self.assertEqual(d['packets'][0]['status'],'unavailable')
 def test_live_archive_integrity(self):
  d=C.load(DATA/'archive/catalogue.json');self.assertEqual(len(d['packets']),28);self.assertGreater(sum(len(p['rows']) for p in d['packets']),0)
 def test_cmr(self):
  def get(u,p):return {'feed':{'entry':[{'short_name':'NISAR_L2_GUNW_V1','dataset_id':'test','version_id':'1','cloud_hosted':True}]}},'b'*64
  self.assertTrue(C.collection_editions(get)['rows'])
 def test_event_dateline(self):self.assertIsNone(C.event_region({'lon':179.8,'lat':0,'id':'x','place':'x'}))
class Queue(unittest.TestCase):
 def test_matching(self):
  a=row('a');b=row('b',U,U);q=Q.matches([a,b],REG);self.assertEqual(len(q),1);self.assertEqual(q[0]['product_ids'],['a','b'])
 def test_path_mismatch(self):
  b=row('b',U,U);b['path']='13';self.assertEqual(Q.matches([row(),b],REG),[])
 def test_temporal(self):self.assertEqual(Q.matches([row(),row('b',U,U)],REG,max_days=3),[])
 def test_event_bracket(self):
  r={**REG,'event':{'id':'evt','lon':76,'lat':13,'time_utc':'2026-12-10T00:00:00Z'}}
  self.assertEqual(len(Q.matches([row(),row('b',U,U)],r)),1)
  r['event']['time_utc']='2026-12-25T00:00:00Z';self.assertFalse(Q.matches([row(),row('b',U,U)],r))
 def test_event_coverage(self):
  r={**REG,'event':{'id':'evt','lon':74,'lat':13,'time_utc':'2026-12-10T00:00:00Z'}};self.assertFalse(Q.matches([row(),row('b',U,U)],r))
 def test_no_overlap(self):
  b=row('b',U,U);b['polygons']=[[[[77,12],[78,12],[78,14],[77,14],[77,12]]]];self.assertFalse(Q.matches([row(),b],REG))
 def test_gunw(self):
  a=row('a',T,U,'GUNW','nisar_gunw');self.assertEqual(Q.matches([a],REG)[0]['kind'],'GUNW_PRODUCT')
 def test_event_archive(self):
  d=snapshot();d['events']['rows']=[{'id':'x','time_utc':T}];self.assertEqual(Q.event_archive(d,{'rows':[]})['events'][0]['candidate_jobs'],0)
 def test_licsar_user(self):
  d={'type':'FeatureCollection','features':[{'properties':{'frame_id':'001A_12345_123456'},'geometry':{'type':'MultiPolygon','coordinates':POLY}}]};self.assertEqual(Q.frame_select(d,BOX,'test')[0]['roi_coverage_proxy'],1.)
 def test_bad_frame_id(self):
  d={'type':'FeatureCollection','features':[{'properties':{'frame_id':'wrong'},'geometry':{'type':'MultiPolygon','coordinates':POLY}}]};self.assertRaises(ValueError,Q.frame_select,d,BOX,'test')
 def test_portal_parser(self):
  s=[[[{'lng':[75,77,77,75,75],'lat':[12,12,14,14,12]}]]]
  calls=[{'method':'addPolygons','args':[s,None,g,{},[],None,[f'001{a}_12345_123456 Products: 2']]} for g,a in [('Ascending','A'),('Descending','D')]]
  raw=('<script type="application/json">'+json.dumps({'x':{'calls':calls}})+'</script>').encode()
  q=F.parse(raw,[REG]);self.assertEqual(len(q['rows']),2)
 def test_portal_schema_fail(self):self.assertRaises(ValueError,F.parse,b'<html></html>',[REG])
class Download(unittest.TestCase):
 class Response:
  def __init__(self,content,typ='application/zip',length=None):self.data=content;self.headers={'Content-Type':typ,'Content-Length':str(len(content) if length is None else length)}
  def __enter__(self):return self
  def __exit__(self,*a):pass
  def raise_for_status(self):pass
  def iter_content(self,*a):yield self.data
 class Session:
  def __init__(self,response):self.response=response
  def get(self,*a,**kw):return self.response
 def test_plan(self):self.assertEqual(D.plan(snapshot(),['a'])[0]['filename'],'test.zip')
 def test_plan_missing(self):self.assertRaises(ValueError,D.plan,snapshot(),['missing'])
 def test_plan_duplicate(self):self.assertRaises(ValueError,D.plan,snapshot(),['a','a'])
 def test_approval(self):self.assertRaises(ValueError,D.execute,[],'.',100,False)
 def test_transfer(self):
  with tempfile.TemporaryDirectory() as p:
   r=D.plan(snapshot(),['a']);data=b'PK\x03\x04hello';m=D.execute(r,p,100,True,self.Session(self.Response(data)));self.assertEqual(Path(p,'test.zip').read_bytes(),data);self.assertEqual(m[0]['sha256'],C.sha(data))
 def test_size(self):
  with tempfile.TemporaryDirectory() as p:
   self.assertRaises(ValueError,D.execute,D.plan(snapshot(),['a']),p,2,True,self.Session(self.Response(b'PK\x03\x04hello')));self.assertEqual(list(Path(p).iterdir()),[])
 def test_bad_magic(self):
  with tempfile.TemporaryDirectory() as p:
   self.assertRaises(ValueError,D.execute,D.plan(snapshot(),['a']),p,100,True,self.Session(self.Response(b'bad data')));self.assertEqual(list(Path(p).iterdir()),[])
 def test_html_rejected(self):
  with tempfile.TemporaryDirectory() as p:
   self.assertRaises(ValueError,D.execute,D.plan(snapshot(),['a']),p,100,True,self.Session(self.Response(b'<html>login','text/html')))
 def test_truncated(self):
  with tempfile.TemporaryDirectory() as p:
   self.assertRaises(ValueError,D.execute,D.plan(snapshot(),['a']),p,100,True,self.Session(self.Response(b'PK\x03\x04hello',length=20)))
class Science(unittest.TestCase):
 def test_look(self):np.testing.assert_allclose(np.linalg.norm(S.look(35,90)),1)
 def test_bad_look(self):self.assertRaises(ValueError,S.look,0,90)
 def test_exact_fusion(self):
  x=[.01,.02,.03];A=np.array([S.look(35,80),S.look(40,280)]);r=S.fuse(x,np.eye(3)*1e-4,A@x,A,[.005,.005]);np.testing.assert_allclose(list(r['enu_m'].values()),x)
 def test_covariance_reduction(self):
  A=np.array([S.look(35,80)]);q=S.fuse([0,0,0],np.eye(3),[0],A,[.1]);self.assertTrue(np.all(np.diag(q['covariance_m2'])<=1))
 def test_bad_cov(self):
  self.assertRaises(ValueError,S.fuse,[0]*3,np.zeros((3,3)),[0],[S.look(35,90)],[1])
 def test_screen(self):
  t,a,e=S.demo();d,s,m,q=S.screen(t,a,e);self.assertEqual(q['review_pixels'],100);self.assertEqual(q['valid_pixels'],1200)
 def test_screen_missing(self):
  t,a,e=S.demo();a[:,0,0]=np.nan;d,s,m,q=S.screen(t,a,e);self.assertFalse(m[0,0]);self.assertTrue(np.isnan(d[0,0]))
 def test_screen_window(self):
  t,a,e=S.demo();self.assertRaises(ValueError,S.screen,t,a,t[1])
 def test_kml(self):
  import xml.etree.ElementTree as ET
  r=ET.fromstring(K.footprints(snapshot()));self.assertTrue(r.tag.endswith('kml'));self.assertIn(b'Metadata only',K.footprints(snapshot()))
 def test_network(self):self.assertIn(b'licsar_frame_footprints.kml',K.network())
if __name__=='__main__':unittest.main()
