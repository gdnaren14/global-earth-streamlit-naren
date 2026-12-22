import unittest, math
from datetime import datetime,timedelta
from unittest.mock import patch
from types import SimpleNamespace
from xml.etree import ElementTree as ET
import numpy as np
from live_engine.seismic_v10a.core import UTC,iso
from live_engine.seismic_v10b.catalogues import *
from live_engine.seismic_v10b.motion import *
from live_engine.seismic_v10b.response import *
from live_engine.seismic_v10b.exports import station_kml
from scripts.update_seismic_v10b import retrieve

HEADER="#EventID|Time|Latitude|Longitude|Depth/km|Author|Catalog|Contributor|ContributorID|MagType|Magnitude|MagAuthor|EventLocationName"
ROW="fixture|2025-01-01T00:00:00|13.1|75.85|5|T|TEST|TEST|fixture|ml|2.5|T|Synthetic fixture"
NCS_HEADER="<tr>"+"".join("<th>"+x+"</th>" for x in ["Origin Time","Lat","Long","Depth","Magnitude","Region","Location","Details"])+"</tr>"
NCS_ROW="<tr><td>2025-01-01 05:30:00 IST</td><td>13.1</td><td>75.85</td><td>5</td><td>2.5</td><td>Synthetic fixture</td><td>Test only</td><td><a href='https://riseq.seismo.gov.in/riseq/earthquake/event/fixture/Reviewed'>View</a></td></tr>"
NCS_HTML='<table id="archive_eqs">'+NCS_HEADER+NCS_ROW+'</table>'
A=datetime(2025,1,1,tzinfo=UTC); B=A+timedelta(days=2)
STATION_HEADER="#Network | Station | Latitude | Longitude | Elevation | SiteName | StartTime | EndTime"
STATION=STATION_HEADER+"\nIN|TEST|13.1|75.85|500|Test fixture|2025-01-01T00:00:00|\nSY|TEST|13.1|75.85|500|Synthetic|2025-01-01T00:00:00|"
class TestProviders(unittest.TestCase):
 def test_fdsn_utc(self): self.assertEqual(fdsn_time("2025-01-01T00:00:00"),"2025-01-01T00:00:00Z")
 def test_fdsn_offset(self): self.assertEqual(fdsn_time("2025-01-01T05:30:00+05:30"),"2025-01-01T00:00:00Z")
 def test_fdsn_expected(self):
  r=parse_fdsn(HEADER+"\n"+ROW,"EMSC")[0];self.assertEqual((r["mag"],r["mag_type"],r["event_type"],r["contributor"]),(2.5,"ml","unspecified","TEST"))
 def test_fdsn_known_type(self): self.assertEqual(parse_fdsn(HEADER+"|EventType\n"+ROW+"|earthquake","GFZ")[0]["event_type"],"earthquake")
 def test_duplicate(self):self.assertEqual(len(parse_fdsn(HEADER+"\n"+ROW+"\n"+ROW,"GFZ")),1)
 def test_conflict(self):
  with self.assertRaises(ValueError):parse_fdsn(HEADER+"\n"+ROW+"\n"+ROW.replace("|2.5|","|3.0|"),"GFZ")
 def test_fdsn_schema(self):
  with self.assertRaises(ValueError):parse_fdsn("<html>Bad</html>","GFZ")
 def test_fdsn_bad_coordinate(self):
  with self.assertRaises(ValueError):parse_fdsn(HEADER+"\n"+ROW.replace("|13.1|","|100|"),"EMSC")
 def test_missing_depth(self): self.assertIsNone(parse_fdsn(HEADER+"\n"+ROW.replace("|5|","||"),"EMSC")[0]["depth_km"])
 def test_fdsn_204(self):
  with patch("live_engine.seismic_v10b.catalogues.read_url",return_value=(204,b"",False)):
   r=query_fdsn("GFZ",A,B);self.assertEqual((r["status"],r["events"]),(204,[]))
 def test_fdsn_query(self):
  with patch("live_engine.seismic_v10b.catalogues.read_url",return_value=(200,(HEADER+"\n"+ROW).encode(),False)):
   r=query_fdsn("EMSC",A,B,1);self.assertTrue(r["possibly_limited"]);self.assertEqual(len(r["events"]),1)
 def test_fdsn_window(self):
  with self.assertRaises(ValueError):query_fdsn("EMSC",A,A+timedelta(days=367))
 def test_ncs_ist(self):
  rows,c=parse_ncs(NCS_HTML);self.assertTrue(c);self.assertEqual(rows[0]["time_utc"],"2025-01-01T00:00:00Z");self.assertEqual(rows[0]["mag_type"],"unspecified")
 def test_ncs_prefix(self):
  rows,c=parse_ncs(NCS_HTML.removesuffix("</table>")+"<tr><td>incomplete");self.assertFalse(c);self.assertEqual(len(rows),1)
 def test_ncs_schema(self):
  with self.assertRaises(ValueError):parse_ncs(NCS_HTML.replace("Origin Time","New header"))
 def test_ncs_url(self):
  with self.assertRaises(ValueError):parse_ncs(NCS_HTML.replace("riseq.seismo.gov.in","example.com"))
 def test_station(self):
  r=station_parse(STATION);self.assertEqual(len(r),2);self.assertEqual(r[1]["data_kind"],"synthetic station")
 def test_station_invalid(self):
  with self.assertRaises(ValueError):station_parse(STATION.replace("|13.1|","|100|"))
 def test_station_kml(self):
  x=ET.fromstring(station_kml(station_parse(STATION)));self.assertEqual(len(x.findall(".//{http://www.opengis.net/kml/2.2}Placemark")),1)
 def test_failure_no_write(self):
  with patch("scripts.update_seismic_v10b.source_snapshot",side_effect=TimeoutError),patch("scripts.update_seismic_v10b.save_snapshot") as save:
   self.assertIn("failed",retrieve("NCS")["result"]);save.assert_not_called()
