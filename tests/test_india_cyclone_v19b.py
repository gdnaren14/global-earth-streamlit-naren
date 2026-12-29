import unittest, tempfile, json, io, zipfile, xml.etree.ElementTree as ET
from pathlib import Path
from datetime import datetime,timezone,timedelta
from unittest.mock import patch
from live_engine.landfall_v19a.engine import Land
from live_engine.landfall_v19a.export import NS
from live_engine.india_cyclone_v19b.engine import *
from live_engine.india_cyclone_v19b.snapshot import bundle,load,boundary_download_url,update_tracks,HEADER
from live_engine.india_cyclone_v19b.export import export_track,kmz

T=datetime(2020,5,1,tzinfo=timezone.utc)
D=Path(__file__).resolve().parents[1]/"data/india_cyclone/demo"
def rect(x1,y1,x2,y2):return [[x1,y1],[x2,y1],[x2,y2],[x1,y2],[x1,y1]]
def poly(*rings):return {"type":"Polygon","coordinates":list(rings)}
def feature(name,geom):return {"type":"Feature","properties":{"shapeName":name},"geometry":geom}
def fc(*features):return {"type":"FeatureCollection","features":list(features)}
def fix(lon,h=0,basin="NI",sub="BB",sid="A",kind="observed",issue=None):
    return Point(sid,"TEST",basin,T+timedelta(hours=h),0.,lon,45.,990.,kind,"Fixture",issue,"",None,sub)
