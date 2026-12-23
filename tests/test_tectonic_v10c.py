import unittest,json,io,zipfile,xml.etree.ElementTree as ET,math
from unittest.mock import patch
from datetime import datetime,timezone,timedelta
import numpy as np
from live_engine.tectonic_v10c import catalogue,deformation as d,evidence,layers,exports
from live_engine.tectonic_v10a import kml
from live_engine.seismic_v10l import terrain
INSAR=b"longitude,latitude,los_mm,start_utc,end_utc,coherence\n75.5,12.9,-14,2026-01-01T00:00:00Z,2026-02-01T00:00:00Z,0.8\n75.6,12.9,5,2026-01-01T00:00:00Z,2026-02-01T00:00:00Z,\n"
GNSS_HEADER="station,time_utc,latitude,longitude,east_mm,north_mm,up_mm\n"
def gnss_csv():
    rows=[]
    t=datetime(2024,1,1,tzinfo=timezone.utc)
    for delta in (0,100,200,365):
        y=delta/365.2425
        rows.append(f"A,{(t+timedelta(days=delta)).isoformat()},13,75,{2*y},{-3*y},{.5*y}")
    return (GNSS_HEADER+"\n".join(rows)+"\n").encode()
def event(id,dt,lat=13.,lon=75.):return dict(id=id,time=dt,lat=lat,lon=lon,title="Synthetic fixture",source="Synthetic fixture",mag=3.,depth=5.)
class Tests(unittest.TestCase):
    def test_collection_discovery(self):
        with patch.object(catalogue,"request",return_value={"collections":[{"id":"sentinel-1-grd","title":"Sentinel-1 GRD"},{"id":"other","title":"Other"}]}):
            self.assertEqual(catalogue.collections()[0]["id"],"sentinel-1-grd")
    def test_search(self):
        f={"type":"Feature","id":"fixture","collection":"sentinel-1-grd","properties":{"datetime":"2026-01-01T00:00:00Z"},"geometry":{"type":"Polygon","coordinates":[[[74,12],[76,12],[76,14],[74,14],[74,12]]]}}
        obj={"type":"FeatureCollection","features":[f],"links":[{"rel":"next"}]}
        with patch.object(catalogue,"request",return_value=obj) as r:
            v=catalogue.search("sentinel-1-grd",(73,11,79,19),"2026-01-01","2026-01-31")
            self.assertEqual(v["rows"][0]["id"],"fixture");self.assertEqual(len(v["features"]),1);self.assertTrue(v["more"])
            self.assertIn("datetime",r.call_args.args[1])
    def test_bad_bbox(self):
        with self.assertRaises(ValueError):catalogue.search("abc",(79,11,73,19))
    def test_bad_dates(self):
        with self.assertRaises(ValueError):catalogue.search("abc",(73,11,79,19),"2026-02-01","2026-01-01")
    def test_insar(self):
        r=d.insar(INSAR);self.assertEqual(r[0]["los_mm"],-14);self.assertIsNone(r[1]["coherence"])
    def test_insar_coherence(self):
        with self.assertRaises(ValueError):d.insar(INSAR.replace(b"0.8",b"1.2"))
    def test_insar_interval(self):
        with self.assertRaises(ValueError):d.insar(INSAR.replace(b"2026-02-01",b"2025-02-01"))
    def test_duplicate(self):
        with self.assertRaises(ValueError):d.insar(INSAR+INSAR.splitlines()[1]+b"\n")
    def test_los_layers(self):
        ls=layers.los_layers(d.insar(INSAR),"fixture")
        self.assertEqual(sum(len(l["features"]) for l in ls),2)
    def test_gnss(self):
        rows=d.gnss(gnss_csv());v,skip=d.velocities(rows);self.assertEqual(skip,[])
        self.assertAlmostEqual(v[0]["east_mm_yr"],2,places=9);self.assertAlmostEqual(v[0]["north_mm_yr"],-3,places=9)
        self.assertAlmostEqual(v[0]["up_mm_yr"],.5,places=9)
    def test_gnss_short(self):
        self.assertEqual(d.velocities(d.gnss(gnss_csv())[:2])[1],["A"])
    def test_gnss_duplicate(self):
        with self.assertRaises(ValueError):d.gnss(gnss_csv()+gnss_csv().splitlines()[1]+b"\n")
    def test_gnss_vector(self):
        v,_=d.velocities(d.gnss(gnss_csv()));ls=layers.gnss_layers(v,"fixture")
        self.assertEqual(len(ls[1]["features"]),1);self.assertEqual(ls[1]["features"][0]["properties"]["display_km_per_mm_yr"],1.)
    def test_strain_known_gradient(self):
        coords=[(12.5,74.5),(12.5,75.5),(13.5,74.5),(13.5,75.5)]
        vel=[]
        for i,(lat,lon) in enumerate(coords):
            x=(lon-75)*111.195*math.cos(math.radians(13));y=(lat-13)*111.195
            vel.append(dict(station=str(i),lat=lat,lon=lon,east_mm_yr=1+0.02*x+0.03*y,north_mm_yr=2-0.01*x+0.04*y))
        r=d.strain(vel)
        self.assertAlmostEqual(r["exx_microstrain_yr"],.02,places=9);self.assertAlmostEqual(r["eyy_microstrain_yr"],.04,places=9)
        self.assertAlmostEqual(r["exy_microstrain_yr"],.01,places=9);self.assertAlmostEqual(r["rotation_microrad_yr"],-.02,places=9)
    def test_strain_collinear(self):
        with self.assertRaises(ValueError):d.strain([dict(station=str(i),lat=13.,lon=75.+i*.1,east_mm_yr=2.,north_mm_yr=1.) for i in range(4)])
    def test_dem(self):
        raw=b"latitude,longitude,elevation_m\n12,75,100\n12,76,120\n13,75,100\n13,76,120\n"
        y,x,z=d.dem_grid(raw);self.assertEqual(z.shape,(2,2));self.assertEqual(d.terrain_statistics(y,x,z)["median_m"],110)
    def test_dem_missing(self):
        with self.assertRaises(ValueError):d.dem_grid(b"latitude,longitude,elevation_m\n12,75,100\n12,76,120\n13,75,100\n")
    def test_archived_terrain(self):
        y,x,z,meta=terrain.load_terrain();self.assertEqual(z.shape,(81,101));self.assertEqual(meta["provider"],"NOAA NCEI ETOPO 2022 via NOAA ERDDAP")
    def test_historic(self):
        r=evidence.historical(b"event_id,time_utc,latitude,longitude,title,category,reference\nx,2026-01-01T00:00:00Z,13,75,fixture,geology,source\n")
        self.assertEqual(r[0]["category"],"geology")
    def test_fault(self):
        l={"features":[{"geometry":{"type":"LineString","coordinates":[[74,13],[76,13]]},"properties":{"name":"Synthetic line"}}]}
        r=evidence.fault_distance([event("x","2026-01-01T00:00:00Z")],l)
        self.assertEqual(r[0]["nearest_mapped_line"],"Synthetic line");self.assertLess(r[0]["distance_km"],.3)
    def test_water(self):
        self.assertEqual(evidence.water_levels(b"site_id,time_utc,water_level_m,reference\nx,2026-01-01T00:00:00Z,12.5,source\n")[0]["water_level_m"],12.5)
    def test_observation(self):
        self.assertEqual(evidence.observation_records(b"record_id,time_utc,latitude,longitude,record_type,reference\nx,2026-01-01T00:00:00Z,13,75,document,source\n")[0]["id"],"x")
    def test_windows(self):
        ev=[event("before","2026-01-09T00:00:00Z"),event("at","2026-01-10T00:00:00Z"),event("outside","2026-01-12T00:00:00Z")]
        r=evidence.equal_windows(ev,13,75,"2026-01-10T00:00:00Z",2,50,"2026-01-08T00:00:00Z","2026-01-12T00:00:00Z")
        self.assertEqual((r["before_count"],r["after_count"]),(1,1))
    def test_incomplete_windows(self):
        with self.assertRaises(ValueError):evidence.equal_windows([],13,75,"2026-01-10T00:00:00Z",2,50,"2026-01-09T00:00:00Z","2026-01-12T00:00:00Z")
    def test_export(self):
        ls=layers.los_layers(d.insar(INSAR),"fixture")
        data=exports.export(ls,[dict(title="fixture",category="test",reference="source",lat=13,lon=75,time="2026-01-01T00:00:00Z")])
        root=ET.fromstring(data);ns={"k":kml.NS}
        self.assertEqual(len(root.findall(".//k:Placemark",ns)),3);self.assertEqual(len(root.findall(".//k:TimeStamp",ns)),1)
        with zipfile.ZipFile(io.BytesIO(kml.kmz(data))) as z:self.assertEqual(z.read("doc.kml"),data)
if __name__=="__main__":unittest.main()
