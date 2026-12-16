"""Explicit reference physics and educational scenarios; no hazard prediction."""
import math,csv,io
from datetime import datetime
import numpy as np
from .geophys_sources import Grid,point_grid,utc,coordinate,scalar

R_KM=6371.0088
G=9.80665
WMM_SOURCE="NOAA NCEI/BGS World Magnetic Model 2025; pyGeoMag 1.1.0"
WMM_FIELDS={"total intensity (nT)":("f","nT"),"horizontal intensity (nT)":("h","nT"),
            "declination (°)":("d","°"),"inclination (°)":("i","°"),
            "north component (nT)":("x","nT"),"east component (nT)":("y","nT"),"vertical component (nT)":("z","nT")}

def axes(step):
    if step<=0 or 180%step or 360%step:raise ValueError("Step must divide 180°")
    return np.arange(-90+step/2,90,step),np.arange(-180+step/2,180,step)

def sample(grid,lon,lat):
    """Nearest native sample, periodic longitude, no extrapolation outside half-cell edges."""
    g=grid.validate();dx=g.lon[1]-g.lon[0];dy=g.lat[1]-g.lat[0]
    x,y=np.broadcast_arrays(np.asarray(lon,float),np.asarray(lat,float))
    valid=np.isfinite(x)&np.isfinite(y)&(y>=-90)&(y<=90)
    xx=np.where(valid,x,0);yy=np.where(valid,y,0)
    i=np.floor(((xx-g.lon[0]+dx/2)%360)/dx).astype(int)%len(g.lon)
    j=np.floor((yy-g.lat[0]+dy/2)/dy).astype(int)
    valid&=(j>=0)&(j<len(g.lat))
    return np.where(valid,g.values[np.clip(j,0,len(g.lat)-1),i],np.nan)

def normal_gravity(lat):
    """WGS84 Somigliana normal gravity on the reference ellipsoid (h=0)."""
    lat=np.asarray(lat,float)
    if not np.isfinite(lat).all() or np.any(abs(lat)>90):raise ValueError("Latitude out of range")
    sin2=np.sin(np.deg2rad(lat))**2
    return 9.7803253359*(1+0.00193185265241*sin2)/np.sqrt(1-0.00669437999013*sin2)

def gravity_grid(step=2):
    lat,lon=axes(step)
    values=np.broadcast_to(normal_gravity(lat)[:,None],(len(lat),len(lon))).copy()
    return Grid(lat,lon,values,"m/s²").validate()

def wmm_grid(year=2026.0,field="total intensity (nT)",alt_km=0.0,step=5):
    """WMM2025 spherical harmonic model, ellipsoid altitude in km; not real-time sensor values."""
    from pygeomag import GeoMag
    if not 2025<=year<2030 or not 0<=alt_km<=850 or field not in WMM_FIELDS:
        raise ValueError("WMM2025 valid 2025.0–2029.999; altitude 0–850 km")
    lat,lon=axes(step);a=np.empty((len(lat),len(lon)))
    attribute,unit=WMM_FIELDS[field];model=GeoMag(base_year=2025)
    for j,y in enumerate(lat):
        for i,x in enumerate(lon):
            r=model.calculate(glat=float(y),glon=float(x),alt=float(alt_km),time=float(year))
            # Declination is unreliable in magnetic blackout regions.
            a[j,i]=np.nan if attribute=="d" and r.h<2000 else getattr(r,attribute)
    return Grid(lat,lon,a,unit).validate()

def seismic_density(rows,min_magnitude=2.5,step=10):
    lat,lon=axes(step);le=np.arange(-90,90+step,step);xe=np.arange(-180,180+step,step)
    selected=[r for r in rows if r["magnitude"] is not None and r["magnitude"]>=min_magnitude]
    count=np.histogram2d([r["lat"] for r in selected],[((r["lon"]+180)%360)-180 for r in selected],bins=(le,xe))[0]
    area=(R_KM**2*np.deg2rad(step)*np.diff(np.sin(np.deg2rad(le))))[:,None]
    return Grid(lat,lon,count/area*1e6,"events / 10⁶ km²").validate(),len(selected)

def xyz(lon,lat):
    coordinate(lon,lat);a,b=np.deg2rad([lon,lat])
    return np.array([np.cos(b)*np.cos(a),np.cos(b)*np.sin(a),np.sin(b)])

def rotate_point(lon,lat,pole_lon,pole_lat,angle_deg):
    """Rodrigues rotation about a chosen Euler pole on a sphere."""
    if not math.isfinite(angle_deg):raise ValueError("Invalid angle")
    r,p=xyz(lon,lat),xyz(pole_lon,pole_lat);a=np.deg2rad(angle_deg)
    q=r*np.cos(a)+np.cross(p,r)*np.sin(a)+p*np.dot(p,r)*(1-np.cos(a))
    return float(np.rad2deg(np.arctan2(q[1],q[0]))),float(np.rad2deg(np.arctan2(q[2],np.hypot(q[0],q[1]))))

