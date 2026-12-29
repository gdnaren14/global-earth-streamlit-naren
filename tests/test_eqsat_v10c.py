import unittest,tempfile,json,zipfile,io
from pathlib import Path
import numpy as np
from live_engine.eqsat_v10c import DATA,interferometry as I,geodesy as G,demo,history,science,pipeline,snap
from live_engine.eqsat_v10b import exports
class InterferometryTests(unittest.TestCase):
 def test_real_rejected(self):self.assertRaises(ValueError,I.raster,np.ones((4,4)),True)
 def test_1d_rejected(self):self.assertRaises(ValueError,I.raster,np.ones(5))
 def test_oversized_rejected(self):self.assertRaises(ValueError,I.raster,np.ones((600,600)))
 def test_translate(self):
  a=I.translate(np.arange(25).reshape(5,5),(1,-2));self.assertEqual(a[1,0],2);self.assertTrue(np.isnan(a[-1,-1]))
 def test_no_overlap(self):self.assertRaises(ValueError,I.translate,np.ones((4,4)),(4,0))
 def test_fractional_shift(self):self.assertRaises(ValueError,I.translate,np.ones((4,4)),(.5,0))
 def test_registration(self):
  a=demo.prepared();r=I.integer_registration(a['reference'],a['secondary'],5);self.assertEqual((r['row_shift'],r['col_shift']),(-2,3));self.assertFalse(r['ambiguous'])
 def test_flat(self):self.assertRaises(ValueError,I.integer_registration,np.ones((20,20),complex),np.ones((20,20),complex))
 def test_shift_bound(self):
  a=demo.prepared();self.assertRaises(ValueError,I.integer_registration,a['reference'],a['secondary'],13)
 def test_coherence(self):
  a=np.ones((20,20),complex);p,c,m=I.form_interferogram(a,a*np.exp(-1j*.7));np.testing.assert_allclose(p[m],.7);np.testing.assert_allclose(c[m],1)
 def test_window(self):
  a=np.ones((8,8),complex);self.assertRaises(ValueError,I.form_interferogram,a,a,4)
 def test_invalid_pixel(self):
  a=np.ones((20,20),complex);a[7,7]=np.nan;p,c,m=I.form_interferogram(a,a);self.assertFalse(m[7,7]);self.assertTrue(np.isnan(p[7,7]))
 def test_wrap(self):np.testing.assert_allclose(I.wrap([0,np.pi,3*np.pi]),[0,-np.pi,-np.pi])
 def test_correction(self):
  a=np.full((4,4),1.);np.testing.assert_allclose(I.remove_phase(a,[('topographic',a/2,False,1)]),.5)
 def test_sign(self):
  a=np.full((4,4),1.);np.testing.assert_allclose(I.remove_phase(a,[('topographic',a/2,False,-1)]),1.5)
 def test_duplicate(self):
  a=np.ones((4,4));self.assertRaises(ValueError,I.remove_phase,a,[('orbital',a,False,1)]*2)
 def test_applied(self):
  a=np.ones((4,4));self.assertRaises(ValueError,I.remove_phase,a,[('orbital',a,True,1)])
 def test_missing(self):
  a=np.ones((4,4));b=a.copy();b[1,1]=np.nan;self.assertTrue(np.isnan(I.remove_phase(a,[('orbital',b,False,1)])[1,1]))
 def test_unwrap(self):
  p=np.indices((20,20)).sum(0)*.55;u,k,m=I.unwrap_quality(I.wrap(p),np.ones(p.shape));np.testing.assert_allclose(u-u[0,0],p,atol=1e-10);self.assertEqual(m['edge_inconsistencies'],0)
 def test_components(self):
  a=np.zeros((9,9));q=np.ones_like(a);q[:,4]=0;u,k,m=I.unwrap_quality(a,q,.5);self.assertEqual(m['components'],2);self.assertTrue((k[:,4]==0).all())
 def test_unwrap_invalid(self):self.assertRaises(ValueError,I.unwrap_quality,np.ones((3,3))*10,np.ones((3,3)))
 def test_no_valid(self):self.assertRaises(ValueError,I.unwrap_quality,np.zeros((3,3)),np.zeros((3,3)),.5)
