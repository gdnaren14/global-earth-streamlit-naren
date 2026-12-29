import unittest,json,io,tempfile
from pathlib import Path
from zipfile import ZipFile
from xml.etree import ElementTree as ET
from unittest.mock import patch
import numpy as np
import pandas as pd
from live_engine.glacier_live_v10c import imagery,terrain,hydrology,providers,export,ARCH,GE
class Imagery(unittest.TestCase):
 @classmethod
 def setUpClass(c):
  c.a,c.m=imagery.load('optical');c.r=[imagery.optical(c.a,c.m,i) for i in range(3)];c.sa,c.sm=imagery.load('sar')
 def test_reference(self):self.assertEqual(imagery.reference()['properties']['lake_id'],'GL086925E27898N')
 def test_actual_ids(self):self.assertEqual([s['datetime'][:10] for s in self.m['scenes']],['2017-11-04','2025-10-13','2026-10-28'])
 def test_actual_grid(self):self.assertEqual(self.m['shape'],[278,321])
 def test_offset_flags(self):self.assertEqual([s['boa_offset_applied'] for s in self.m['scenes']],[False,True,True])
 def test_valid_snow_excluded(self):
  for k,r in enumerate(self.r):self.assertFalse((r['valid']&~np.isin(self.a[f'scl_{k}'],[4,5,6])).any())
 def test_index_range(self):
  for r in self.r:self.assertTrue((np.abs(r['index'][r['valid']])<=1.00001).all())
 def test_mask_invariant(self):
  for r in self.r:self.assertFalse((r['water']&~(r['valid']&r['search'])).any())
 def test_latest_candidate(self):self.assertEqual(imagery.stats(self.r[-1],self.m)['candidate_area_m2'],1636800)
 def test_change_withheld(self):self.assertLess(imagery.difference(self.r[0],self.r[-1],20)['common_valid_fraction'],.7)
 def test_same_scene_delta(self):self.assertEqual(imagery.difference(self.r[0],self.r[0],20)['delta_common_m2'],0)
 def test_isolated_patch(self):
  a=np.zeros((5,5),bool);a[0,0]=a[1,1]=a[4,4]=True;ref=np.zeros_like(a);ref[0,0]=True;self.assertEqual(imagery.choose_component(a,ref).sum(),2)
 def test_no_component(self):self.assertFalse(imagery.choose_component(np.ones((3,3),bool),np.zeros((3,3),bool)).any())
 def test_cutoff_bounds(self):
  with self.assertRaises(ValueError):imagery.optical(self.a,self.m,0,2)
 def test_sar_actual(self):self.assertEqual(len(self.sm['scenes']),2);self.assertTrue(all(s['relative_orbit']==12 for s in self.sm['scenes']))
 def test_sar_linear_db(self):
  r=imagery.sar(self.sa,self.sm);i,j=0,0;self.assertAlmostEqual(r['index'][i,j],10*np.log10(float(self.sa['vv_0'][i,j])))
 def test_sar_threshold_monotone(self):self.assertLessEqual(imagery.sar(self.sa,self.sm,0,-25,-30)['water'].sum(),imagery.sar(self.sa,self.sm,0,-17,-24)['water'].sum())
 def test_geojson(self):
  out=imagery.polygons(self.r[2],self.m,'2026-10-28');self.assertGreater(len(out['features']),0)
  from shapely.geometry import shape
  self.assertTrue(all(86.89<=shape(v['geometry']).bounds[0]<=87 for v in out['features']))
class Hydro(unittest.TestCase):
 def test_volume(self):self.assertEqual(hydrology.volume_bracket(1e6,5,25),(5e6,25e6))
 def test_volume_invalid(self):
  with self.assertRaises(ValueError):hydrology.volume_bracket(1e6,25,5)
 def test_hydrograph_balance(self):
  x=hydrology.abstract_hydrograph(1.23e6,12,.37);self.assertAlmostEqual(np.trapezoid(x.scenario_discharge_m3_s,x.hours*3600),1.23e6,places=5)
 def test_hydrograph_endpoints(self):
  x=hydrology.abstract_hydrograph(1e6,12);self.assertEqual(x.scenario_discharge_m3_s.iloc[0],0);self.assertEqual(x.scenario_discharge_m3_s.iloc[-1],0)
 def test_hydrograph_invalid(self):
  with self.assertRaises(ValueError):hydrology.abstract_hydrograph(1,0)
 def test_stage(self):
  d=hydrology.stage_csv(b'date,level_m,datum,source\n2025-01-01,10,local,unit-test\n2025-01-02,12,local,unit-test\n');self.assertEqual(d.change_from_first_m.iloc[-1],2)
 def test_stage_datum(self):
  with self.assertRaises(ValueError):hydrology.stage_csv(b'date,level_m,datum,source\n2025-01-01,10,A,fixture\n2025-01-02,12,B,fixture\n')
 def test_stage_missing(self):
  with self.assertRaises(ValueError):hydrology.stage_csv(b'date,level_m\n2025-01-01,10\n')
 def test_snow_cold(self):
  x=hydrology.snowmelt([-5],[10],20,3,1);self.assertEqual(x.swe_end_mm.iloc[0],30);self.assertEqual(x.runoff_mm.iloc[0],0)
 def test_snow_warm(self):
  x=hydrology.snowmelt([10],[5],3,5,1,1);self.assertEqual(x.melt_mm.iloc[0],3);self.assertEqual(x.runoff_m3_day.iloc[0],8000)
 def test_snow_conserve(self):
  x=hydrology.snowmelt([-1,2,5,0,-2],[12,1,10,1,1],5,3,10,.65);self.assertLess(x.balance_error_mm.abs().max(),1e-10);self.assertTrue((x.swe_end_mm>=0).all())
 def test_snow_negative(self):
  with self.assertRaises(ValueError):hydrology.snowmelt([1],[-1],0,2,1)
 def test_scenarios(self):self.assertEqual(len(hydrology.scenarios([1,2],[1,2],0,3,1,.5)),12)
