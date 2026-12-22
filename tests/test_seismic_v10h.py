import unittest, math, copy, xml.etree.ElementTree as ET
import numpy as np
from live_engine.seismic_v10h.signal import arrays,bandpass,sta_lta,guided_pick,spectrum,time_frequency
from live_engine.seismic_v10h.model import travel,xy,latlon,locate,import_picks,validate_picks,local_magnitude
from live_engine.seismic_v10h.demo import event,client,FIX
from live_engine.seismic_v10h.catalogue import distance_km,compare
from live_engine.seismic_v10h.exports import event_kml
from live_engine.seismic_v10d.sources import archive

def wave(x,fs=100.,t=None):
    return dict(stream_id="XX.TEST.00.HNZ",source_kind="synthetic_acceleration",units="m/s²",rate_hz=fs,t=(1000+np.arange(len(x))/fs).tolist() if t is None else np.asarray(t,dtype=float).tolist(),x=np.asarray(x,dtype=float).tolist())
def picks():return copy.deepcopy(event()["picks"])
class SignalTests(unittest.TestCase):
    def test_arrays(self):self.assertEqual(len(arrays(wave([0,1,2]))[3]),1)
    def test_gap(self):self.assertEqual([len(r) for r in arrays(wave([0,1,2,3],1.,[1,2,4,5]))[3]],[2,2])
    def test_nonmonotonic(self):
        with self.assertRaises(ValueError):arrays(wave([0,1,2],1.,[1,2,2]))
    def test_bad_unit(self):
        with self.assertRaises(ValueError):arrays(dict(wave([1,2]),units="counts"))
    def test_filter_band(self):
        t=np.arange(4000)/100;x=np.sin(2*np.pi*5*t)+np.sin(2*np.pi*30*t)
        y=bandpass(wave(x),2,10)["y"][1000:];f=np.fft.rfftfreq(len(y),.01);a=abs(np.fft.rfft(y))
        self.assertGreater(a[np.argmin(abs(f-5))]/a[np.argmin(abs(f-30))],100)
    def test_filter_causal(self):
        a=np.zeros(500);b=a.copy();b[250:]=1
        self.assertTrue(np.array_equal(bandpass(wave(a),2,10)["y"][:250],bandpass(wave(b),2,10)["y"][:250]))
    def test_filter_gap_independent(self):
        x=np.r_[np.ones(100),np.zeros(100)];t=np.r_[np.arange(100)/100,np.arange(100)/100+2]+1000
        a=bandpass(wave(x,100.,t),1,10)["y"];self.assertTrue(np.allclose(a[100:],0))
    def test_filter_zero_phase(self):
        t=np.arange(1000)/100;q=bandpass(wave(np.sin(2*np.pi*5*t)),2,10,mode="zero_phase")["y"];self.assertTrue(np.isfinite(q).all())
    def test_filter_short(self):
        q=bandpass(wave([0,1,0]),1,10,mode="zero_phase");self.assertEqual(q["skipped_samples"],3)
    def test_filter_nyquist(self):
        with self.assertRaises(ValueError):bandpass(wave([0,1]),2,51)
    def test_filter_order(self):
        with self.assertRaises(ValueError):bandpass(wave([0,1]),2,15,order=7)
    def test_filter_mode(self):
        with self.assertRaises(ValueError):bandpass(wave([0,1]),2,15,mode="fake")
    def test_trigger_zero(self):self.assertEqual(sta_lta(wave(np.zeros(500)))["total_triggers"],0)
    def test_trigger_pulse(self):
        x=np.ones(2000)*.001;x[500:550]=1
        self.assertGreaterEqual(sta_lta(wave(x))["total_triggers"],1)
    def test_trigger_warmup(self):self.assertEqual(sta_lta(wave(np.ones(500)))["valid_samples"],201)
    def test_trigger_gap_restart(self):
        x=np.ones(800);t=np.r_[np.arange(400)/100,5+np.arange(400)/100]+1000
        q=sta_lta(wave(x,100.,t));self.assertTrue(np.isnan(q["ratio"][400:699]).all())
    def test_trigger_bad_window(self):
        with self.assertRaises(ValueError):sta_lta(wave(np.zeros(100)),4,3)
    def test_trigger_bad_hysteresis(self):
        with self.assertRaises(ValueError):sta_lta(wave(np.zeros(100)),on=2,off=3)
    def test_trigger_round_collision(self):
        with self.assertRaises(ValueError):sta_lta(wave(np.zeros(100),1.),1.6,2.4)
    def test_trigger_all_short(self):self.assertEqual(sta_lta(wave([1,2,3]))["valid_samples"],0)
    def test_pick_demo(self):
        w=client().latest("SYN-CHIKKAMAGALURU")["packet"]
        r=next(r for r in event()["arrivals"] if r["station_id"]=="SYN-CHIKKAMAGALURU" and r["phase"]=="P")
        q=guided_pick(w,r["truth_epoch"]-.35,r["truth_epoch"]+.8,.7,6.,.04);self.assertAlmostEqual(q["candidate_utc_epoch"],r["pick_epoch"],places=5)
    def test_pick_flat_baseline(self):
        with self.assertRaises(ValueError):guided_pick(wave(np.zeros(1000)),1002,1004)
    def test_pick_gap(self):
        x=np.arange(800);t=np.r_[np.arange(400)/100,5+np.arange(400)/100]+1000
        with self.assertRaises(ValueError):guided_pick(wave(x,100.,t),1003,1006)
    def test_pick_missing_baseline(self):
        with self.assertRaises(ValueError):guided_pick(wave(np.arange(1000)),1000.1,1001)
    def test_pick_no_crossing(self):
        rng=np.random.default_rng(12);x=rng.normal(0,.1,1000)
        q=guided_pick(wave(x),1003,1005,sigma=50);self.assertIsNone(q["candidate_utc_epoch"])
    def test_pick_bad_interval(self):
        with self.assertRaises(ValueError):guided_pick(wave(np.arange(1000)),1004,1003)
    def test_fft_sine(self):
        t=np.arange(1000)/100.;q=spectrum(wave(2*np.sin(2*np.pi*5*t)));self.assertAlmostEqual(q["peak_hz"],5);self.assertAlmostEqual(q["amplitude"].max(),2.,places=3)
    def test_fft_zero(self):self.assertIsNone(spectrum(wave(np.zeros(100)))["peak_hz"])
    def test_fft_odd(self):
        t=np.arange(999)/100.;self.assertAlmostEqual(spectrum(wave(np.sin(2*np.pi*5*t)))["peak_hz"],5.,places=1)
    def test_fft_gap(self):
        t=np.r_[np.arange(40)/100,1+np.arange(80)/100]+1000
        self.assertEqual(spectrum(wave(np.ones(120),100.,t))["excluded_samples"],40)
    def test_fft_short(self):
        with self.assertRaises(ValueError):spectrum(wave([1,2]))
    def test_tf_peak(self):
        t=np.arange(5000)/100;q=time_frequency(wave(np.sin(2*np.pi*12.5*t)),128);self.assertAlmostEqual(q["f"][np.argmax(q["relative_db"].max(axis=1))],12.5);self.assertAlmostEqual(q["relative_db"].max(),0)
    def test_tf_zero(self):self.assertTrue(time_frequency(wave(np.zeros(100)))["all_zero"])
    def test_tf_bad_window(self):
        with self.assertRaises(ValueError):time_frequency(wave(np.ones(100)),16)