class TestMotion(unittest.TestCase):
 def test_csv(self):
  t,x=series("time_s,acc_m_s2\n0,0\n1,-1\n2,2\n3,0\n","acc_m_s2");self.assertEqual(len(t),4);self.assertEqual(x[2],2)
 def test_csv_nan(self):
  with self.assertRaises(ValueError):series("time_s,acc_m_s2\n0,0\n1,nan\n2,2\n3,0\n","acc_m_s2")
 def test_irregular(self):
  with self.assertRaises(ValueError):validate_trace([0,1,2,4],[1,2,3,4])
 def test_peak_acc(self):
  d=pga([0,1,2,3],[0,-G0,3,0]);self.assertAlmostEqual(d["pga_g"],1);self.assertAlmostEqual(d["pga_cm_s2"],980.665)
 def test_peak_vel(self):
  d=pgv([0,1,2,3],[0,-.2,.1,0]);self.assertAlmostEqual(d["pgv_cm_s"],20)
 def test_zero(self):
  t=np.arange(100)/100;self.assertAlmostEqual(max(abs(derive_velocity(t,np.zeros(100)))),0)
 def test_filter_invalid(self):
  with self.assertRaises(ValueError):derive_velocity(np.arange(100)/100,np.zeros(100),51)
 def test_interval(self):self.assertAlmostEqual(phase_interval(np.arange(0,40,.1),7,13),6)
 def test_interval_bad(self):
  with self.assertRaises(ValueError):phase_interval(np.arange(0,40,.1),13,7)
 def test_demo(self):
  t,a=demo();self.assertEqual(len(t),4000);self.assertTrue(np.all(a[t<7]==0));self.assertGreater(pga(t,a)["pga_m_s2"],0)
 def test_gnss(self):
  d=gnss("time_utc,east_mm,north_mm,up_mm\n2024-01-01T00:00:00Z,0,0,0\n2024-01-02T00:00:00Z,1,-1,0\n2024-01-03T00:00:00Z,2,-2,0\n")
  np.testing.assert_allclose(d["trend_mm_year"],[365.25,-365.25,0]);np.testing.assert_array_equal(d["delta_mm"],[2,-2,0])
 def test_gnss_naive(self):
  with self.assertRaises(ValueError):gnss("time_utc,east_mm,north_mm,up_mm\n2025-01-01T00:00:00,0,0,0\n")
 def test_gnss_unsorted(self):
  with self.assertRaises(ValueError):gnss("time_utc,east_mm,north_mm,up_mm\n2025-01-01T00:00:00Z,0,0,0\n2025-01-03T00:00:00Z,1,1,1\n2025-01-02T00:00:00Z,2,2,2\n")
class FakeTrace:
 def __init__(self):
  self.stats=SimpleNamespace(sampling_rate=100,npts=100,starttime="2025-01-01T00:00:00Z");self.data=np.arange(100,dtype=float);self.id="IN.TEST..HHZ"
 def copy(self):return self
 def times(self):return np.arange(100)/100
 def remove_response(self,**kwargs):self.called=kwargs;self.data=self.data/10
class TestResponse(unittest.TestCase):
 def test_codes(self):validate_codes("IN","TEST","--","HHZ")
 def test_wildcard(self):
  with self.assertRaises(ValueError):validate_codes("IN","*","--","HHZ")
 def test_pretaper(self):
  with self.assertRaises(ValueError):corrected_trace([FakeTrace()],None,"VEL",[.01,.03,40,50])
 def test_mock_invocation(self):
  tr=FakeTrace();t,x,id,start=corrected_trace([tr],"fixture","VEL",[.01,.03,10,15]);self.assertEqual(tr.called["output"],"VEL");self.assertEqual(x[-1],9.9)
 def test_gap(self):
  tr=FakeTrace();tr.data=np.ma.array(tr.data,mask=np.arange(100)==20)
  with self.assertRaises(ValueError):corrected_trace([tr],None,"ACC",[.01,.03,10,15])
 def test_oneshot_limit(self):
  with self.assertRaises(ValueError):from_earthscope("IN","TEST","--","HHZ","2025-01-01T00:00:00Z","2025-01-01T00:06:00Z","ACC",[1,2,3,4])
if __name__=="__main__":unittest.main()