def drift_track(lon,lat,pole_lon,pole_lat,rate_deg_myr,years_myr,n=101):
    if not math.isfinite(rate_deg_myr) or not math.isfinite(years_myr) or not -5<=rate_deg_myr<=5 or not -100<=years_myr<=100 or not 2<=n<=1001:
        raise ValueError("Invalid educational rotation parameters")
    return [{"myr":float(t),"lon":x,"lat":y} for t in np.linspace(0,years_myr,n)
            for x,y in [rotate_point(lon,lat,pole_lon,pole_lat,t*rate_deg_myr)]]

def tsunami_speed(depth_m):
    if not math.isfinite(depth_m) or not 1<=depth_m<=12000:raise ValueError("Depth must be 1–12000 m")
    return math.sqrt(G*depth_m)

def tsunami_curve(depth_m,max_km=5000):
    """Travel distance vs time in a uniform-depth, unbounded ocean. No Earth routes or arrival forecast."""
    if not math.isfinite(max_km) or not 1<=max_km<=15000:raise ValueError("Invalid distance")
    speed=tsunami_speed(depth_m);dist=np.linspace(0,max_km,101)
    return dist,dist*1000/speed/3600

def geothermal_profile(surface_c=15,gradient_c_km=25,conductivity=2.5,depth_km=5):
    """Linear conductive thermal profile with constant conductivity; idealized scenario."""
    if not all(map(math.isfinite,[surface_c,gradient_c_km,conductivity,depth_km])) or not -50<=surface_c<=70 or not 0<=gradient_c_km<=200 or not 0.1<=conductivity<=15 or not 0.1<=depth_km<=10:
        raise ValueError("Scenario parameters out of range")
    depth=np.linspace(0,depth_km,101);temp=surface_c+gradient_c_km*depth
    # W m^-1 K^-1 * K/km = mW m^-2 numerically.
    return depth,temp,conductivity*gradient_c_km

def heatflow_csv(raw,reference):
    """User-supplied station values only; anomaly relative to explicitly selected baseline."""
    if not 0<=reference<=100000:raise ValueError("Invalid reference heat flow")
    if len(raw)>2_000_000:raise ValueError("CSV exceeds 2 MB")
    reader=csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))
    if reader.fieldnames!=["station","longitude","latitude","heat_flow_mw_m2"]:
        raise ValueError("Expected station,longitude,latitude,heat_flow_mw_m2")
    rows=[]
    for r in reader:
        if len(rows)>=10000:raise ValueError("Too many stations")
        x,y=coordinate(r["longitude"],r["latitude"]);q=scalar(r["heat_flow_mw_m2"])
        if q is None or not 0<=q<=100000:raise ValueError("Invalid heat flow")
        rows.append({"name":r["station"],"lon":x,"lat":y,"heat_flow_mw_m2":q,"anomaly_mw_m2":q-reference})
    if not rows:raise ValueError("No stations")
    return rows

def tec_csv(raw,stamp,source):
    """Prepared WGS84 globally periodic rectilinear TECU nodes; user source not authenticated."""
    when=utc(stamp)
    if not source.strip() or len(source)>200:raise ValueError("Require source citation")
    if len(raw)>8_000_000:raise ValueError("TEC CSV exceeds 8 MB")
    r=csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))
    if r.fieldnames!=["longitude","latitude","tec_tecu"]:raise ValueError("Expected longitude,latitude,tec_tecu")
    pts=[]
    for row in r:
        if len(pts)>=300000:raise ValueError("Too many TEC nodes")
        pts.append((float(row["longitude"]),float(row["latitude"]),row["tec_tecu"]))
    grid=point_grid(pts,"TECU",(0,2000))
    return grid,{"kind":"user_supplied_unverified","source":source,"valid_time":when,"note":"User-supplied numerical grid; source not independently verified."}

def split_line(points):
    """Split antimeridian crossings using linearly interpolated seam latitude."""
    if not points:return []
    result=[];current=[tuple(points[0])]
    for a,b in zip(points,points[1:]):
        x,y=a;u,v=b;diff=u-x
        if abs(diff)<=180:current.append((u,v));continue
        adjusted=u-360 if diff>180 else u+360
        seam=-180 if diff>180 else 180
        denom=adjusted-x
        frac=(seam-x)/denom if abs(denom)>1e-12 else 0
        cross=y+frac*(v-y)
        current.append((seam,cross));result.append(current)
        current=[(-seam,cross),(u,v)]
    result.append(current)
    return [v for v in result if len(v)>=2]
