import unittest, tempfile,json,math
from pathlib import Path
import numpy as np
from live_engine.coastal_v10r import providers as p,analysis as a
class TestR(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.at,_=p.load('atmos');cls.wa,_=p.load('wave');cls.cu,_=p.load('currents');cls.cy,_=p.load('cyclones');cls.mo,_=p.load('monsoon')
    def test_dates(self):
        for o in (self.at,self.wa):
            self.assertEqual(set(o['frames']),{'0','24','48'})
            for h in p.LEADS:
                from datetime import datetime
                self.assertEqual((datetime.fromisoformat(o['frames'][str(h)]['valid'])-datetime.fromisoformat(o['init_utc'])).total_seconds(),h*3600)
    def test_source_checksums(self):
        for o in (self.at,self.wa,self.cu,self.cy,self.mo):
            for v in o['sources'].values():self.assertRegex(v['sha256'],r'^[0-9a-f]{64}$');self.assertTrue(v['url'].startswith('https://'))
    def test_integrity(self):
        with tempfile.TemporaryDirectory() as d:
            f=Path(d)/'x.json';p.save(f,{'a':2});self.assertEqual(p.read(f),{'a':2})
            q=json.loads(f.read_text());q['payload']['a']=3;f.write_text(json.dumps(q))
            with self.assertRaises(ValueError):p.read(f)
    def test_grid(self):
        for o in (self.at,self.wa):
            self.assertTrue(np.allclose(np.diff(o['lat']),.5));self.assertTrue(np.allclose(np.diff(o['lon']),.5))
    def test_winds(self):
        for reg in p.REGIONS:
            for h in p.LEADS:
                for lev in ('10','850'):
                    y,x,f=a.vector(self.at,h,reg,lev);v=a.magnitude(f['u'],f['v'])
                    self.assertGreater(len(y)*len(x),100);self.assertTrue(np.isfinite(v).all());self.assertTrue((v>=0).all())
    def test_pressure(self):
        y,x,f=a.field(self.at,0,'Indian Ocean','mslp');self.assertTrue((f['mslp']>800).all());self.assertTrue((f['mslp']<1100).all())
    def test_wave_masks(self):
        for h in p.LEADS:
            y,x,f=a.field(self.wa,h,'Indian Ocean','hs');v=f['hs'];self.assertTrue(np.isnan(v).any());self.assertTrue((v[np.isfinite(v)]>=0).all())
    def test_wave_fields(self):
        for key in ('hs','swell','period'):
            for h in p.LEADS:
                y,x,f=a.field(self.wa,h,'Arabian Sea',key);self.assertGreater(np.isfinite(f[key]).sum(),100)
    def test_precip_interval(self):
        y,x,f=a.rain(self.at,'0–24h','Indian Ocean');_,_,g=a.rain(self.at,'24–48h','Indian Ocean');_,_,h=a.rain(self.at,'0–48h','Indian Ocean')
        m=np.isfinite(g['rain']);self.assertTrue((g['rain'][m]>=0).all());self.assertTrue(np.allclose((f['rain']+g['rain'])[m],h['rain'][m],atol=.12))
        self.assertNotIn('rain',self.at['frames']['0']['fields'])
    def test_current_grid(self):
        self.assertEqual(len(self.cu['frames']),4);self.assertTrue(np.allclose(np.diff(self.cu['lat']),4));self.assertTrue(np.allclose(np.diff(self.cu['lon']),4))
        for k,f in self.cu['frames'].items():
            u=np.array(f['u'],float);v=np.array(f['v'],float);self.assertGreater(np.isfinite(u).sum(),200);self.assertTrue(np.isnan(u).any());self.assertTrue(np.array_equal(np.isfinite(u),np.isfinite(v)))
    def test_current_snap(self):
        for k,v in self.cu['actual_provider_centers'].items():self.assertLessEqual(max(abs(float(q)-r) for q,r in zip(k.split(','),v)),.5)
    def test_direction_convention(self):
        self.assertTrue(np.allclose(a.toward_to_uv(1,0),(0,1)));self.assertTrue(np.allclose(a.toward_to_uv(2,90),(2,0)))
    def test_weighted(self):
        self.assertAlmostEqual(a.weighted(np.array([0.,60.]),np.array([[10.],[20.]])),40/3)
    def test_bilinear(self):
        y=x=np.array([0.,1.]);u=np.array([[0.,1.],[1.,2.]]);v=np.ones((2,2))
        self.assertEqual(a.bilinear(y,x,u,v,.5,.5),(1,1));u[0,0]=np.nan;self.assertIsNone(a.bilinear(y,x,u,v,.5,.5));self.assertIsNone(a.bilinear(y,x,u,v,1.,0))
    def test_advection(self):
        y=x=np.array([0.,1.]);u=np.ones((2,2));v=np.zeros((2,2));r=a.advect(y,x,u,v,.5,.5,1000)
        self.assertGreater(r[1],.5);self.assertEqual(r[0],.5);self.assertIsNone(a.advect(y,x,u,v,.5,.99,100000))
    def test_cyclone(self):
        for reg in ('Arabian Sea','Bay of Bengal'):
            d=a.tracks(self.cy,reg,2022,2100);w,e,s,n=p.REGIONS[reg];self.assertGreater(d.sid.nunique(),0);self.assertTrue(d.latitude.between(s,n).all());self.assertTrue(d.longitude.between(w,e).all());self.assertTrue(d.season.ge(2022).all())
        self.assertGreater(len(self.cy['rows']),10000)
    def test_monsoon(self):
        for se in ('Southwest (JJAS)','Northeast (OND)'):
            y,x,f=a.seasonal(self.mo,se);self.assertTrue(np.allclose(np.diff(y),2.5));self.assertTrue(np.isfinite(f['u']).all());self.assertTrue(np.isfinite(f['v']).all())
        self.assertFalse(np.allclose(a.seasonal(self.mo,'Southwest (JJAS)')[2]['u'],a.seasonal(self.mo,'Northeast (OND)')[2]['u']))
    def test_csv_mask(self):
        y=x=np.array([0,1]);d=a.frame_csv(y,x,{'v':np.array([[1,np.nan],[np.nan,3]])});self.assertEqual(len(d),2)
    def test_index_reject(self):
        with self.assertRaises(ValueError):p.ranges(b'1:0:d=2026122400:UGRD:10 m above ground:anl:\n2:100:x', 'atmos',0)
    def test_future_rejection(self):
        with self.assertRaises(ValueError):p.dated('2099-01-01')
if __name__=='__main__':unittest.main()
