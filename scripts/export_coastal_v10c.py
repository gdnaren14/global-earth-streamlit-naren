"""Export authorized imports and on-demand sources independently of Streamlit."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import argparse
from live_engine.coastal_v10c import providers as p,models,gis,exports as x,imerg
from live_engine.coastal_v10a import kml
from live_engine.coastal_v10b import engine as b
def main():
    q=argparse.ArgumentParser();q.add_argument("layer",choices=["basin","discharge","reservoir","dam","flood","tide-surge","imerg-csv","imerg-hdf5","runoff"]);q.add_argument("output",type=Path);q.add_argument("--site",default="Netravati near Mangaluru",choices=list(p.SITES));q.add_argument("--input",type=Path);q.add_argument("--source");q.add_argument("--units");q.add_argument("--level",type=int,default=3,choices=[3,6]);q.add_argument("--lat-path",default="/Grid/lat");q.add_argument("--lon-path",default="/Grid/lon");q.add_argument("--value-path",default="/Grid/precipitation");q.add_argument("--order",default="time,lon,lat",choices=["lat,lon","lon,lat","time,lat,lon","time,lon,lat"]);q.add_argument("--time-index",type=int,default=0);q.add_argument("--bbox",nargs=4,type=float,default=[67,7,98,36]);q.add_argument("--stride",type=int,default=3);q.add_argument("--confirmed-provider-terms",action="store_true");q.add_argument("--confirmed-compatible-datum",action="store_true");a=q.parse_args();y,z=p.SITES[a.site]
    if a.layer=="basin":
        if not a.confirmed_provider_terms:q.error("Review HydroBASINS source terms first")
        f,src=p.basin_source(a.level);f=gis.basin_membership(f,y,z)
        if not f:raise ValueError("No matching basin")
        raw=x.polygon_kmz(f,"Matched provider basin polygons",src+"; Lehner & Grill (2013)")
    elif a.layer=="discharge":
        obj=p.discharge([(a.site,y,z)],7,0);raw=x.samples(p.rows(obj),"Provider modeled discharge","river_discharge","m³/s","Not an observed gauge; "+obj["retrieved"],lat="grid_lat",lon="grid_lon",stamp="valid_utc",label="site")
    else:
        if not a.input:q.error("--input required")
        data=a.input.read_bytes()
        if a.layer=="reservoir":raw=x.samples(models.reservoir(data),"Imported reservoir observations","level_m","m","See original authorized source and datum in CSV; no mixed-datum comparisons",stamp="time_utc",label="site")
        elif a.layer=="dam":raw=kml.kmz([dict(lat=r.lat,lon=r.lon,label=r.name,detail=r.source) for r in models.dam_points(data).itertuples()],title="Imported dam points",include_coast=False)
        elif a.layer=="flood":
            if not a.source:q.error("--source (dates and classification) required")
            raw=x.polygon_kmz(gis.polygons_of(gis.flood_polygon(data)),"Imported inundation",a.source)
        elif a.layer=="tide-surge":
            if not a.confirmed_compatible_datum:q.error("Confirm co-located compatible tide/surge references")
            raw=x.samples(models.tide_surge(data),"External still-water point arithmetic","still_water_estimate_m","m","Not coupled hydrodynamic model; see CSV metadata",stamp="time_utc")
        elif a.layer=="imerg-hdf5":
            if not a.source:q.error("--source (date/product) required")
            df,unit=imerg.parse(data,a.lat_path,a.lon_path,a.value_path,a.order,a.time_index,a.bbox,a.stride,a.units)
            raw=x.samples(df,"Imported numerical HDF5 / NetCDF4 rainfall","precipitation",unit,a.source)
        elif a.layer=="imerg-csv":
            if not a.source or not a.units:q.error("--source (date/product) and --units required")
            df=b.numeric_csv(data,"precipitation")
            if (df.precipitation.dropna()<0).any():raise ValueError("Negative rainfall")
            raw=x.samples(df,"Imported numerical rainfall","precipitation",a.units,a.source)
        else:
            if not a.source:q.error("--source required")
            df=models.simulate(models.rainfall(data).rain_mm,250,80,48,3,2).assign(lat=y,lon=z)
            df["label"]=df.day.map(lambda v:f"Scenario day {v}")
            raw=x.samples(df,"Reference runoff; fixed teaching parameters","discharge_m3s","m³/s","Uncalibrated scenario, not forecast; "+a.source,label="label")
    a.output.write_bytes(raw);print(a.output)
if __name__=="__main__":main()
