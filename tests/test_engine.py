import io,json,math,os,tempfile,unittest,zipfile
from pathlib import Path
from datetime import datetime,timezone
from dataclasses import replace
import xml.etree.ElementTree as ET
import numpy as np
from PIL import Image
from live_b.grid import *
from live_b.demo import demo
from live_b.noaa import object_url,parse_index,select_entries,latest_candidates,download
from live_b.decode import decode_grib,decode_netcdf,classify,matrix
from live_b.cams import validate_request
from live_b.store import publish,read_field,manifest
from live_b.render import kmz_bytes,network_link,rgba,NS
from live_b.remote import read_manifest,read_remote_field
ROOT=Path(__file__).resolve().parents[1]
NSMAP={"k":NS}

class Grid(unittest.TestCase):
    def setUp(self):self.d=demo(5)
    def test_axes(self):
        x,y=target_axes(1); self.assertEqual((len(y),len(x)),(180,360))
        self.assertEqual((x[0],x[-1],y[0],y[-1]),(-179.5,179.5,-89.5,89.5))
    def test_bad_resolution(self):
        for r in (0,0.2,7,1.3,float("nan")):
            with self.assertRaises(ValueError):target_axes(r)
    def test_axis_sort(self):
        x=[0,90,180,270];y=[90,0,-90];a=np.arange(12).reshape(3,4)
        xx,yy,z,_,_=normalize_axes(x,y,a)
        self.assertEqual(xx.tolist(),[-180,-90,0,90]);self.assertEqual(yy.tolist(),[-90,0,90])
        self.assertEqual(z[0,0],10)
    def test_cyclic_duplicate_good(self):
        x=[0,90,180,270,360];y=[-90,0,90];a=np.tile([1,2,3,4,1],(3,1))
        self.assertEqual(len(normalize_axes(x,y,a)[0]),4)
    def test_cyclic_duplicate_conflict(self):
        x=[0,90,180,270,360];y=[-90,0,90];a=np.tile([1,2,3,4,9],(3,1))
        with self.assertRaises(ValueError):normalize_axes(x,y,a)
    def test_regional_rejected(self):
        with self.assertRaises(ValueError):resample([0,90,180],[-90,0,90],np.ones((3,3)))
    def test_missing_mask(self):
        x=[-135,-45,45,135];y=[-45,45];a=np.array([[1,np.nan,3,4],[1,np.nan,3,4]])
        _,_,z=resample(x,y,a,5)
        self.assertEqual(int(np.isnan(z).sum()),z.size//4)
    def test_partial_lat(self):
        x=[-135,-45,45,135];y=[-30,0,30];a=np.ones((3,4))
        with self.assertRaises(ValueError):resample(x,y,a,5)
        _,_,b=resample(x,y,a,5,True)
        self.assertTrue(np.isnan(b[0]).all() and np.isnan(b[-1]).all())
    def test_units(self):
        self.assertAlmostEqual(float(convert("temperature",[273.15],"K")[0]),0)
        self.assertAlmostEqual(float(convert("pm25",[2.5e-8],"kg m**-3")[0]),25)
        for field,unit in [("wave","cm"),("wind","knots"),("pm10","ppm")]:
            with self.assertRaises(ValueError):convert(field,[1],unit)
    def test_wind_magnitude(self):
        u,v=self.d["u10"],self.d["v10"];s=aligned_wind(u,v)
        np.testing.assert_allclose(s.values,np.hypot(u.values,v.values))
    def test_wind_direction(self):
        np.testing.assert_allclose(direction_from(np.array([0,-1,1]),np.array([-1,0,0])),[0,90,270])
        self.assertTrue(np.isnan(direction_from(0,0)))
    def test_wind_time_mismatch(self):
        v=self.d["v10"];v.meta["valid_time"]="2026-12-14T00:00:00Z"
        with self.assertRaises(ValueError):aligned_wind(self.d["u10"],v)
    def test_negative_wave(self):
        s=self.d["wave"];s.values[0,0]=-1
        with self.assertRaises(ValueError):s.validate()
    def test_nan_all(self):
        s=self.d["pm25"];s.values[:]=np.nan
        with self.assertRaises(ValueError):s.validate()
    def test_resolution_metadata(self):
        s=self.d["wind"];s.meta["grid_resolution_deg"]=1
        with self.assertRaises(ValueError):s.validate()
    def test_matrix_order(self):
        x,y,a=matrix([2,1,2,1],[0,1,1,0],[20,11,21,10]);np.testing.assert_equal(a,[[10,20],[11,21]])
    def test_matrix_invalid(self):
        with self.assertRaises(ValueError):matrix([1,1,2,2],[0,0,1,1],[1,2,3,4])

class Providers(unittest.TestCase):
    def test_paths(self):
        self.assertTrue(object_url("2026121400",0,"atmos").endswith("/atmos/gfs.t00z.pgrb2.0p25.f000"))
        self.assertTrue(object_url("2026121400",3,"wave").endswith("gfswave.t00z.global.0p25.f003.grib2"))
    def test_candidates(self):
        self.assertEqual(latest_candidates(datetime(2026,12,14,10,tzinfo=timezone.utc),2),["2026121400","2026121318"])
    def test_index(self):
        s="1:0:d=x:TMP:2 m above ground:anl:\n2:20:d=x:UGRD:10 m above ground:anl:\n3:40:d=x:VGRD:10 m above ground:anl:"
        e=select_entries(parse_index(s,60),"atmos")
        self.assertEqual([(x.offset,x.end) for x in e],[(0,19),(20,39),(40,59)])
    def test_bad_offsets(self):
        with self.assertRaises(ValueError):parse_index("1:0:d=x:TMP:sfc:anl:\n2:0:d=x:TMP:sfc:anl:",100)
    def test_range_mock(self):
        # Minimal framed synthetic GRIB2 bytes; frame validation, not decoding test.
        b=b"GRIB"+b"\x00"*3+b"\x02"+(20).to_bytes(8,"big")+b"7777"
        class Resp(io.BytesIO):
            def __init__(self,data,headers,status=200):super().__init__(data);self.headers=headers;self.status=status
        def fake(url,headers=None,method="GET"):
            if url.endswith(".idx"):return Resp(b"1:0:d=x:HTSGW:surface:anl:",{})
            if method=="HEAD":return Resp(b"",{"Content-Length":"20","ETag":"test"})
            self.assertEqual(headers["Range"],"bytes=0-19")
            return Resp(b,{"Content-Range":"bytes 0-19/20"},206)
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/"wave.grib";download("2026121400",0,"wave",p,fake)
            self.assertEqual(p.read_bytes(),b)
    def test_range_reject(self):
        class Resp(io.BytesIO):
            def __init__(self,data,headers,status=200):super().__init__(data);self.headers=headers;self.status=status
        def fake(url,headers=None,method="GET"):
            if url.endswith(".idx"):return Resp(b"1:0:d=x:HTSGW:surface:anl:",{})
            if method=="HEAD":return Resp(b"",{"Content-Length":"20"})
            return Resp(b"bad",{},200)
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/"wave.grib";p.write_bytes(b"old")
            with self.assertRaises(ValueError):download("2026121400",0,"wave",p,fake)
            self.assertEqual(p.read_bytes(),b"old")
    def test_classify(self):
        self.assertEqual(classify("cams","pm2p5",210073,"surface",0),"pm25")
        self.assertIsNone(classify("atmos","10u",0,"heightAboveGround",100))
    def test_cams_request(self):
        req={"variable":["particulate_matter_2.5um","particulate_matter_10um"],"date":["2026-12-14"],"time":["00:00"],"leadtime_hour":["0"]}
        validate_request(req)
        with self.assertRaises(ValueError):validate_request({**req,"area":[90,-180,-90,180]})
    def test_cams_grib_fixture(self):
        d=decode_grib(ROOT/"fixtures/cams_synthetic.grib2","cams",2,kind="synthetic")
        self.assertEqual(d["pm25"].meta["kind"],"synthetic")
        self.assertAlmostEqual(float(d["pm25"].values.mean()),25,places=4)
        self.assertAlmostEqual(float(d["pm10"].values.mean()),40,places=4)
    def test_netcdf_fixture(self):
        import xarray as xr
        x=np.arange(0,360,5);y=np.arange(90,-91,-5)
        ds=xr.Dataset({"pm2p5":(("latitude","longitude"),np.full((len(y),len(x)),2.5e-8),{"units":"kg m**-3"}),
                       "pm10":(("latitude","longitude"),np.full((len(y),len(x)),4e-8),{"units":"kg/m3"})},
                      coords={"latitude":y,"longitude":x,
                              "valid_time":np.datetime64("2026-12-14T00:00:00"),
                              "forecast_reference_time":np.datetime64("2026-12-14T00:00:00")})
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/"test.nc";ds.to_netcdf(p)
            d=decode_netcdf(p,"cams",{"pm25":"pm2p5","pm10":"pm10"},2,"synthetic")
            self.assertAlmostEqual(float(d["pm25"].values.mean()),25,places=4)
            with self.assertRaises(ValueError):decode_netcdf(p,"cams",{"pm25":"pm2p5","pm10":"pm10"},2,"synthetic",valid_time="2026-12-14T03:00:00Z")
    def test_real_noaa_atmos(self):
        d=decode_grib(ROOT/"examples/source_noaa/atmos.grib2","atmos",1,expected_run="2026-12-14T00:00:00Z")
        self.assertEqual(d["wind"].values.shape,(180,360))
        self.assertAlmostEqual(float(d["wind"].values.max()),34.89679,places=3)
        self.assertAlmostEqual(float(d["temperature"].values.min()),-49.485,places=3)
    def test_real_noaa_wave(self):
        d=decode_grib(ROOT/"examples/source_noaa/wave.grib2","wave",1)
        self.assertEqual(int(np.isfinite(d["wave"].values).sum()),35959)
        self.assertAlmostEqual(float(np.nanmax(d["wave"].values)),10.83,places=2)
    def test_real_noaa_wrong_time(self):
        with self.assertRaises(ValueError):decode_grib(ROOT/"examples/source_noaa/wave.grib2","wave",1,expected_run="2026-12-14T06:00:00Z")

class Output(unittest.TestCase):
    def setUp(self):self.d=demo(5)
    def test_store_roundtrip(self):
        with tempfile.TemporaryDirectory() as t:
            publish(t,self.d);s=read_field(t,"wind")
            np.testing.assert_equal(s.values,self.d["wind"].values)
    def test_store_checksum(self):
        with tempfile.TemporaryDirectory() as t:
            m=publish(t,self.d);p=Path(t)/m["layers"]["wave"]["file"];p.write_bytes(b"invalid")
            with self.assertRaises(ValueError):read_field(t,"wave")
    def test_store_separate_modes(self):
        with tempfile.TemporaryDirectory() as t:
            publish(t,self.d);s=read_field(ROOT/"examples/provider_snapshot","wind")
            with self.assertRaises(ValueError):publish(t,{"wind":s})
            self.assertEqual(manifest(t)["kind"],"synthetic")
    def test_rgba_mask_and_north(self):
        s=self.d["wave"];s.values[0,0]=np.nan;s.values[-1,0]=2
        a=rgba(s);self.assertEqual(a[-1,0,3],0);self.assertEqual(a[0,0,3],230)
    def test_all_kmz(self):
        for k in ("wind","temperature","wave","pm25","pm10"):
            with zipfile.ZipFile(io.BytesIO(kmz_bytes(self.d[k]))) as z:
                self.assertIsNone(z.testzip());self.assertEqual(set(z.namelist()),{"doc.kml","west.png","east.png","legend.png"})
                r=ET.fromstring(z.read("doc.kml"));boxes=r.findall(".//k:LatLonBox",NSMAP);self.assertEqual(len(boxes),2)
                self.assertEqual(boxes[0].find("k:west",NSMAP).text,"-180")
                self.assertEqual(boxes[1].find("k:east",NSMAP).text,"180")
                for n in ("west.png","east.png"):
                    im=Image.open(io.BytesIO(z.read(n)));self.assertEqual(im.size,(36,36))
    def test_kml_arrows_coords(self):
        with zipfile.ZipFile(io.BytesIO(kmz_bytes(self.d["wind"],self.d["u10"],self.d["v10"]))) as z:
            r=ET.fromstring(z.read("doc.kml"))
            coords=r.findall(".//k:coordinates",NSMAP);self.assertGreater(len(coords),0)
            for c in coords:
                for v in c.text.split():
                    x,y,_=map(float,v.split(","));self.assertTrue(-180<=x<=180 and -90<=y<=90)
    def test_networklink(self):
        r=ET.fromstring(network_link("https://example.org/kml/wind.kmz",900))
        self.assertEqual(r.find(".//k:refreshInterval",NSMAP).text,"900")
        with self.assertRaises(ValueError):network_link("http://example.org/wind.kmz")
    def test_remote(self):
        root=ROOT/"examples/provider_snapshot"
        class R(io.BytesIO):
            def __init__(self,data,url):super().__init__(data);self.url=url
            def geturl(self):return self.url
        def fake(req,timeout):
            url=req.full_url;p=root/url.split("example.org/")[1]
            return R(p.read_bytes(),url)
        url="https://example.org/manifest.json";m=read_manifest(url,fake)
        s=read_remote_field(url,"wind",m,fake);self.assertEqual(s.field,"wind")
        m["layers"]["wind"]["sha256"]="0"*64
        with self.assertRaises(ValueError):read_remote_field(url,"wind",m,fake)

if __name__=="__main__":unittest.main()