class GeometryTests(unittest.TestCase):
 def setUp(self):
  rows,self.d,self.s,self.truth=demo.geometry();self.a=np.array([G.look_vector(*r) for r in rows])
 def test_vector_sign(self):np.testing.assert_allclose(G.look_vector(30,90),[-.5,0,-np.sqrt(.75)],atol=1e-12)
 def test_angle(self):self.assertRaises(ValueError,G.look_vector,90,0)
 def test_enu(self):np.testing.assert_allclose(list(G.invert(self.d,self.a,self.s)['estimate_m'].values()),self.truth,atol=1e-12)
 def test_two_rank(self):self.assertRaises(ValueError,G.invert,self.d[:2],self.a[:2],self.s[:2])
 def test_eu(self):np.testing.assert_allclose(list(G.invert(self.d[:2],self.a[:2],self.s[:2],'EU',self.truth[1],.01)['estimate_m'].values()),self.truth[[0,2]])
 def test_no_prior(self):self.assertRaises(ValueError,G.invert,self.d[:2],self.a[:2],self.s[:2],'EU')
 def test_north_prior_covariance(self):
  a=G.invert(self.d[:2],self.a[:2],self.s[:2],'EU',0.,0.);b=G.invert(self.d[:2],self.a[:2],self.s[:2],'EU',0.,.05);self.assertGreater(sum(b['sigma_m'].values()),sum(a['sigma_m'].values()))
 def test_rank(self):self.assertRaises(ValueError,G.invert,self.d,np.tile(self.a[0],(4,1)),self.s)
 def test_condition(self):self.assertRaises(ValueError,G.invert,self.d,self.a,self.s,max_condition=1.01)
 def test_zero_sigma(self):self.assertRaises(ValueError,G.invert,self.d,self.a,np.zeros(4))
 def test_gnss(self):
  r=G.compare_gnss(self.truth,np.eye(3)*.0001,self.d[0],self.s[0],self.a[0]);self.assertAlmostEqual(r['normalized_difference'],0);self.assertAlmostEqual(r['combined_sigma_m'],np.hypot(.01,.004))
 def test_cov_invalid(self):self.assertRaises(ValueError,G.compare_gnss,self.truth,-np.eye(3),self.d[0],.004,self.a[0])
class WorkflowTests(unittest.TestCase):
 def test_pipeline_truth(self):
  g,l,m,*_=demo.result();t=demo.prepared()['truth'];t=(t-t[10,10])*.0555/(4*np.pi);self.assertLess(np.sqrt(np.nanmean((l-t)**2)),1e-11);self.assertGreater(m['valid_fraction'],.9)
 def test_npz(self):
  f=DATA/'fixtures';g,l,m,*_=pipeline.load_prepared(f/'SYNTHETIC_PREPARED_PAIR.npz',json.loads((f/'SYNTHETIC_MANIFEST.json').read_text()));self.assertGreater(m['valid_pixels'],5000)
 def test_npz_unconfirmed(self):self.assertRaises(ValueError,pipeline.load_prepared,DATA/'fixtures/SYNTHETIC_PREPARED_PAIR.npz',{})
 def test_iono(self):
  f=DATA/'fixtures/SYNTHETIC_IONO_GUNW.h5';p='/science/LSAR/GUNW/grids/frequencyA/unwrappedInterferogram/HH/unwrappedPhase';g,_,_,m=science.ionosphere(f,p,(0,72,0,84),1);self.assertTrue(np.isnan(g.phase[:5]).all());np.testing.assert_allclose(g.phase[5:],demo.prepared()['truth'][5:]);self.assertEqual(m['screen_valid_pixels'],67*84)
 def test_iono_double(self):self.assertRaises(ValueError,science.ionosphere,'x','x',(0,2,0,2),1,1,True)
 def test_iono_sign(self):self.assertRaises(ValueError,science.ionosphere,'x','x',(0,2,0,2),0)
 def test_history(self):
  dates=[f'2026-{i:02}-01' for i in range(1,10)];r=history.fit(dates,[0,0,0,0,.03,.03,.03,.03,.03],[.01]*9,'2026-05-01');self.assertAlmostEqual(r['estimate']['step_m'],.03)
 def test_history_duplicate(self):self.assertRaises(ValueError,history.fit,['2026-01-01']*3,[1]*3,[1]*3)
 def test_history_unbalanced(self):self.assertRaises(ValueError,history.fit,['2026-01-01','2026-02-01','2026-03-01'],[1]*3,[1]*3,'2026-02-01')
 def test_queue(self):
  q=pipeline.queue_from_catalogue();self.assertTrue(all(r['status']=='REVIEW_REQUIRED' for r in q['rows']))
 def test_kmz(self):
  g,l,m,*_=demo.result()
  with zipfile.ZipFile(io.BytesIO(exports.kmz(g,l,m,80))) as z:self.assertIsNone(z.testzip());self.assertIn(b'SYNTHETIC',z.read('doc.kml'));self.assertIn('los.png',z.namelist())
 def test_graph_rejected(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'bad.xml';p.write_text('<graph/>');self.assertRaises(ValueError,snap.validate_graph,p)
 def test_graph_structure(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'graph.xml';ops=['Read','Read','TOPSAR-Split','Apply-Orbit-File','Back-Geocoding','Interferogram','TOPSAR-Deburst','TopoPhaseRemoval','Write'];p.write_text('<graph>'+''.join(f'<node id="{i}"><operator>{op}</operator></node>' for i,op in enumerate(ops))+'<parameters>${product1} ${product2} ${outputFile}</parameters></graph>');self.assertEqual(snap.validate_graph(p)['operators'],ops);a=Path(d)/'one.zip';a.touch();b=Path(d)/'two.zip';b.touch();cmd=snap.command(p,a,b,Path(d)/'out.dim');self.assertIn('-e',cmd)
if __name__=='__main__':unittest.main()
