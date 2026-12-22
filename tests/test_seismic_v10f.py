import unittest,tempfile,json,sqlite3,math,os,xml.etree.ElementTree as ET
from pathlib import Path
import numpy as np
from fastapi.testclient import TestClient
from live_engine.seismic_v10f.schema import station,packet,epoch_now
from live_engine.seismic_v10f.store import Store,Conflict,Capacity,Denied,Missing
from live_engine.seismic_v10f.api import create_app
from live_engine.seismic_v10f.client import checked_url
from live_engine.seismic_v10f.processing import from_snapshot,accelerometer_csv,synchronize
from live_engine.seismic_v10f.exports import stations_kml
from live_engine.seismic_v10f.demo import DemoClient,FIX,ROOT
A="A"*43;R="R"*43
def reg(id="X1",**kwargs):
    return dict(dict(station_id=id,label="Test only",lat=13.,lon=76.,stream_id="XX.TEST.00.HNZ",source_kind="synthetic_acceleration",location_basis="illustrative_town_center",publish_kml=True),**kwargs)
def p(**kwargs):return dict(dict(stream_id="XX.TEST.00.HNZ",source_kind="synthetic_acceleration",units="m/s²",rate_hz=1,t=[1000,1001,1002],x=[1,2,3]),**kwargs)
def h(t):return {"Authorization":"Bearer "+t}
class SchemaTests(unittest.TestCase):
 def test_valid_station(self):self.assertEqual(station(reg())["station_id"],"X1")
 def test_station_badid(self):
  for id in ("x1","../X","X\n"):
   with self.assertRaises(ValueError):station(reg(id))
 def test_invalid_coords(self):
  with self.assertRaises(ValueError):station(reg(lat=91))
 def test_bool_coordinates(self):
  with self.assertRaises(ValueError):station(reg(lat=True))
 def test_metadata_basis(self):
  with self.assertRaises(ValueError):station(reg(location_basis="operator_declared"))
 def test_unknown_kind(self):
  with self.assertRaises(ValueError):station(reg(source_kind="actual"))
 def test_publish_boolean(self):
  with self.assertRaises(ValueError):station(reg(publish_kml=1))
 def test_nslc(self):
  with self.assertRaises(ValueError):station(reg(stream_id="xx.test.00.hnz"))
 def test_valid_packet(self):
  _,_,s=packet(p(),reg());self.assertEqual(s["samples"],3);self.assertEqual(s["missing_internal"],0)
 def test_gap(self):self.assertEqual(packet(p(t=[1000,1001,1004]),reg())[2]["missing_internal"],2)
 def test_duplicate_time(self):
  with self.assertRaises(ValueError):packet(p(t=[1000,1000,1002]),reg())
 def test_off_grid(self):
  with self.assertRaises(ValueError):packet(p(t=[1000,1001.3,1002]),reg())
 def test_nan(self):
  with self.assertRaises(ValueError):packet(p(x=[1,float("nan"),3]),reg())
 def test_future(self):
  with self.assertRaises(ValueError):packet(p(t=[1000,1001,1002]),reg(),now=100)
 def test_bad_units(self):
  with self.assertRaises(ValueError):packet(p(units="counts"),reg())
 def test_bad_kind(self):
  with self.assertRaises(ValueError):packet(p(source_kind="user_calibrated_acceleration"),reg())
 def test_wrong_stream(self):
  with self.assertRaises(ValueError):packet(p(stream_id="XX.OTHER.00.HNZ"),reg())
 def test_bad_rate(self):
  with self.assertRaises(ValueError):packet(p(rate_hz=0),reg())
 def test_bool_data(self):
  with self.assertRaises(ValueError):packet(p(x=[True,1,2]),reg())
 def test_missing_data(self):
  with self.assertRaises(ValueError):packet(p(x=[1]),reg())
 def test_huge_integer(self):
  with self.assertRaises(ValueError):station(reg(lat=10**1000))
  with self.assertRaises(ValueError):packet(p(x=[1,2,10**1000]),reg())
 def test_surrogate_label(self):
  with self.assertRaises(ValueError):station(reg(label=chr(0xD800)))
 def test_max_samples(self):
  with self.assertRaises(ValueError):packet(p(t=[0]*120001,x=[1]*120001),reg())
 def test_hash_canonical_numbers(self):self.assertEqual(packet(p(),reg())[2]["packet_id"],packet(p(x=[1.,2.,3.]),reg())[2]["packet_id"])
class StoreTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.s=Store(Path(self.tmp.name)/"test.sqlite");_,self.t=self.s.register(reg(),now=100)
 def tearDown(self):self.tmp.cleanup()
 def test_no_plaintext(self):
  with self.s.db() as c:self.assertNotEqual(c.execute("SELECT token_hash FROM stations").fetchone()[0],self.t)
 def test_duplicate_station(self):
  with self.assertRaises(Conflict):self.s.register(reg())
 def test_auth(self):
  with self.assertRaises(Denied):self.s.ingest("X1","bad",p())
 def test_cross_device(self):
  _,t=self.s.register(reg("X2"))
  with self.assertRaises(Denied):self.s.ingest("X1",t,p())
 def test_idempotent(self):
  a=self.s.ingest("X1",self.t,p(),now=2000);b=self.s.ingest("X1",self.t,p(),now=2100)
  self.assertTrue(b["duplicate"]);self.assertEqual(a["received"],b["received"]);self.assertEqual(self.s.stats()["packets"],1)
 def test_old_packet_not_latest(self):
  a=self.s.ingest("X1",self.t,p(t=[1005,1006,1007]),now=2000)
  self.s.ingest("X1",self.t,p(),now=2200)
  self.assertEqual(self.s.waveform("X1")["summary"]["packet_id"],a["packet_id"])
  self.assertEqual(self.s.stations(2300)[0]["last_packet_received"],2200)
 def test_heartbeat_separate(self):
  self.s.heartbeat("X1",self.t,now=2000);r=self.s.stations(2010)[0];self.assertEqual(r["heartbeat_age_s"],10);self.assertIsNone(r["sample_age_s"])
 def test_sample_age(self):
  self.s.ingest("X1",self.t,p(),now=2000);r=self.s.stations(2010)[0];self.assertEqual(r["receipt_age_s"],10);self.assertEqual(r["sample_age_s"],1008)
 def test_rotate(self):
  t=self.s.rotate("X1")
  with self.assertRaises(Denied):self.s.heartbeat("X1",self.t)
  self.s.heartbeat("X1",t)
 def test_disable(self):
  self.s.disable("X1")
  with self.assertRaises(Denied):self.s.heartbeat("X1",self.t)
 def test_history_pagination(self):
  self.s.ingest("X1",self.t,p());self.s.ingest("X1",self.t,p(t=[1010,1011,1012]));self.assertEqual(self.s.history("X1",1,1)[0]["sample_end"],1002)
 def test_missing_waveform(self):
  with self.assertRaises(Missing):self.s.waveform("X1")
 def test_storage_quota(self):
  self.s.max_bytes=5
  with self.assertRaises(Capacity):self.s.ingest("X1",self.t,p())
  self.assertEqual(self.s.stats()["packets"],0)
 def test_archive_count_quota(self):
  self.s.max_packets=1;self.s.ingest("X1",self.t,p())
  with self.assertRaises(Capacity):self.s.ingest("X1",self.t,p(t=[1010,1011,1012]))
 def test_db_persistence(self):
  self.s.ingest("X1",self.t,p());self.assertEqual(Store(self.s.path).stats()["packets"],1)
 def test_no_tokens_in_read_api(self):
  self.assertNotIn("token",json.dumps(self.s.stations()))
class ApiTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.app=create_app(Path(self.tmp.name)/"test.sqlite",A,R);self.c=TestClient(self.app)
  self.t=self.c.post("/v1/stations",json=reg(),headers=h(A)).json()["station_token"]
 def tearDown(self):self.c.close();self.tmp.cleanup()
 def test_health(self):self.assertEqual(self.c.get("/health").status_code,200)
 def test_unauth(self):self.assertEqual(self.c.get("/v1/stations").status_code,401)
 def test_read_role(self):self.assertEqual(self.c.get("/v1/stations",headers=h(R)).status_code,200)
 def test_station_not_reader(self):self.assertEqual(self.c.get("/v1/stations",headers=h(self.t)).status_code,403)
 def test_reader_not_admin(self):self.assertEqual(self.c.post("/v1/stations",json=reg("Y"),headers=h(R)).status_code,403)
 def test_reader_not_ingester(self):self.assertEqual(self.c.post("/v1/telemetry/X1",json=p(),headers=h(R)).status_code,403)
 def test_admin_not_reader(self):self.assertEqual(self.c.get("/v1/stats",headers=h(A)).status_code,403)
 def test_ingest_roundtrip(self):
  x=self.c.post("/v1/telemetry/X1",json=p(),headers=h(self.t));self.assertEqual(x.status_code,200)
  y=self.c.get("/v1/stations/X1/latest",headers=h(R));self.assertEqual(y.json()["packet"]["x"],p()["x"])
 def test_bad_request(self):self.assertEqual(self.c.post("/v1/telemetry/X1",json=p(units="x"),headers=h(self.t)).status_code,422)
 def test_content_type(self):self.assertEqual(self.c.post("/v1/telemetry/X1",content="{}",headers=h(self.t)).status_code,415)
 def test_malformed_json(self):self.assertEqual(self.c.post("/v1/telemetry/X1",content="{",headers=h(self.t)|{"content-type":"application/json"}).status_code,400)
 def test_duplicate_keys(self):self.assertEqual(self.c.post("/v1/telemetry/X1",content='{"a":1,"a":2}',headers=h(self.t)|{"content-type":"application/json"}).status_code,400)
 def test_body_limit(self):self.assertEqual(self.c.post("/v1/telemetry/X1",content=b'x'*6000001,headers=h(self.t)|{"content-type":"application/json"}).status_code,413)
 def test_no_cache(self):self.assertEqual(self.c.get("/v1/stations",headers=h(R)).headers["cache-control"],"no-store")
 def test_missing_wave(self):self.assertEqual(self.c.get("/v1/stations/X1/latest",headers=h(R)).status_code,404)
 def test_token_weak(self):
  with self.assertRaises(ValueError):create_app(Path(self.tmp.name)/"bad.sqlite","weak",R)
 def test_token_same(self):
  with self.assertRaises(ValueError):create_app(Path(self.tmp.name)/"bad.sqlite",A,A)
class ProcessingTests(unittest.TestCase):
 def test_https(self):self.assertEqual(checked_url("https://example.com/"),"https://example.com")
 def test_local_http(self):self.assertEqual(checked_url("http://127.0.0.1:8765"),"http://127.0.0.1:8765")
 def test_insecure_http(self):
  with self.assertRaises(ValueError):checked_url("http://example.com")
 def test_url_credentials(self):
  with self.assertRaises(ValueError):checked_url("https://foo:bar@example.com")
 def test_snapshot_replay(self):self.assertEqual(from_snapshot(ROOT/"data/seismic_v10e/fixtures/anmo_replay.json")["source_kind"],"historical_replay")
 def test_accel(self):self.assertEqual(len(accelerometer_csv((FIX/"synthetic_acceleration.csv").read_bytes(),"XX.HAS01.00.HNZ","up",40,True)["x"]),800)
 def test_accel_timezone(self):
  with self.assertRaises(ValueError):accelerometer_csv(b"time_utc,up_m_s2\n2025-01-01T00:00:00,1\n","XX.HAS01.00.HNZ","up",40)
 def test_demo_sync(self):
  d=DemoClient();a=d.latest("DEMO-HASSAN")["packet"];b=d.latest("DEMO-SAKLESHPUR")["packet"];self.assertEqual(synchronize(a,b)["samples"],800)
 def test_sync_units(self):
  with self.assertRaises(ValueError):synchronize(p(),p(units="counts"))
 def test_sync_gap(self):self.assertEqual(synchronize(p(t=[1000,1001,1003]),p(t=[1000,1002,1003]))["samples"],2)
 def test_sync_misaligned(self):
  with self.assertRaises(ValueError):synchronize(p(),p(t=[1000.1,1001.1,1002.1]))
 def test_kml_optin(self):
  d=DemoClient().stations();rows=d["stations"];rows[0]["publish_kml"]=False
  z=ET.fromstring(stations_kml(rows,d["server_time"]));self.assertEqual(len(z.findall(".//{*}Placemark")),2)
if __name__=="__main__":unittest.main()