class ModelTests(unittest.TestCase):
    def test_travel(self):self.assertAlmostEqual(travel(0,8)["p_s"],8/6)
    def test_s_later(self):self.assertGreater(travel(25,8)["s_s"],travel(25,8)["p_s"])
    def test_travel_negative(self):
        with self.assertRaises(ValueError):travel(-1,8)
    def test_travel_velocity(self):
        with self.assertRaises(ValueError):travel(10,8,3,4)
    def test_travel_depth(self):
        with self.assertRaises(ValueError):travel(10,90)
    def test_projection_inverse(self):
        self.assertTrue(np.allclose(latlon(*xy(13.1,75.9,13,76),13,76),(13.1,75.9)))
    def test_locate_demo(self):
        e=event();q=locate(picks());self.assertLess(distance_km(q["lat"],q["lon"],e["truth"]["lat"],e["truth"]["lon"])*1000,100);self.assertLess(q["rms_residual_s"],.05)
    def test_location_p_only(self):
        q=locate([r for r in picks() if r["phase"]=="P"]);self.assertEqual(q["pick_count"],5)
    def test_location_fewer(self):
        with self.assertRaises(ValueError):locate(picks()[:4])
    def test_location_duplicate(self):
        p=picks()
        with self.assertRaises(ValueError):locate(p+[p[0]])
    def test_location_wrong_phase(self):
        p=picks();p[0]["phase"]="X"
        with self.assertRaises(ValueError):locate(p)
    def test_location_wrong_order(self):
        p=picks();p[1]["pick_epoch"]=p[0]["pick_epoch"]-1
        with self.assertRaises(ValueError):locate(p)
    def test_location_wrong_coords(self):
        p=picks();p[0]["lat"]+=1
        with self.assertRaises(ValueError):locate(p)
    def test_location_nan(self):
        p=picks();p[0]["uncertainty_s"]=float("nan")
        with self.assertRaises(ValueError):locate(p)
    def test_location_no_2d(self):
        p=picks()
        for r in p:r["lat"]=13.
        with self.assertRaises(ValueError):locate(p)
    def test_location_far(self):
        p=picks()
        for r in p:
            if r["station_id"]==p[0]["station_id"]:r["lon"]+=10
        with self.assertRaises(ValueError):locate(p)
    def test_location_time_span(self):
        p=picks();p[1]["pick_epoch"]+=999
        with self.assertRaises(ValueError):locate(p)
    def test_csv(self):self.assertEqual(import_picks((FIX/"synthetic_pick_input.csv").read_bytes()),picks())
    def test_csv_bad(self):
        with self.assertRaises(ValueError):import_picks(b"wrong,headers\n1,2")
    def test_magnitude(self):self.assertAlmostEqual(local_magnitude(.1,.001),2)
    def test_magnitude_correction(self):self.assertAlmostEqual(local_magnitude(.1,.001,.3),2.3)
    def test_magnitude_negative(self):
        with self.assertRaises(ValueError):local_magnitude(0,.001)
    def test_magnitude_nan(self):
        with self.assertRaises(ValueError):local_magnitude(.1,float("nan"))
    def test_magnitude_ratio(self):self.assertAlmostEqual(local_magnitude(.01,.001)-local_magnitude(.1,.001),-1)

class ContextTests(unittest.TestCase):
    def test_distance_zero(self):self.assertEqual(distance_km(13,76,13,76),0)
    def test_distance_one_degree(self):self.assertAlmostEqual(distance_km(0,0,0,1),111.195,places=2)
    def test_distance_invalid(self):
        with self.assertRaises(ValueError):distance_km(100,0,0,0)
    def test_catalogue(self):
        e=event()["truth"];q=compare(archive("usgs_regional")["events"],e["lat"],e["lon"],e["origin_epoch"],1000,7300);self.assertTrue(all(r["distance_km"]<=1000 for r in q))
    def test_catalogue_filter(self):
        e=event()["truth"];self.assertEqual(compare([],e["lat"],e["lon"],e["origin_epoch"]),[])
    def test_catalogue_bounds(self):
        with self.assertRaises(ValueError):compare([],0,0,0,5000)
    def test_kml(self):
        root=ET.fromstring(event_kml(event()));self.assertEqual(len(root.findall(".//{*}Placemark")),7)
    def test_kml_declared(self):self.assertIn(b"SYNTHETIC",event_kml(event()))
    def test_kml_refuse_real(self):
        with self.assertRaises(ValueError):event_kml({"mode":"REAL"})
if __name__=="__main__":unittest.main()
