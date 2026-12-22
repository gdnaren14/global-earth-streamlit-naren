import io,json,unittest,zipfile,xml.etree.ElementTree as ET
import numpy as np
from PIL import Image
from live_engine.seismic_v10l.terrain import *
from live_engine.seismic_v10l.research import *
from live_engine.seismic_v10l.kml import terrain_kmz,depths_kml,NS

class TerrainTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lat,cls.lon,cls.z,cls.meta=load_terrain()
        cls.raw=TERRAIN.read_bytes()
    def test_shape(self):self.assertEqual(self.z.shape,(81,101))
    def test_cells(self):self.assertEqual(self.z.size,8181)
    def test_valid(self):self.assertTrue(np.isfinite(self.z).all())
    def test_range(self):self.assertTrue(self.z.min()<0<self.z.max())
    def test_sha(self):self.assertEqual(sha(self.raw),self.meta["sha256"])
    def test_url(self):self.assertEqual(self.meta["source_url"],URL)
    def test_lat_spacing(self):np.testing.assert_allclose(np.diff(self.lat),.05,atol=1e-7)
    def test_lon_spacing(self):np.testing.assert_allclose(np.diff(self.lon),.05,atol=1e-7)
    def test_lat_start(self):self.assertAlmostEqual(self.lat[0],11.50833333)
    def test_lon_start(self):self.assertAlmostEqual(self.lon[0],73.50833333)
    def test_extent(self):
        w,e,s,n=edges(self.lat,self.lon);self.assertAlmostEqual(e-w,5.05);self.assertAlmostEqual(n-s,4.05)
    def test_transect_first(self):
        y,x,h=transect(self.lat,self.lon,self.z,self.lat[0]);self.assertEqual(y,self.lat[0]);np.testing.assert_array_equal(h,self.z[0]);self.assertEqual(x[0],0)
    def test_transect_last(self):
        y,x,h=transect(self.lat,self.lon,self.z,self.lat[-1]);np.testing.assert_array_equal(h,self.z[-1]);self.assertTrue(np.all(np.diff(x)>0))
    def test_transect_nearest(self):self.assertAlmostEqual(transect(self.lat,self.lon,self.z,13)[0],13.00833333)
    def test_transect_below(self):
        with self.assertRaises(ValueError):transect(self.lat,self.lon,self.z,11)
    def test_transect_above(self):
        with self.assertRaises(ValueError):transect(self.lat,self.lon,self.z,16)
    def test_transect_nan(self):
        with self.assertRaises(ValueError):transect(self.lat,self.lon,self.z,float("nan"))
    def test_norm(self):self.assertEqual(norm_for(self.z)(0),.5)
    def test_invalid_header(self):
        with self.assertRaises(ValueError):parse_terrain(self.raw.replace(b"latitude,longitude,z",b"lat,lon,z",1))
    def test_incomplete(self):
        with self.assertRaises(ValueError):parse_terrain(b"\n".join(self.raw.splitlines()[:-1]))
    def test_duplicate(self):
        with self.assertRaises(ValueError):parse_terrain(self.raw+b"\n"+self.raw.splitlines()[2]+b"\n")
    def test_empty(self):
        with self.assertRaises(ValueError):parse_terrain(b"")
    def test_units(self):
        with self.assertRaises(ValueError):parse_terrain(self.raw.replace(b"degrees_east,meters",b"degrees_east,feet",1))
    def test_oversize(self):
        with self.assertRaises(ValueError):parse_terrain(b"x"*2000001)