class Terrain(unittest.TestCase):
 @classmethod
 def setUpClass(c):c.a,c.m,c.d,c.cell,c.mask,c.edge=terrain.default()
 def test_actual_dem(self):self.assertEqual(self.m['shape'],[185,176]);self.assertGreater(self.a['elevation'].min(),4000)
 def test_receiver_acyclic(self):
  r=self.d['receiver'];i=np.where(r>=0)[0];self.assertTrue((self.d['rank'][r[i]]<self.d['rank'][i]).all())
 def test_accumulation(self):self.assertEqual(self.mask.sum(),self.d['accumulation'][self.cell])
 def test_boundary_conservation(self):
  r=self.d['receiver'];self.assertEqual(self.d['accumulation'].ravel()[r<0].sum(),self.a['elevation'].size)
 def test_depression_fill(self):
  z=np.ones((5,5));z[2,2]=-1;d=terrain.drainage(z,1);self.assertEqual(d['filled'][2,2],1)
 def test_path(self):
  p=terrain.downstream(self.d,*self.cell);self.assertEqual(len(set(p)),len(p));h,w=self.d['shape'];r,c=p[-1];self.assertTrue(r in (0,h-1) or c in (0,w-1))
 def test_invalid_dem(self):
  with self.assertRaises(ValueError):terrain.drainage(np.full((3,3),np.nan),1)
class Provider(unittest.TestCase):
 def test_river_actual(self):
  r,_=providers.read('river');self.assertEqual(len(r['payload']),4)
  for d in r['payload']:providers.validate_daily(d,{'river_discharge':'m³/s'})
 def test_summer_actual(self):
  r,_=providers.read('summer');self.assertEqual(len(providers.daily(r['payload'])),92)
 def test_lookups(self):self.assertGreater(len(providers.catalogue_rows()),0)
 def test_invalid_provider(self):
  with self.assertRaises(ValueError):providers.assemble('river',[],'x',{})
 def test_daily_units(self):
  d={'utc_offset_seconds':0,'latitude':0,'longitude':0,'daily':{'time':['2025-01-01'],'river_discharge':[5]},'daily_units':{'river_discharge':'km'}}
  with self.assertRaises(ValueError):providers.validate_daily(d,{'river_discharge':'m³/s'})
 def test_fallback_checksum(self):
  with tempfile.TemporaryDirectory() as tmp:
   a=Path(tmp)/'archive';l=Path(tmp)/'latest';a.mkdir();l.mkdir();r,_=providers.read('summer');providers.atomic(a/'summer.json',{'record':r,'sha256':providers.digest(r)});providers.atomic(l/'summer.json',{'record':r,'sha256':'bad'})
   with patch.object(providers,'ARCH',a),patch.object(providers,'LATEST',l):self.assertEqual(providers.read('summer')[1],'archive')
 def test_failure_retains(self):
  with tempfile.TemporaryDirectory() as tmp:
   l=Path(tmp);with_archive=providers.ARCH
   with patch.object(providers,'LATEST',l),patch.object(providers,'fetch',side_effect=ValueError('fixture')): 
    s=providers.refresh();self.assertTrue(all(x['status'].startswith('retained') for x in s['products'].values()))
 def test_ge_xml(self):
  for p in GE.glob('*.kml'):ET.fromstring(p.read_bytes())
  for p in GE.glob('*.kmz'):
   with ZipFile(p) as z:self.assertIsNone(z.testzip());ET.fromstring(z.read('doc.kml'))
 def test_previous_calibration_fix(self):
  from live_engine.glacier_live_v10b import optical
  a,m=optical.load();self.assertTrue(all(x['boa_offset_applied'] for x in m['scenes']));s=optical.compare(optical.classify(a,m,0),optical.classify(a,m,1),optical.refmask(m,'optical'),20);self.assertGreater(s['valid_fraction'],.6)
if __name__=='__main__':unittest.main()
