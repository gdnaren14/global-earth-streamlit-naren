"""Export authorized basin, storm history, district, model points or flood data to Google Earth Pro."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import argparse
from live_engine.coastal_v10b import engine as e,exports as x
from live_engine.coastal_v10a import kml
def main():
 p=argparse.ArgumentParser();p.add_argument("layer",choices=["basins","districts","cyclones","water","forecast","flood-import","surge-import"]);p.add_argument("output",type=Path);p.add_argument("--region",default="Asia",choices=list(e.BASIN_REGIONS));p.add_argument("--confirmed-provider-terms",action="store_true");p.add_argument("--input",type=Path);p.add_argument("--source");p.add_argument("--lat",type=float,default=12.91);p.add_argument("--lon",type=float,default=74.4)
 a=p.parse_args();ext=e.REGIONS["India & northern Indian Ocean"]
 if a.layer=="basins":
  if not a.confirmed_provider_terms:p.error("Review HydroBASINS license and use --confirmed-provider-terms")
  f,src=e.fetch_basins(a.region);b=x.polygon_kmz(f,"HydroBASINS level 3 "+a.region,src+" • Lehner and Grill (2013) • hydrosheds.org")
 elif a.layer=="districts":
  f=e.near_coast_districts(e.geometries((e.DATA/"india_adm2_simplified.geojson").read_bytes()));b=x.polygon_kmz(f,"Coastal district proximity candidates","geoBoundaries gbOpen / Pathways Data Pvt. Ltd. / lgdirectory.gov.in, 2021 representation. ODbL 1.0 https://opendatacommons.org/licenses/odbl/1-0/; proximity screen only; not official.")
 elif a.layer=="cyclones":
  tracks,_=e.track_data((e.DATA/"ibtracs_NI_2015_2024.csv").read_bytes());rows,_,_=e.crossing_history(tracks,(2020,2024),ext)
  pts=[dict(lat=r["lat"],lon=r["lon"],label=r["name"]+" estimated crossing",detail="IBTrACS historical best track; geometry-derived transition; not official landfall",time=r["time"]) for r in rows]
  b=kml.kmz(pts,title="Estimated historical crossings, 2020–2024",scale=50)
 elif a.layer=="water":
  r=e.water_level(a.lat,a.lon);b=kml.kmz(kml.series_points(r,"sea_level_height_msl"),title="Combined modeled water level — not surge-only")
 elif a.layer=="forecast":
  d,u,src,ret=e.weather_grid(ext,"precipitation")
  b=kml.kmz([dict(lat=r.lat,lon=r.lon,label=f"{r.value:.2f} {u}",detail=f"{src}; retrieved {ret}",time=r.time) for r in d.dropna(subset=["value"]).itertuples()],title="Model precipitation samples")
 elif a.layer=="surge-import":
  if not a.input:p.error("--input CSV required")
  f=e.surge_import(a.input.read_bytes());b=kml.kmz([dict(lat=r.lat,lon=r.lon,label=f"{r.surge_m:.2f} m",detail=f"Imported surge model; {r.source}; {r.vertical_reference}",time=r.time_utc.isoformat()) for r in f.itertuples()],title="User-supplied surge model")
 else:
  if not a.input or not a.source:p.error("--input GeoJSON and --source (including valid date) required")
  b=x.polygon_kmz(e.geometries(a.input.read_bytes()),"User-supplied inundation extent",a.source)
 a.output.write_bytes(b);print(a.output)
if __name__=="__main__":main()
