import unittest,tempfile,json,io,zipfile
from pathlib import Path
import numpy as np
from live_engine.eqsat_v10d import ROOT,DATA,demo,timeseries as T,ingest as I,exporters as E,regional as R,archive as A
class NetworkTests(unittest.TestCase):
 def setUp(self):self.c,self.p,self.z,self.q=demo.network()
 def test_dates_duplicate(self):self.assertRaises(ValueError,T.dates,['2025-01-01']*2)
 def test_dates_reversed(self):self.assertRaises(ValueError,T.dates,['2025-01-02','2025-01-01'])
 def test_baseline_filter(self):
  a,m=T.design(self.c.dates,self.p,48);self.assertEqual(m.sum(),21)
 def test_duplicate_pairs(self):self.assertRaises(ValueError,T.design,self.c.dates,[self.p[0]]*2)
 def test_reverse_pair(self):self.assertRaises(ValueError,T.design,self.c.dates,[self.p[0][::-1]])
 def test_unknown_dates(self):self.assertRaises(ValueError,T.design,self.c.dates,[('2001-01-01','2001-01-02')])
 def test_connected_exact(self):
  a,m=T.invert(self.c.dates,self.p,self.z,self.q);ok=np.isfinite(a[-1]);np.testing.assert_allclose(a[:,ok],self.c.values[:,ok],atol=1e-12);self.assertGreater(m['complete_pixels'],1300)
 def test_low_coherence_mask(self):
  a,m=T.invert(self.c.dates,self.p,self.z,self.q);self.assertTrue(np.isnan(a[:,3:5,5:9]).all())
 def test_reference_zero(self):
  a,m=T.invert(self.c.dates,self.p,self.z,self.q,reference=(1,1));np.testing.assert_allclose(a[:,1,1],0,atol=1e-12)
 def test_disconnected_ref(self):
  q=self.q.copy();q[:,0,0]=0;self.assertRaises(ValueError,T.invert,self.c.dates,self.p,self.z,q)
 def test_disconnected_pixel(self):
  q=self.q.copy();q[:,:,1]=0;a,m=T.invert(self.c.dates,self.p,self.z,q);self.assertTrue(np.isnan(a[:,:,1]).all())
 def test_temporal_disconnect(self):self.assertRaises(ValueError,T.invert,self.c.dates,self.p,self.z,self.q,.4,10)
 def test_invalid_reference(self):self.assertRaises(ValueError,T.invert,self.c.dates,self.p,self.z,self.q,reference=(-1,0))
 def test_coh_bounds(self):
  q=self.q.copy();q[0,0,0]=1.1;self.assertRaises(ValueError,T.invert,self.c.dates,self.p,self.z,q)
 def test_shapes(self):self.assertRaises(ValueError,T.invert,self.c.dates,self.p,self.z,self.q[:-1])
class TimeSeriesTests(unittest.TestCase):
 def setUp(self):self.c=demo.make()
 def test_ps_constant(self):
  a=np.ones((8,3,4));d,q,m=T.candidate_metrics(a,np.zeros_like(a));self.assertTrue(m.all());np.testing.assert_allclose(d,0)
 def test_ps_negative(self):
  a=-np.ones((8,3,4));self.assertRaises(ValueError,T.candidate_metrics,a,a)
 def test_ps_missing(self):
  a=np.ones((8,3,4));p=np.zeros_like(a);p[0,0,0]=np.nan;_,_,m=T.candidate_metrics(a,p);self.assertFalse(m[0,0])
 def test_ps_incoherent(self):
  a=np.ones((8,3,4));p=np.broadcast_to(np.arange(8)[:,None,None]*np.pi/4,a.shape);_,_,m=T.candidate_metrics(a,p);self.assertFalse(m.any())
 def test_fit_exact(self):
  t=T.years(self.c.dates);r=T.series_fit(self.c.dates,.025*t+.01);self.assertAlmostEqual(r['coefficients']['velocity_m_year'],.025)
 def test_relaxation_exact(self):
  d=self.c.dates;ev=d[10];x,n=T.model(d,ev,90);r=T.series_fit(d,x@np.array([.005,.01,.02,.03]),step_date=ev,tau_days=90);self.assertAlmostEqual(r['coefficients']['log_relaxation_m'],.03)
 def test_seasonal(self):
  d=self.c.dates;x,n=T.model(d,seasonal=True);r=T.series_fit(d,x@np.array([.003,.006,.009,-.004]),seasonal=True);self.assertAlmostEqual(r['coefficients']['annual_cos_m'],-.004)
 def test_short_event_window(self):self.assertRaises(ValueError,T.model,self.c.dates,self.c.dates[1],90)
 def test_bad_tau(self):self.assertRaises(ValueError,T.model,self.c.dates,self.c.dates[10],0)
 def test_tau_without_event(self):self.assertRaises(ValueError,T.model,self.c.dates,None,90)
 def test_sigma(self):self.assertRaises(ValueError,T.series_fit,self.c.dates,np.zeros(22),np.zeros(22))
 def test_velocity_map(self):
  t=T.years(self.c.dates);a=t[:,None,None]*np.full((2,3),.027);v,se,n=T.velocity_map(self.c.dates,a);np.testing.assert_allclose(v,.027);np.testing.assert_allclose(se,0,atol=1e-12)
 def test_velocity_mask(self):
  a=self.c.values.copy();a[:-2,0,1]=np.nan;v,se,n=T.velocity_map(self.c.dates,a);self.assertTrue(np.isnan(v[0,1]));self.assertEqual(n[0,1],2)