def ib(rows):return "SID,NAME,BASIN,SUBBASIN,ISO_TIME,LAT,LON,WMO_WIND,WMO_PRES,WMO_AGENCY,TRACK_TYPE,NATURE\n,,,,,degrees_north,degrees_east,kt,mb,,,\n"+rows
class IndiaTests(unittest.TestCase):
    def setUp(self):
        self.land=PreparedLand(poly(rect(1,-2,3,2)))
        self.states=PreparedLand(state_features(fc(feature("Orissa",poly(rect(1,-2,3,2)))))[0])
    def test_aliases(self):
        self.assertEqual(coastal_name("Orissa"),"Odisha")
        self.assertEqual(coastal_name("Andaman & Nicobar Islands"),"Andaman and Nicobar Islands")
        self.assertIsNone(coastal_name("Delhi"))
    def test_prepared_mask_parity(self):
        obj=poly(rect(-5,-4,5,4),rect(-1,-1,1,1))
        a,b=Land(obj),PreparedLand(obj)
        for i in range(-12,13):
            for j in range(-12,13):self.assertEqual(a.contains(i/2,j/2),b.contains(i/2,j/2))
    def test_state_classified(self):
        rows,raw,skip=analyze([fix(0),fix(2,6)],self.land,self.states)
        self.assertEqual(len(rows),1);self.assertEqual(rows[0]["state"],"Odisha")
        self.assertEqual(rows[0]["coast_group"],"East coast")
        self.assertAlmostEqual(rows[0]["lon"],1.,places=5);self.assertEqual(skip,0)
        self.assertEqual(raw[0].region,"Odisha")
    def test_unresolved(self):
        s=PreparedLand(state_features(fc(feature("Goa",poly(rect(8,-2,9,2)))))[0])
        row=analyze([fix(0),fix(2,6)],self.land,s)[0][0]
        self.assertEqual(row["classification"],"No coastal-state match")
        self.assertEqual(row["coast_group"],"Unresolved")
    def test_ambiguous(self):
        s=PreparedLand(state_features(fc(feature("Goa",poly(rect(1,-2,3,2))),feature("Karnataka",poly(rect(1,-2,3,2)))))[0])
        row=analyze([fix(0),fix(2,6)],self.land,s)[0][0]
        self.assertEqual(row["classification"],"Ambiguous")
        self.assertEqual(row["candidate_states"],"Goa; Karnataka")
        self.assertEqual(sum(x["crossing_events"] for x in state_counts([row])),0)
    def test_no_basin_bridge(self):
        pts=[fix(0),fix(1,3,basin="SI"),fix(2,6)]
        self.assertEqual([len(r) for r in ni_runs(pts)],[1,1])
        self.assertEqual(analyze(pts,self.land,self.states)[0],[])
    def test_gap(self):
        self.assertEqual(analyze([fix(0),fix(2,18)],self.land,self.states)[2],1)
    def test_no_landfall(self):
        self.assertEqual(analyze([fix(-2),fix(0,6)],self.land,self.states)[0],[])
    def test_state_probe_mismatch(self):
        states=PreparedLand(state_features(fc(feature("Odisha",poly(rect(1.02,-2,3,2)))))[0])
        self.assertEqual(analyze([fix(0),fix(2,6)],self.land,states,probe_km=0)[0][0]["classification"],"No coastal-state match")
        self.assertEqual(analyze([fix(0),fix(2,6)],self.land,states,probe_km=5)[0][0]["classification"],"Classified")
    def test_ibtracs_fields(self):
        text=ib("A,T,NI,AS,2020-05-01 00:00:00,0,0,40,990,IMD,main,TS\nA,T,NI,BB,2020-05-01 06:00:00,0,2,,,IMD,provisional,TS\nA,T,NI,BB,2020-05-01 03:00:00,0,1,41,989,IMD,spur,TS\n")
        g,bad=parse(text);p=list(g.values())[0]
        self.assertEqual((len(p),bad),(2,0));self.assertEqual(basin_origin(p),"Arabian Sea")
        self.assertEqual(p[1].subbasin,"BB");self.assertEqual(p[1].track_type,"provisional")
        self.assertIsNone(p[1].wind_kt);self.assertEqual(p[0].agency,"IMD")
        self.assertEqual(parse(normalize(g),"normalized")[0],g)
    def test_empty_active(self):
        self.assertEqual(parse(ib("")),({},0))
        self.assertEqual(parse(HEADER,"normalized"),({},0))
    def test_invalid_conflict(self):
        g,bad=parse(ib("A,T,NI,BB,2020-05-01 00:00:00,0,0,40,990,IMD,main,TS\nA,T,NI,BB,2020-05-01 00:00:00,0,2,40,990,IMD,main,TS\nB,T,NI,BB,2020-05-01 00:00:00,NaN,0,40,990,IMD,main,TS\n"))
        self.assertEqual((g,bad),({},3))
    def test_distinct_forecast_issues(self):
        base="sid,basin,subbasin,time_utc,lat,lon,kind,source,issue_utc\n"
        g,bad=parse(base+"A,NI,AS,2020-05-01T12:00:00Z,0,1,forecast,IMD,2020-05-01T00:00:00Z\nA,NI,AS,2020-05-01T12:00:00Z,0,3,forecast,IMD,2020-05-01T06:00:00Z\nA,NI,AS,2020-05-01T12:00:00Z,0,1,forecast,IMD,2020-05-01T18:00:00Z\n","normalized")
        self.assertEqual((len(g),bad),(2,1));self.assertEqual(summary(g,2020,2020),{})
    def test_month_and_season(self):
        self.assertEqual([season(i) for i in (1,3,6,10)],["Winter (Jan–Feb)","Pre-monsoon (Mar–May)","Monsoon (Jun–Sep)","Post-monsoon (Oct–Dec)"])
        self.assertRaises(ValueError,season,13)
    def test_summary_unique(self):
        g={("A","observed",None):[fix(0),fix(2,6,sub="AS")]}
        xs=list(summary(g,2020,2020).values())
        self.assertEqual(len(xs),1);self.assertEqual(xs[0]["origin"],"Bay of Bengal")
        self.assertEqual(monthly(xs)[4]["tracks"],1)
        self.assertEqual(sum(x["tracks"] for x in season_counts(xs)),1)
        self.assertEqual(summary(g,2020,2020,min_wind=60),{})
    def test_state_count_unique_vs_events(self):
        r=analyze([fix(0),fix(2,6)],self.land,self.states)[0][0]
        stat=next(x for x in state_counts([r,r]) if x["state"]=="Odisha")
        self.assertEqual((stat["crossing_events"],stat["unique_tracks"]),(2,1))
    def test_state_feature_filter(self):
        obj,names=state_features(fc(feature("Orissa",poly(rect(1,-2,3,2))),feature("Delhi",poly(rect(4,-2,5,2)))))
        self.assertEqual(names,["Odisha"]);self.assertEqual(len(obj["features"]),1)
    def test_snapshot_hash_validation(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"x.zip";bundle(p,{"tracks.csv":b"fixture"},{"source":"synthetic"})
            self.assertEqual(load(p,["tracks.csv"])[0]["tracks.csv"],b"fixture")
            with zipfile.ZipFile(p) as z:meta=z.read("metadata.json")
            with zipfile.ZipFile(p,"w") as z:z.writestr("metadata.json",meta);z.writestr("tracks.csv",b"tampered")
            with self.assertRaisesRegex(ValueError,"checksum"):load(p,["tracks.csv"])
    def test_provider_import_mock(self):
        text=ib("A,T,NI,AS,2020-05-01 00:00:00,0,0,40,990,IMD,main,TS\n")
        with tempfile.TemporaryDirectory() as tmp,patch("live_engine.india_cyclone_v19b.snapshot.fetch",return_value=text.encode()):
            m=update_tracks(tmp,"archive")
            self.assertEqual(m["north_indian_tracks"],1)
            g,bad=parse(load(Path(tmp)/"archive.zip",["tracks.csv"])[0]["tracks.csv"].decode(),"normalized")
            self.assertEqual((len(g),bad),(1,0))
    def test_observed_issue_rejected(self):
        head="sid,basin,subbasin,time_utc,lat,lon,kind,source,issue_utc\n"
        self.assertEqual(parse(head+"A,NI,AS,2020-05-01T12:00:00Z,0,1,observed,Fixture,2020-05-01T00:00:00Z\n","normalized"),({},1))
    def test_geometry_provider_mock(self):
        from live_engine.india_cyclone_v19b.snapshot import update_geometry
        metadata={"gjDownloadURL":"https://raw.githubusercontent.com/test/test/main/states.geojson","boundaryLicense":"Fixture only","boundaryID":"TEST"}
        land=json.dumps(poly(rect(1,-2,3,2))).encode()
        states=json.dumps(fc(feature("Odisha",poly(rect(1,-2,3,2))))).encode()
        with tempfile.TemporaryDirectory() as tmp,patch("live_engine.india_cyclone_v19b.snapshot.fetch",side_effect=[land,json.dumps(metadata).encode(),states]):
            result=update_geometry(tmp)
            self.assertEqual(result["recognized_coastal_labels"],["Odisha"])
            self.assertEqual(load(Path(tmp)/"geometry.zip",["land.geojson","states.geojson"])[1]["boundary_license"],"Fixture only")
    def test_bad_url(self):
        with self.assertRaises(ValueError):boundary_download_url({"gjDownloadURL":"http://localhost/data"})
        self.assertEqual(boundary_download_url({"gjDownloadURL":"https://raw.githubusercontent.com/x/y/main/file.geojson"}),"https://raw.githubusercontent.com/x/y/main/file.geojson")
    def test_kmz(self):
        pts=[fix(0),fix(2,6)]
        r=analyze(pts,self.land,self.states)[0]
        k=export_track(pts,r);tree=ET.fromstring(k)
        self.assertEqual(len(tree.findall(".//{"+NS+"}Point")),3)
        self.assertIn(b"Odisha",k)
        with zipfile.ZipFile(io.BytesIO(kmz(k))) as z:self.assertEqual(z.read("doc.kml"),k)
    def test_demo(self):
        g,bad=parse((D/"demo_tracks.csv").read_text(),"normalized");self.assertEqual((len(g),bad),(3,0))
        l=PreparedLand(json.loads((D/"demo_land.geojson").read_text()))
        s=PreparedLand(state_features(json.loads((D/"demo_states.geojson").read_text()))[0])
        rows=[r for t in g.values() for r in analyze(t,l,s)[0]]
        self.assertEqual(len(rows),2);self.assertEqual({r["state"] for r in rows},{"Andhra Pradesh","Maharashtra"})
        self.assertTrue(all(r["kind"]=="synthetic" for r in rows))
if __name__=="__main__":unittest.main()
