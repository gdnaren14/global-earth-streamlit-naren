import unittest,tempfile,socket,threading,io,json,math
from pathlib import Path
from unittest.mock import patch
import numpy as np
from live_engine.seismic_v10e import stream as s
from live_engine.seismic_v10e import analysis as a
P=s.ROOT/"data/seismic_v10d/snapshots"
RAW=(P/"anmo_historical.mseed").read_bytes()
XML=(P/"anmo_station.xml").read_bytes()
SID="IU.ANMO.00.BHZ"
def pkt(start=1000,values=(1.,2.),rate=1.,sid=SID,seq=1):return dict(sid=sid,start=start,values=values,rate=rate,seq=seq)
def b(ret=20,cap=100):return s.Buffer(SID,ret,cap)
def d(x,rate=40):
 return dict(sid=SID,t=(1000+np.arange(len(x))/rate).tolist(),x=list(x),rate=rate)
class TestBuffer(unittest.TestCase):
 def test_sid(self):self.assertEqual(s.codes(SID),("IU","ANMO","00","BHZ"))
 def test_bad_sid(self):
  for x in ["IU.*.00.BHZ","IU.ANMO.00.BHZ\rEND","IU.ANMO.0.BHZ","IU.ANMO.00"]:
   with self.assertRaises(ValueError):s.codes(x)
 def test_bad_retention(self):
  with self.assertRaises(ValueError):s.Buffer(SID,0)
 def test_initial_empty(self):self.assertEqual(b().snapshot("historical_replay","init","test",now=1000)["x"],[])
 def test_append(self):
  q=b();q.push(pkt(),1003);q.push(pkt(1002,(3,4)),1005)
  self.assertEqual(q.snapshot("historical_replay","test","test")["x"],[1,2,3,4])
 def test_gap(self):
  q=b();q.push(pkt(),1003);q.push(pkt(1004,(5,6)),1007)
  self.assertEqual(q.snapshot("historical_replay","test","test")["missing_internal"],2)
 def test_late_gap_fill(self):
  q=b();q.push(pkt(),1003);q.push(pkt(1004,(5,6)),1007);q.push(pkt(1002,(3,4)),1008)
  self.assertEqual(q.snapshot("historical_replay","test","test")["missing_internal"],0)
 def test_overlap_duplicates(self):
  q=b();q.push(pkt(),1003);q.push(pkt(1001,(2,3)),1004);self.assertEqual(q.metrics["duplicate_samples"],1)
 def test_conflict(self):
  q=b();q.push(pkt(),1003);q.push(pkt(1001,(10,3)),1004);self.assertEqual(q.metrics["conflicting_samples"],1);self.assertEqual(q.points[1],2)
 def test_expiration(self):
  q=b(3);q.push(pkt(),1003);q.push(pkt(1003,(4,5)),1006)
  self.assertEqual(q.metrics["evicted_samples"],2);q.push(pkt(1000,(1,)),1007);self.assertEqual(q.metrics["expired_samples"],1)
 def test_capacity(self):
  q=b(20,3);q.push(pkt(values=(1,2,3,4,5)),1005);self.assertEqual(len(q.points),3)
 def test_large_gap_memory_bound(self):
  q=b();q.push(pkt(),1003);q.push(pkt(1000000),1000005);self.assertEqual(len(q.points),2)
 def test_wrong_id(self):
  q=b()
  with self.assertRaises(ValueError):q.push(pkt(sid="XX.TEST.00.BHZ"),1004)
  self.assertEqual(q.metrics["rejected_packets"],1)
 def test_sample_rate_change(self):
  q=b();q.push(pkt(),1003)
  with self.assertRaises(ValueError):q.push(pkt(1002,rate=2),1004)
 def test_offgrid(self):
  q=b();q.push(pkt(),1003)
  with self.assertRaises(ValueError):q.push(pkt(1002.5),1004)
 def test_nan(self):
  with self.assertRaises(ValueError):b().push(pkt(values=(np.nan,)),1004)
 def test_bad_sequence(self):
  with self.assertRaises(ValueError):b().push(pkt(seq=0x1000000),1004)
 def test_signed_latency(self):
  q=b();q.push(pkt(),999);self.assertEqual(q.latencies,[-2])
 def test_latency_history_bounded(self):
  q=b()
  for i in range(1100):q.push(pkt(1000+i,values=(1,)),1005+i)
  self.assertEqual(len(q.latencies),1000)
 def test_replay_counts(self):
  r=s.replay(RAW);self.assertEqual(len(r["x"]),4800);self.assertEqual(r["metrics"]["packets"],9);self.assertEqual(r["missing_internal"],0)
 def test_replay_synthetic_receipt(self):
  self.assertTrue(all(z==2.0 for z in s.replay(RAW)["latency_seconds"]))
 def test_bad_replay(self):
  with self.assertRaises(ValueError):s.replay(b"123")
 def test_decode_invalid_header(self):
  with self.assertRaises(ValueError):s.decode(b"XX000000"+RAW[:512])
 def test_decode_invalid_length(self):
  with self.assertRaises(ValueError):s.decode(b"SL000000"+RAW[:500])
 def test_snapshot_roundtrip(self):
  with tempfile.TemporaryDirectory() as tmp:
   p=Path(tmp)/"a.json";d=s.replay(RAW);s.save_snapshot(p,d);self.assertEqual(s.load_snapshot(p),d)
 def test_snapshot_invalid_arrays(self):
  with tempfile.TemporaryDirectory() as tmp:
   p=Path(tmp)/"a.json";d=s.replay(RAW);d["t"][0]=d["t"][1];s.save_snapshot(p,d)
   with self.assertRaises(ValueError):s.load_snapshot(p)
 def test_snapshot_invalid_kind(self):
  with tempfile.TemporaryDirectory() as tmp:
   p=Path(tmp)/"a.json";d=s.replay(RAW);d["kind"]="pretend";s.save_snapshot(p,d)
   with self.assertRaises(ValueError):s.load_snapshot(p)
