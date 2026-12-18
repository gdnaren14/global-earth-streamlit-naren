"""Copernicus Marine global physics daily product catalogue."""
from dataclasses import dataclass
PRODUCT_ID="GLOBAL_ANALYSISFORECAST_PHY_001_024"
SOURCE="https://data.marine.copernicus.eu/product/"+PRODUCT_ID
DATASETS={
 "temperature":("cmems_mod_glo_phy-thetao_anfc_0.083deg_P1D-m",("thetao",)),
 "salinity":("cmems_mod_glo_phy-so_anfc_0.083deg_P1D-m",("so",)),
 "currents":("cmems_mod_glo_phy-cur_anfc_0.083deg_P1D-m",("uo","vo")),
 "surface":("cmems_mod_glo_phy_anfc_0.083deg_P1D-m",("zos","mlotst","siconc")),
}
DEPTHS=(10,50,100,200)
@dataclass(frozen=True)
class OceanField:
    label:str
    unit:str
    group:str
    variable:str
    depth_target:float|None
    limits:tuple
FIELDS={
 "ocean_sst":OceanField("Near-surface ocean potential temperature","°C","temperature","thetao",0,(-2,35)),
 "ocean_sss":OceanField("Near-surface practical salinity","PSU","salinity","so",0,(25,40)),
 "ocean_u":OceanField("Near-surface eastward current","m/s","currents","uo",0,(-1.5,1.5)),
 "ocean_v":OceanField("Near-surface northward current","m/s","currents","vo",0,(-1.5,1.5)),
 "ocean_speed":OceanField("Near-surface horizontal current speed","m/s","currents","hypot(uo,vo)",0,(0,2)),
 "ocean_ssh":OceanField("Sea surface height above geoid","m","surface","zos",None,(-2,2)),
 "ocean_mld":OceanField("Ocean mixed-layer thickness (sigma-theta criterion)","m","surface","mlotst",None,(0,300)),
 "ocean_ice":OceanField("Sea ice area concentration","%","surface","siconc",None,(0,100)),
}
for d in DEPTHS:
    FIELDS[f"ocean_thetao_{d}m"]=OceanField(f"Ocean potential temperature near {d} m","°C","temperature","thetao",d,(-2,35))
    FIELDS[f"ocean_so_{d}m"]=OceanField(f"Ocean practical salinity near {d} m","PSU","salinity","so",d,(25,40))
OCEAN_FIELDS=tuple(FIELDS)
TEMPERATURE_FIELDS=("ocean_sst",)+tuple(f"ocean_thetao_{d}m" for d in DEPTHS)
SALINITY_FIELDS=("ocean_sss",)+tuple(f"ocean_so_{d}m" for d in DEPTHS)
LEGACY_FIELDS=("ocean_u","ocean_v","ocean_speed")
def interpretation(key):
    x=FIELDS[key]
    if x.depth_target is not None:
        note="Nearest available model depth; not skin temperature or a point observation." if x.group=="temperature" else "Nearest available model depth; not a point observation."
        if x.group=="currents":note+=" Frozen daily mean flow; not a navigation or trajectory forecast."
        return note
    if key=="ocean_ice":return "Sea ice area fraction expressed as percent; not ice thickness or navigational clearance."
    if key=="ocean_ssh":return "Model sea surface height referenced to geoid, not tide-gauge level or storm-surge prediction."
    return "Model mixed-layer thickness based on the provider sigma-theta definition; not ocean floor depth."