class ResearchTests(unittest.TestCase):
    def test_archive(self):self.assertEqual(len(events()[1]),8)
    def test_depths(self):self.assertEqual(len(depth_rows(events()[1])),8)
    def test_depth_window(self):self.assertEqual(depth_rows(events()[1],0,1,0,1),[])
    def test_bad_window(self):
        with self.assertRaises(ValueError):depth_rows([],81,72)
    def test_unknown_depth(self):self.assertEqual(depth_rows([dict(lon=75,lat=13,depth_km=None)]),[])
    def test_historical_wave(self):
        t=historic_waveform();self.assertEqual(len(t.data),4800);self.assertEqual(t.stats.sampling_rate,40)
    def test_wave_means(self):self.assertEqual(descriptors([0,2])["mean_raw"],1)
    def test_wave_rms(self):self.assertEqual(descriptors([0,2])["centered_rms_raw"],1)
    def test_wave_pp(self):self.assertEqual(descriptors([0,2])["peak_to_peak_raw"],2)
    def test_wave_invalid(self):
        with self.assertRaises(ValueError):descriptors([float("inf")])
    def test_wave_2d(self):
        with self.assertRaises(ValueError):descriptors([[1,2]])
    def test_wave_empty(self):
        with self.assertRaises(ValueError):descriptors([])
    def test_demo(self):self.assertEqual(len(load_demo()),45)
    def test_gnss_first(self):
        r=relative_gnss(load_demo())[0];self.assertEqual(r["horizontal_delta_mm"],0);self.assertEqual(r["up_delta_mm"],0)
    def test_gnss_vector(self):
        raw=b"time_utc,east_mm,north_mm,up_mm\n2025-01-02T00:00:00Z,4,6,5\n2025-01-01T00:00:00Z,1,2,2\n"
        r=relative_gnss(parse_gnss(raw))[-1];self.assertEqual(r["horizontal_delta_mm"],5);self.assertEqual(r["up_delta_mm"],3)
    def test_gnss_format(self):
        with self.assertRaises(ValueError):parse_gnss(b"time,e,n,u\n")
    def test_gnss_duplicate(self):
        with self.assertRaises(ValueError):parse_gnss(b"time_utc,east_mm,north_mm,up_mm\n2025-01-01T00:00:00Z,1,2,3\n2025-01-01T00:00:00Z,2,3,4")
    def test_gnss_naive(self):
        with self.assertRaises(ValueError):parse_gnss(b"time_utc,east_mm,north_mm,up_mm\n2025-01-01T00:00:00,1,2,3\n2025-01-02T00:00:00Z,2,3,4")
    def test_gnss_nan(self):
        with self.assertRaises(ValueError):parse_gnss(b"time_utc,east_mm,north_mm,up_mm\n2025-01-01T00:00:00Z,nan,2,3")
    def test_gnss_single(self):
        with self.assertRaises(ValueError):parse_gnss(b"time_utc,east_mm,north_mm,up_mm\n2025-01-01T00:00:00Z,1,2,3")
    def test_gnss_large(self):
        with self.assertRaises(ValueError):parse_gnss(b"x"*1000001)
    def test_crust_min(self):self.assertEqual(conceptual_layers(20)[-1][1],20)
    def test_crust_max(self):self.assertEqual(conceptual_layers(60)[-1][1],60)
    def test_crust_bad(self):
        with self.assertRaises(ValueError):conceptual_layers(100)

class ExportTests(unittest.TestCase):
    def test_kmz(self):
        with zipfile.ZipFile(io.BytesIO(terrain_kmz())) as f:self.assertIsNone(f.testzip());self.assertEqual(set(f.namelist()),{"doc.kml","terrain_overlay.png"})
    def test_overlay_size(self):
        with zipfile.ZipFile(io.BytesIO(terrain_kmz())) as f:
            with Image.open(io.BytesIO(f.read("terrain_overlay.png"))) as im:self.assertEqual(im.size,(101,81))
    def test_overlay_bounds(self):
        with zipfile.ZipFile(io.BytesIO(terrain_kmz())) as f:
            r=ET.fromstring(f.read("doc.kml"));b=r.find(f".//{{{NS}}}LatLonBox")
            w,e,s,n=edges(*load_terrain()[:2]);self.assertAlmostEqual(float(b.find(f"{{{NS}}}north").text),n);self.assertAlmostEqual(float(b.find(f"{{{NS}}}west").text),w)
    def test_overlay_orientation(self):
        with zipfile.ZipFile(io.BytesIO(terrain_kmz())) as f:
            im=np.array(Image.open(io.BytesIO(f.read("terrain_overlay.png"))))
        from matplotlib import colormaps
        z=load_terrain()[2];expected=colormaps["terrain"](norm_for(z)(z),bytes=True)
        np.testing.assert_array_equal(im,np.flipud(expected))
    def test_catalogue_placemarks(self):self.assertEqual(len(ET.fromstring(depths_kml()).findall(f".//{{{NS}}}Placemark")),8)
    def test_clamp_to_ground(self):
        root=ET.fromstring(depths_kml());self.assertTrue(all(x.text=="clampToGround" for x in root.findall(f".//{{{NS}}}altitudeMode")))
    def test_local_exports(self):
        dest=ROOT/"google_earth/seismic_v10l"
        with zipfile.ZipFile(dest/"terrain_overlay.kmz") as z:self.assertIsNone(z.testzip())
        self.assertEqual((dest/"regional_historical_depths.kml").read_bytes(),depths_kml())

if __name__=="__main__":unittest.main()