class TestLocalProtocol(unittest.TestCase):
 def test_end_to_end(self):
  client,server=socket.socketpair();cmds=[];errs=[]
  def mock():
   try:
    pending=bytearray()
    with server:
     server.settimeout(4)
     for r in [b"SeedLink v3.1\r\nMock EarthScope fixture\r\n",b"OK\r\n",b"OK\r\n",b"OK\r\n",None]:
      while b"\r" not in pending:pending.extend(server.recv(4096))
      a,_,p=pending.partition(b"\r");pending=bytearray(p);cmds.append(bytes(a))
      if r:
       server.sendall(r[:3]);server.sendall(r[3:])
     for i in range(0,len(RAW),512):
      data=("SL%06X"%(i//512)).encode()+RAW[i:i+512]
      server.sendall(data[:53]);server.sendall(data[53:])
   except Exception as e:errs.append(e)
  th=threading.Thread(target=mock,daemon=True);th.start()
  with tempfile.TemporaryDirectory() as tmp:
   path=Path(tmp)/"current.json";d=s.capture(SID,10,path,connect=lambda *a,**k:client);th.join(5)
   self.assertFalse(errs);self.assertEqual(cmds,[b"HELLO",b"STATION ANMO IU",b"SELECT 00BHZ.D",b"DATA",b"END"])
   self.assertEqual(d["metrics"]["packets"],9);self.assertEqual(len(d["x"]),4800);self.assertEqual(d["status"],"closed")
   self.assertEqual(d["x"],s.replay(RAW)["x"]);self.assertEqual(s.load_snapshot(path),d)
 def test_connect_failure(self):
  def bad(*a,**k):raise OSError("mock failure")
  with tempfile.TemporaryDirectory() as tmp:
   d=s.capture(SID,1,Path(tmp)/"x.json",connect=bad);self.assertEqual(d["status"],"failed");self.assertEqual(d["x"],[])
 def test_duration_range(self):
  with self.assertRaises(ValueError):s.capture(SID,0,"unused")
 def test_reject_handshake(self):
  c,server=socket.socketpair()
  def mock():
   with server:
    server.recv(128);server.sendall(b"SeedLink v3\r\nmock\r\n");server.recv(128);server.sendall(b"ERROR\r\n")
  th=threading.Thread(target=mock,daemon=True);th.start()
  with tempfile.TemporaryDirectory() as tmp:
   r=s.capture(SID,3,Path(tmp)/"x.json",connect=lambda *x,**k:c)
   self.assertEqual(r["status"],"failed");self.assertIn("STATION",r["error"])
  th.join(3)
class TestSignal(unittest.TestCase):
 def test_spectrogram_frequency(self):
  t=np.arange(1024)/40;f,_,z=a.time_frequency(d(np.sin(2*np.pi*5*t)),128)
  self.assertAlmostEqual(f[np.argmax(z.mean(axis=1))],5,delta=.32)
 def test_spectrogram_gap(self):
  z=d(range(100));z["t"][50:]=[x+1 for x in z["t"][50:]]
  with self.assertRaises(ValueError):a.time_frequency(z,64)
 def test_spectrogram_bad_window(self):
  with self.assertRaises(ValueError):a.time_frequency(d(range(100)),128)
 def test_real_calibration(self):
  z=a.calibrate(RAW,XML);self.assertEqual(z["units"],"m/s");self.assertTrue(np.isfinite(z["x"]).all());self.assertEqual(len(z["x"]),4800)
 def test_calibration_wrong_epoch(self):
  # Mutate channel epoch only; actual reference metadata has channel 2018 start.
  x=XML.replace(b'2018-07-09T20:45:00.0000', b'2026-01-01T00:00:00.0000')
  self.assertNotEqual(x,XML)
  with self.assertRaises(ValueError):a.calibrate(RAW,x)
 def test_calibration_bad_prefilt(self):
  with self.assertRaises(ValueError):a.calibrate(RAW,XML,prefilt=(1,2,3,21))
 def test_calibration_wrong_channel(self):
  x=XML.replace(b'code="BHZ"',b'code="BHN"')
  with self.assertRaises(ValueError):a.calibrate(RAW,x)
 def test_constant_shape(self):self.assertEqual(a.character(d(np.ones(100)))["shape"],"constant signal")
 def test_impulsive_shape(self):
  x=np.zeros(100);x[50]=1;self.assertIn("impulsive-like",a.character(d(x))["shape"])
 def test_nonimpulsive_shape(self):self.assertEqual(a.character(d(np.sin(np.arange(100))))["shape"],"non-impulsive waveform")
 def test_magnitude_valid(self):self.assertAlmostEqual(a.local_magnitude(1,.01,.2,True),2.2)
 def test_magnitude_confirmation(self):
  with self.assertRaises(ValueError):a.local_magnitude(1,.01,0,False)
 def test_magnitude_bad_amplitude(self):
  with self.assertRaises(ValueError):a.local_magnitude(0,.01,0,True)
 def test_pairs_fixture(self):
  t,g,x=a.paired_csv((s.DATA/"fixtures/gnss_seismic_synthetic.csv").read_bytes());self.assertEqual(len(t),60);self.assertTrue(np.allclose(np.diff(t),60))
 def test_correlation_lag(self):
  x=np.random.default_rng(1).normal(size=50);g=np.roll(x,2);r=a.correlation(g,x,5);self.assertEqual(max(r,key=lambda z:z["pearson_r"])["lag_bins"],2)
 def test_constant_correlation(self):self.assertIsNone(a.correlation(np.ones(10),np.arange(10),0)[0]["pearson_r"])
 def test_correlation_invalid_lag(self):
  with self.assertRaises(ValueError):a.correlation(np.arange(10),np.arange(10),3)
 def test_csv_missing_fields(self):
  with self.assertRaises(ValueError):a.paired_csv(b"time_utc,value\n")
if __name__=="__main__":unittest.main()
