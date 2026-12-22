import unittest,io,json,zipfile,math
from pathlib import Path
from datetime import datetime,timedelta
from xml.etree import ElementTree as ET
from unittest.mock import patch
import numpy as np
from live_engine.seismic_v10c.groundmotion import *
from live_engine.seismic_v10c.shakemap import *
from live_engine.seismic_v10c.regional import *
from live_engine.seismic_v10c.history import *
A=datetime(2025,1,1,tzinfo=UTC);B=A+timedelta(days=1)
P=ROOT/"data/seismic_v10c"
XML=b"""<shakemap_grid event_id="fixture" shakemap_version="1"><grid_specification nlon="2" nlat="1"/><grid_field index="1" name="LON" units="dd"/><grid_field index="2" name="LAT" units="dd"/><grid_field index="3" name="PGA" units="pctg"/><grid_field index="4" name="PGV" units="cms"/><grid_field index="5" name="MMI" units="intensity"/><grid_data>75 13 1 2 3 76 13 2 3 4</grid_data></shakemap_grid>"""
class TestSignal(unittest.TestCase):
 def test_axes(self):
  t,a=three_axes("time_s,east_m_s2,north_m_s2,up_m_s2\n0,3,0,0\n1,0,4,0\n2,0,0,5\n3,0,0,0\n")
  m=three_axis_metrics(t,a);self.assertEqual(m["horizontal_resultant_peak_m_s2"],4);self.assertEqual(m["three_axis_resultant_peak_m_s2"],5)
 def test_axes_simultaneous(self):
  t=np.arange(4);a=np.array([[3,4,12],[0,0,0],[0,0,0],[0,0,0]])
  self.assertEqual(three_axis_metrics(t,a)["three_axis_resultant_peak_m_s2"],13)
 def test_axes_bad(self):
  with self.assertRaises(ValueError):three_axis_metrics(np.arange(5),np.zeros((5,2)))
 def test_fft_tone(self):
  t=np.arange(1000)/100;x=2*np.sin(2*np.pi*5*t)
  f,v=spectrum(t,x);self.assertAlmostEqual(f[np.argmax(v)],5);self.assertAlmostEqual(v.max(),2,places=10)
 def test_fft_dc(self):
  f,v=spectrum(np.arange(100),np.ones(100));self.assertAlmostEqual(v.max(),0)
 def test_psd_variance(self):
  t=np.arange(1000)/100;x=2*np.sin(2*np.pi*5*t)
  f,v=psd(t,x,200);self.assertAlmostEqual(float(np.sum(v)*(f[1]-f[0])),2,places=9)
 def test_psd_segment(self):
  with self.assertRaises(ValueError):psd(np.arange(10),np.zeros(10),11)
 def test_sta_lta_quiet(self):
  t=np.arange(1000)/100;r,g=sta_lta(t,np.zeros(len(t)));self.assertEqual(g,[]);self.assertTrue(np.isnan(r[0]));self.assertEqual(r[-1],0)
 def test_sta_lta_pulse(self):
  t=np.arange(1500)/100;x=np.ones(len(t))*.001;x[700:750]=1;r,g=sta_lta(t,x,.25,3.,3.,1.5);self.assertGreater(len(g),0);self.assertGreaterEqual(g[0][0],7)
 def test_sta_lta_bad(self):
  with self.assertRaises(ValueError):sta_lta(np.arange(20),np.zeros(20),5,1)
 def test_arias_constant(self):
  t=np.linspace(0,10,1001);c,a=arias(t,np.ones(len(t))*2);self.assertAlmostEqual(a,math.pi*40/(2*G0),places=9);self.assertTrue(np.all(np.diff(c)>=0))
 def test_duration_constant(self):
  t=np.linspace(0,10,1001);r=duration(t,np.ones(len(t)));self.assertAlmostEqual(r["duration_s"],9,places=9)
 def test_duration_zero(self):
  with self.assertRaises(ValueError):duration(np.arange(10),np.zeros(10))
 def test_duration_order(self):
  with self.assertRaises(ValueError):duration(np.arange(10),np.ones(10),.95,.05)
 def test_displacement_zero(self):
  t=np.arange(1000)/100;a,v,d=baseline_displacement(t,np.zeros(len(t)));self.assertTrue(np.all(d==0))
 def test_displacement_invalid(self):
  with self.assertRaises(ValueError):baseline_displacement(np.arange(100)/100,np.zeros(100),60)
 def test_response_zero(self):
  t=np.arange(100)/100;r=response_spectrum(t,np.zeros(100),[.5,1]);self.assertTrue(all(e["psa_m_s2"]==0 for e in r))
 def test_response_undamped_step(self):
  # For constant base acceleration and zero damping, u=-a/w^2*(1-cos(wt)).
  t=np.arange(201)/100;r=response_spectrum(t,np.ones(len(t)),[1],0)[0];self.assertAlmostEqual(r["psa_m_s2"],2,places=9);self.assertAlmostEqual(r["absolute_acc_m_s2"],2,places=9)
 def test_response_pseudo(self):
  t,x=demo();r=response_spectrum(t,x,[.75])[0];self.assertAlmostEqual(r["psa_m_s2"],r["sd_m"]*(2*math.pi/.75)**2);self.assertGreater(r["sd_m"],0)
 def test_response_alias(self):
  with self.assertRaises(ValueError):response_spectrum(np.arange(10)/100,np.ones(10),[.01])
 def test_response_jitter(self):
  t=np.arange(100)/100;t[5]+=.000001
  with self.assertRaises(ValueError):response_spectrum(t,np.ones(100),[1])
