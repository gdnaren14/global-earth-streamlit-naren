import unittest,io,zipfile,xml.etree.ElementTree as ET
import pandas as pd,numpy as np
from live_engine.glo_live_v10g import science as s,network as n
from live_engine.glo_live_v10g.io import get
from live_engine.glo_live_v10g.routing import drainage,catchment,downstream
from live_engine.glo_live_v10g.export import kmz
def f(i,j,l=1):
 return {'properties':{'HYRIV_ID':i,'NEXT_DOWN':j,'LENGTH_KM':l},'geometry':{'type':'LineString','coordinates':[[85,27],[85.01,27.01]]}}
class Verify(unittest.TestCase):
 def test_graph_terminal(self):
  d=n.graph([f(1,2),f(2,0)]);a,b=n.trace(d,1);self.assertEqual(len(a),2);self.assertEqual(b,'recorded terminal')
 def test_graph_missing(self):self.assertIn('outside',n.trace(n.graph([f(1,2)]),1)[1])
 def test_graph_cycle(self):self.assertEqual(n.trace(n.graph([f(1,2),f(2,1)]),1)[1],'cycle detected')
 def test_graph_dupe(self):
  with self.assertRaises(ValueError):n.graph([f(1,2),f(1,0)])
 def test_graph_negative(self):
  with self.assertRaises(ValueError):n.graph([f(1,0,-1)])
 def test_graph_counts(self):self.assertEqual(n.counts(n.graph([f(1,2),f(2,3),f(4,0)])),dict(reaches=3,connected_links=1,terminal=1,missing_downstream=1))
 def test_license_gate(self):
  with self.assertRaises(ValueError):n.prepare(accept=False)
 def test_source_network_when_installed(self):
  a=n.network()
  if a:self.assertGreater(len(n.graph(a['features'])),1000)
  else:self.assertIsNone(a)
 def test_triangle_integral(self):
  a=s.triangle(100000,120,.37);self.assertAlmostEqual(np.trapezoid(a.discharge_m3_s,a.seconds),100000,places=6)
 def test_triangle_zero_endpoints(self):
  a=s.triangle();self.assertEqual(a.discharge_m3_s.iloc[0],0);self.assertAlmostEqual(a.discharge_m3_s.iloc[-1],0)
 def test_triangle_invalid(self):
  with self.assertRaises(ValueError):s.triangle(-1)
 def test_routing_mass(self):
  a,b=s.routed();self.assertAlmostEqual(b['input_m3'],b['final_out_m3']+b['remaining_storage_m3'],places=6)
 def test_routing_attenuation(self):
  a,b=s.routed();self.assertLess(a.out_3_m3_s.max(),a.input_m3_s.max())
 def test_routing_nonnegative(self):
  a,b=s.routed();self.assertTrue((a>=0).all().all())
 def test_manning(self):self.assertGreater(s.manning()['uniform_flow_m3_s'],0)
 def test_manning_invalid(self):
  with self.assertRaises(ValueError):s.manning(depth=-1)
 def test_synthetic_monotonic(self):self.assertLessEqual(s.synthetic_connect(1)[1].sum(),s.synthetic_connect(2)[1].sum())
 def test_synthetic_zero(self):self.assertEqual(s.synthetic_connect(0)[1].sum(),0)
 def test_drainage_acyclic(self):
  d=drainage(np.array([[1,1,1],[1,2,1],[1,1,1]]),1);self.assertLessEqual(len(downstream(d,1,1)),9)
 def test_drainage_flat(self):
  d=drainage(np.ones((10,10)),1);self.assertEqual(d['accumulation'].shape,(10,10))
 def test_dem(self):
  z,m=s.dem();self.assertEqual(z.shape,tuple(m['shape']));self.assertEqual(m['pixel_m'],90)
 def test_local_connectivity(self):
  d,z,m,dr,mask,clipped,path=s.local_connectivity();self.assertTrue(mask.any());self.assertGreater(len(path),0)
 def test_storage_bound(self):
  rows=s.storage()
  self.assertTrue(len(rows)>0);self.assertTrue((rows.lower_bound_m3<=rows.relative_storage_change_m3).all());self.assertTrue((rows.upper_bound_m3>=rows.relative_storage_change_m3).all())
 def test_storage_known(self):
  a=dict(time='2024-01-01T00:00:00Z',wse=100,wse_u=.1,area_total=1,area_tot_u=.1,quality_f=0,partial_f=0,ice_clim_f=0,calidad='buena')
  b=dict(a,time='2024-02-01T00:00:00Z',wse=101)
  r=s.storage([dict(id='test',rows=[a,b])]);self.assertAlmostEqual(r.relative_storage_change_m3.iloc[0],1e6)
 def test_storage_bad_flags(self):
  a=dict(time='2024-01-01T00:00:00Z',wse=100,wse_u=.1,area_total=1,area_tot_u=.1,quality_f=1,partial_f=0,ice_clim_f=0,calidad='buena')
  self.assertTrue(s.storage([dict(id='x',rows=[a])]).empty)
 def test_import_good(self):
  b=b'timestamp_utc,discharge_m3_s,source_id,gauge_id\n2024-01-01T00:00:00Z,3,x,y\n';self.assertEqual(len(s.imported(b,'hydrograph')),1)
 def test_import_negative(self):
  with self.assertRaises(ValueError):s.imported(b'timestamp_utc,discharge_m3_s,source_id,gauge_id\n2024-01-01T00:00:00Z,-3,x,y\n','hydrograph')
 def test_import_timezone(self):
  with self.assertRaises(ValueError):s.imported(b'timestamp_utc,discharge_m3_s,source_id,gauge_id\n2024-01-01,3,x,y\n','hydrograph')
 def test_import_duplicate(self):
  with self.assertRaises(ValueError):s.imported(b'timestamp_utc,discharge_m3_s,source_id,gauge_id\n2024-01-01T00:00:00Z,3,x,y\n2024-01-01T00:00:00Z,4,x,y\n','hydrograph')
 def test_riversp_schema(self):
  b=b'timestamp_utc,reach_id,discharge_estimate_m3_s,uncertainty_m3_s,quality,source_granule\n2024-01-01T00:00:00Z,10,3,1,good,g\n';self.assertEqual(len(s.imported(b,'riversp')),1)
 def test_gauge_schema(self):
  b=b'timestamp_utc,station_id,latitude,longitude,water_level_m,discharge_m3_s,source_id,quality\n2024-01-01T00:00:00Z,10,27,86,1,2,g,good\n';self.assertEqual(len(s.imported(b,'gauge')),1)
 def test_gauge_bad_coords(self):
  with self.assertRaises(ValueError):s.imported(b'timestamp_utc,station_id,latitude,longitude,water_level_m,discharge_m3_s,source_id,quality\n2024-01-01T00:00:00Z,10,100,86,1,2,g,good\n','gauge')
 def test_model(self):
  p=get('flood');self.assertIsNotNone(p);self.assertEqual(len({r['site'] for r in p['rows']}),4)
 def test_model_nonnegative(self):self.assertTrue(all(r['discharge_m3_s'] is None or r['discharge_m3_s']>=0 for r in get('flood')['rows']))
 def test_catalogue(self):self.assertTrue(all('RiverSP_Reach' in r['granule_id'] for r in get('riversp_catalogue')['rows']))
 def test_events(self):
  d=s.events();self.assertGreater(len(d),0);self.assertTrue(d.longitude.between(67,105).all())
 def test_associations(self):self.assertTrue((s.associations().distance_km<=50).all())
 def test_earthquakes(self):self.assertIsNotNone(get('earthquakes'))
 def test_basin_data(self):self.assertGreater(len(s.basin_shapes()),0)
 def test_kmz(self):
  z=zipfile.ZipFile(io.BytesIO(kmz()));self.assertEqual(z.namelist(),['doc.kml']);r=ET.fromstring(z.read('doc.kml'));self.assertGreater(len(r.findall('.//{http://www.opengis.net/kml/2.2}Placemark')),4)
if __name__=='__main__':unittest.main()
