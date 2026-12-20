import unittest,tempfile,zipfile,json,math,calendar
from pathlib import Path
from live_engine.nasa_omni_loader import *
from unittest.mock import patch
SRC=ARCHIVE/"historical/omni2_2024.zip"
with zipfile.ZipFile(SRC) as z:RAW=z.read("source.dat")
FIRST=RAW.splitlines()[0]
def change(indices):
    cols=FIRST.decode().split()
    for k,v in indices.items():cols[k-1]=str(v)
    return (" ".join(cols)+"\n").encode()
class TestOMNI(unittest.TestCase):
    def test_provider_url(self):self.assertTrue(year_url(2024).endswith("omni2_2024.dat"))
    def test_invalid_year(self):
        for y in (1962,3000,"2024",True):
            with self.assertRaises(ValueError):year_url(y)
    def test_leap_year(self):self.assertEqual(timestamp(2024,366,23).isoformat(),"2024-12-31T23:00:00+00:00")
    def test_invalid_day(self):
        with self.assertRaises(ValueError):timestamp(2025,366,0)
    def test_invalid_hour(self):
        with self.assertRaises(ValueError):timestamp(2024,1,24)
    def test_source_columns(self):
        r,m=parse(FIRST,2024);self.assertEqual(m["source_columns"],55)
        self.assertEqual(r[0]["speed_kms"],306.0);self.assertEqual(r[0]["bz_gsm_nt"],-1.3)
        self.assertEqual(r[0]["pressure_npa"],1.35);self.assertEqual(r[0]["proton_density_cm3"],7.4)
    def test_extended_format(self):
        self.assertEqual(parse(FIRST+b" 0.01 0.02",2024)[1]["source_columns"],57)
    def test_missing_fill(self):
        r,_=parse(change({25:"9999.",17:"999.9",39:"99",41:99999}),2024)
        self.assertIsNone(r[0]["speed_kms"]);self.assertIsNone(r[0]["bz_gsm_nt"])
        self.assertIsNone(r[0]["kp"]);self.assertIsNone(r[0]["dst_nt"]);self.assertIsNone(r[0]["vx_gse_kms"])
    def test_zero_value_valid(self):
        r,_=parse(change({17:"0.0",39:0,41:0}),2024)
        self.assertEqual(r[0]["bz_gsm_nt"],0);self.assertEqual(r[0]["kp"],0)
    def test_invalid_number(self):
        with self.assertRaises(ValueError):parse(change({25:"NaN"}),2024)
    def test_nonnegative_check(self):
        with self.assertRaises(ValueError):parse(change({25:-1}),2024)
    def test_kp_encoding(self):
        r,_=parse(change({39:"57"}),2024);self.assertEqual(r[0]["kp"],5.7)
        with self.assertRaises(ValueError):parse(change({39:58}),2024)
    def test_vector(self):
        self.assertEqual(velocity(400,0,0),(-400,0,0))
        self.assertAlmostEqual(velocity(400,90,0)[1],400)
        self.assertAlmostEqual(velocity(400,0,90)[2],400)
    def test_vector_norm(self):
        v=velocity(600,-20,10);self.assertAlmostEqual(math.sqrt(sum(k*k for k in v)),600)
    def test_vector_missing(self):self.assertEqual(velocity(400,None,2),(None,None,None))
    def test_duplicate(self):
        with self.assertRaises(ValueError):parse(FIRST+b"\n"+FIRST,2024)
    def test_disordered(self):
        with self.assertRaises(ValueError):parse(RAW.splitlines()[1]+b"\n"+FIRST,2024)
    def test_wrong_year(self):
        with self.assertRaises(ValueError):parse(FIRST,2025)
    def test_wrong_shape(self):
        with self.assertRaises(ValueError):parse(b"<html>not data</html>",2024)
    def test_blank(self):
        with self.assertRaises(ValueError):parse(b"",2024)
    def test_placeholder_row_retained(self):
        fill={word:sentinel for word,sentinel,*_ in SPECS.values()}
        r,m=parse(FIRST+b"\n"+change({3:1,**fill}),2024)
        self.assertEqual(m["fill_only_hours"],1);self.assertIsNone(r[1]["speed_kms"])
    def test_all_placeholder_rejected(self):
        with self.assertRaises(ValueError):parse(change({word:sentinel for word,sentinel,*_ in SPECS.values()}),2024)
    def test_roundtrip(self):
        r,m=build(FIRST,2024)
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"x.zip";save(p,FIRST,m);self.assertEqual(read(p),(r,m))
    def test_tamper(self):
        r,m=build(FIRST,2024)
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"x.zip";save(p,FIRST+b"bad",m)
            with self.assertRaises(ValueError):read(p)
    def test_metadata_tamper(self):
        r,m=build(FIRST,2024);m["stats"]["source_rows"]=42
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"x.zip";save(p,FIRST,m)
            with self.assertRaises(ValueError):read(p)
    def test_real_2024(self):
        r,m=read(SRC);self.assertEqual(len(r),8784);self.assertEqual(m["stats"]["hours_with_measurements"],8784)
        self.assertEqual(m["coverage"]["speed_kms"]["valid_hours"],8581)
    def test_real_2026(self):
        r,m=read(ARCHIVE/"historical/omni2_2026.zip");self.assertEqual(len(r),8760)
        self.assertEqual(m["stats"]["fill_only_hours"],384)
        self.assertEqual(m["coverage"]["bz_gsm_nt"]["last_utc"],"2026-11-21T01:00:00Z")
    def test_csv_missing_not_zero(self):
        r,_=parse(change({25:9999}),2024);self.assertIn(b"timestamp,speed_kms\r\n2024-01-01T00:00:00Z,\r\n",csv_bytes(r,["timestamp","speed_kms"]))
    def test_fetch(self):
        with patch("live_engine.nasa_omni_loader.download",return_value=FIRST):
            raw,r,m=fetch(2024);self.assertEqual(raw,FIRST);self.assertEqual(len(r),1)
if __name__=="__main__":unittest.main()