class TestShake(unittest.TestCase):
 def test_grid(self):
  g=parse_grid(XML);self.assertEqual(g["rows"],2);self.assertEqual(g["fields"]["PGA"]["unit"],"pctg");np.testing.assert_array_equal(g["fields"]["PGA"]["data"],[1,2])
 def test_zip(self):
  b=io.BytesIO()
  with zipfile.ZipFile(b,"w") as z:z.writestr("grid.xml",XML)
  self.assertEqual(parse_grid(b.getvalue())["rows"],2)
 def test_size(self):
  with self.assertRaises(ValueError):parse_grid(XML.replace(b'nlon="2"',b'nlon="3"'))
 def test_units(self):
  with self.assertRaises(ValueError):parse_grid(XML.replace(b'pctg',b'unknown'))
 def test_xml(self):
  with self.assertRaises(ValueError):parse_grid(b'<!DOCTYPE root>'+XML)
 def test_missing(self):
  g=parse_grid(XML.replace(b'76 13 2 3 4',b'76 13 -999 3 4'));x,y,v,u=sample_grid(g,"PGA");self.assertEqual(len(v),1)
 def test_limit(self):
  x,y,v,u=sample_grid(parse_grid(XML),"PGA",1);self.assertEqual(len(v),1)
 def test_product_absent(self):self.assertIsNone(choose_product({"properties":{}}))
 def test_product_selection(self):
  p={"source":"us","code":"fixture","updateTime":1000,"preferredWeight":3,"contents":{"download/grid.xml.zip":{"url":"https://earthquake.usgs.gov/grid.xml.zip"}}}
  q=dict(p,preferredWeight=2);d={"id":"fixture","properties":{"products":{"shakemap":[q,p]}}}
  self.assertEqual(choose_product(d)["updated_utc"],"1970-01-01T00:00:01Z")
 def test_url_reject(self):
  with self.assertRaises(ValueError):usgs_url("https://earthquake.usgs.gov.example.com/grid")
 def test_event_id(self):
  with self.assertRaises(ValueError):event_url("../../unsafe")
 def test_no_product_mock(self):
  with patch("live_engine.seismic_v10c.shakemap.get_bytes",return_value=b'{"properties":{}}'):
   self.assertEqual(fetch_event_grid("fixture"),(None,None))
 def test_actual_grid(self):
  d=parse_grid((P/"snapshots/historical_shakemap_grid.xml.zip").read_bytes())
  self.assertEqual(d["rows"],60501);self.assertEqual(set(d["fields"]),{"PGA","PGV","MMI"})
class TestRegion(unittest.TestCase):
 def test_station_fixture(self):
  r=station_motion((P/"fixtures/stations_synthetic.csv").read_text());self.assertEqual(len(r),3)
 def test_mixed_window(self):
  s=(P/"fixtures/stations_synthetic.csv").read_text().replace("DEMO_B,13.02,75.88,SIMULATION","DEMO_B,13.02,75.88,OTHER")
  with self.assertRaises(ValueError):station_motion(s)
 def test_bad_peaks(self):
  s=(P/"fixtures/stations_synthetic.csv").read_text().replace("0.06,0.007","-0.06,0.007")
  with self.assertRaises(ValueError):station_motion(s)
 def test_association(self):
  p=phase_picks((P/"fixtures/picks_synthetic.csv").read_text());r=associate(p);self.assertEqual(len(r),1);self.assertEqual(r[0]["station_count"],3);self.assertEqual(r[0]["phase"],"P")
 def test_association_window(self):
  p=phase_picks((P/"fixtures/picks_synthetic.csv").read_text());self.assertEqual(associate(p,window_s=2),[])
 def test_association_distance(self):
  p=phase_picks((P/"fixtures/picks_synthetic.csv").read_text());self.assertEqual(associate(p,max_separation_km=1),[])
 def test_duplicate_station(self):
  p=phase_picks((P/"fixtures/picks_synthetic.csv").read_text());p=[dict(r,station_id="one") for r in p];self.assertEqual(associate(p),[])
 def test_kml(self):
  r=station_motion((P/"fixtures/stations_synthetic.csv").read_text());xml=ET.fromstring(points_kml("Synthetic",r,"pga_m_s2","m/s²","SIMULATION"));self.assertEqual(len(xml.findall(".//{http://www.opengis.net/kml/2.2}Placemark")),3)
 def test_archive_separated(self):
  db=create_db(snapshots());self.assertEqual(set(x["provider"] for x in source_list(db)),{"NCS","EMSC","GFZ"})
  d=query(db,"NCS",datetime(2026,12,22,tzinfo=UTC),datetime(2026,12,23,tzinfo=UTC));self.assertTrue(all(r["source"]=="NCS" for r in d));self.assertEqual(len(d),1)
 def test_archive_bad_provider(self):
  with self.assertRaises(ValueError):query(create_db(snapshots()),"BAD",A,B)
if __name__=="__main__":unittest.main()