class ImportExportTests(unittest.TestCase):
 def test_mintpy_sign_grid(self):
  c=I.mintpy(DATA/'fixtures/SYNTHETIC_MintPy_timeseries.h5');d=demo.make();np.testing.assert_allclose(c.values,d.values,atol=1e-8);np.testing.assert_allclose(c.x,d.x);np.testing.assert_allclose(c.y,d.y);self.assertIn('SYNTHETIC',c.source)
 def test_mintpy_missing(self):
  import h5py
  f=io.BytesIO()
  with h5py.File(f,'w') as h:h['date']=np.array([b'20250101',b'20250201'])
  f.seek(0);self.assertRaises(ValueError,I.mintpy,f)
 def test_mintpy_bad_units(self):
  import h5py
  f=io.BytesIO()
  with h5py.File(f,'w') as h:
   h['date']=np.array([b'20250101',b'20250201']);h['timeseries']=np.zeros((2,2,2));h.attrs['UNIT']='mm'
  f.seek(0);self.assertRaises(ValueError,I.mintpy,f)
 def test_pair_tiff(self):
  f=sorted((DATA/'fixtures').glob('*.geo.unw.tif'))[0];q=f.with_name(f.name.replace('geo.unw','geo.cc'));z,c,x,y=I.licsar_pair(f.read_bytes(),q.read_bytes(),.0555,1,255,False);self.assertEqual(z.shape,c.shape);self.assertTrue((c<=1).all());self.assertEqual(z.shape,(32,44))
 def test_pair_invalid_scale(self):
  f=sorted((DATA/'fixtures').glob('*.geo.unw.tif'))[0];q=f.with_name(f.name.replace('geo.unw','geo.cc'));self.assertRaises(ValueError,I.licsar_pair,f.read_bytes(),q.read_bytes(),.0555,1,1)
 def test_pair_invalid_sign(self):self.assertRaises(ValueError,I.licsar_pair,b'',b'',.0555,0)
 def test_npz(self):
  f=DATA/'fixtures/SYNTHETIC_PS_candidates.npz';z=I.load_npz(f,['amplitude']);self.assertEqual(z['amplitude'].shape,(22,32,44))
 def test_npz_missing(self):self.assertRaises(ValueError,I.load_npz,DATA/'fixtures/SYNTHETIC_PS_candidates.npz',['nonexistent'])
 def test_kmz(self):
  c=demo.make();v,*_=T.velocity_map(c.dates,c.values)
  with zipfile.ZipFile(io.BytesIO(E.kmz(c,v))) as z:self.assertIsNone(z.testzip());self.assertIn(b'SYNTHETIC',z.read('doc.kml'));self.assertIn('overlay.png',z.namelist())
 def test_geotiff(self):
  from rasterio.io import MemoryFile
  c=demo.make();v,*_=T.velocity_map(c.dates,c.values)
  with MemoryFile(E.geotiff(c,v)) as m,m.open() as d:self.assertEqual(d.crs.to_epsg(),4326);np.testing.assert_allclose(d.read(1),v,atol=1e-8);self.assertEqual(d.tags()['UNIT'],'m/year')
 def test_bad_grid(self):
  c=demo.make();c.x[2]=c.x[1];self.assertRaises(ValueError,I.validate,c)
 def test_kmz_wrong_shape(self):
  c=demo.make();self.assertRaises(ValueError,E.kmz,c,np.zeros((2,2)))
class RegionalArchiveTests(unittest.TestCase):
 def test_region_mean(self):
  c=demo.make();v,n,num=R.region_mean(c,[min(c.x),min(c.y),max(c.x),max(c.y)]);np.testing.assert_allclose(v,c.values.mean((1,2)));self.assertEqual(num,32*44)
 def test_region_outside(self):
  c=demo.make();self.assertRaises(ValueError,R.region_mean,c,[0,0,1,1])
 def test_levels(self):
  d=demo.make().dates;y=np.arange(len(d));r=R.paired_levels(d,y,dict(zip(d,y)));self.assertAlmostEqual(r['pearson_r'],1)
 def test_levels_constant(self):
  d=demo.make().dates;self.assertRaises(ValueError,R.paired_levels,d,np.ones(len(d)),dict(zip(d,np.arange(len(d)))))
 def test_event_counts(self):
  d=['2025-01-01','2025-02-01','2025-03-01'];rows=[{'time_utc':'2025-01-15T10:00:00Z','lat':12.,'lon':75.,'mag':3.},{'time_utc':'2025-02-01T00:00:00Z','lat':12.,'lon':75.,'mag':4.},{'time_utc':'2025-02-10T00:00:00Z','lat':19.,'lon':75.,'mag':4.}];np.testing.assert_array_equal(R.event_counts(d,rows,[74,11,76,13]),[1,1])
 def test_event_utc_required(self):
  self.assertRaises(ValueError,R.event_counts,['2025-01-01','2025-02-01'],[{'time_utc':'2025-01-02T00:00:00','lat':12.,'lon':75.,'mag':3.}],[74,11,76,13])
 def test_index(self):
  m=json.loads((DATA/'archive_manifest.json').read_text());q=A.index(ROOT,m);self.assertEqual(len(q['files']),6);self.assertTrue(all(len(x['sha256'])==64 for x in q['files']))
 def test_index_traversal(self):
  with tempfile.TemporaryDirectory() as d:
   self.assertRaises(ValueError,A.index,d,[{'file':'../outside'}])
if __name__=='__main__':unittest.main()
