"""NASA SPDF hourly low-resolution OMNI2 archive: one record per hour, not a map."""
from datetime import datetime,timedelta,timezone
from pathlib import Path
from urllib.request import Request,urlopen
import calendar,csv,hashlib,io,json,math,os,tempfile,zipfile
ROOT=Path(__file__).resolve().parents[1]
ARCHIVE=ROOT/"data/space_radiation/omni"
BASE="https://spdf.gsfc.nasa.gov/pub/data/omni/low_res_omni/"
DOCS="https://omniweb.gsfc.nasa.gov/html/ow_data.html"
LIMIT=5_000_000

# OMNI hourly ASCII word numbers (one-based), fill sentinel, units, type.
# 55-word base format is used by actual 2024/2026 files. Optional trailing
# Lyman-alpha and QI words in newer documentation are not used here.
SPECS={
    "imf_spacecraft_id":(5,99,"ID",int),
    "plasma_spacecraft_id":(6,99,"ID",int),
    "imf_sample_count":(7,999,"count",int),
    "plasma_sample_count":(8,999,"count",int),
    "b_scalar_nt":(9,999.9,"nT",float),
    "b_vector_mag_nt":(10,999.9,"nT",float),
    "bx_gse_nt":(13,999.9,"nT",float),
    "by_gse_nt":(14,999.9,"nT",float),
    "bz_gse_nt":(15,999.9,"nT",float),
    "by_gsm_nt":(16,999.9,"nT",float),
    "bz_gsm_nt":(17,999.9,"nT",float),
    "proton_temperature_k":(23,9999999,"K",float),
    "proton_density_cm3":(24,999.9,"cm⁻³",float),
    "speed_kms":(25,9999,"km/s",float),
    "flow_phi_deg":(26,999.9,"°",float),
    "flow_theta_deg":(27,999.9,"°",float),
    "alpha_proton_ratio":(28,9.999,"ratio",float),
    "pressure_npa":(29,99.99,"nPa",float),
    "electric_field_mvm":(36,999.99,"mV/m",float),
    "plasma_beta":(37,999.99,"dimensionless",float),
    "alfven_mach":(38,999.9,"dimensionless",float),
    "kp10":(39,99,"Kp × 10",int),
    "dst_nt":(41,99999,"nT",int),
    "ae_nt":(42,9999,"nT",int),
    "ap":(50,999,"index",int),
    "f107_sfu":(51,999.9,"sfu",float),
    "al_nt":(53,99999,"nT",int),
    "au_nt":(54,99999,"nT",int),
    "magnetosonic_mach":(55,99.9,"dimensionless",float),
}
DERIVED={"vx_gse_kms":"km/s","vy_gse_kms":"km/s","vz_gse_kms":"km/s","kp":"index"}
UNITS={k:v[2] for k,v in SPECS.items()}|DERIVED
MEASUREMENTS=tuple(k for k in SPECS if k not in ("imf_spacecraft_id","plasma_spacecraft_id","imf_sample_count","plasma_sample_count"))
GROUPS={"Solar wind":("speed_kms","proton_density_cm3","proton_temperature_k","pressure_npa","vx_gse_kms","vy_gse_kms","vz_gse_kms"),
        "Magnetic field":("b_scalar_nt","b_vector_mag_nt","bx_gse_nt","by_gse_nt","bz_gse_nt","by_gsm_nt","bz_gsm_nt","electric_field_mvm"),
        "Geomagnetic indices":("kp","dst_nt","ae_nt","ap","al_nt","au_nt","f107_sfu"),
        "Plasma":("proton_temperature_k","alpha_proton_ratio","plasma_beta","alfven_mach","magnetosonic_mach")}
def year_url(year):
    if not isinstance(year,int) or isinstance(year,bool) or not 1963<=year<=datetime.now(timezone.utc).year:
        raise ValueError("Choose a year within 1963 to the current UTC year")
    return BASE+f"omni2_{year}.dat"

def download(year):
    url=year_url(year)
    with urlopen(Request(url,headers={"User-Agent":"GlobalEarthDigitalTwin/1.0C"}),timeout=45) as r:
        if not r.geturl().startswith(BASE):raise ValueError("Unexpected provider redirect")
        raw=r.read(LIMIT+1)
    if len(raw)>LIMIT:raise ValueError("Response too large")
    return raw

def timestamp(year,doy,hour):
    if not 1<=doy<=365+calendar.isleap(year) or not 0<=hour<24:
        raise ValueError("Invalid OMNI day-of-year or hour")
    return datetime(year,1,1,tzinfo=timezone.utc)+timedelta(days=doy-1,hours=hour)

def iso(t):
    return t.isoformat().replace("+00:00","Z")

def convert_token(tok,fill,typ):
    v=float(tok)
    if not math.isfinite(v):raise ValueError("Non-finite non-fill value")
    if v==fill:return None
    if typ is int:
        if not v.is_integer(): raise ValueError("Noninteger OMNI index")
        return int(v)
    return v

def velocity(speed,phi,theta):
    if speed is None or phi is None or theta is None:return (None,None,None)
    p,t=map(math.radians,(phi,theta))
    return (-speed*math.cos(t)*math.cos(p),speed*math.cos(t)*math.sin(p),speed*math.sin(t))

def parse(raw,year):
    """Reject malformed or out-of-order data; retain gaps as null, including placeholders."""
    year_url(year)
    rows=[];all_missing=0;seen=set();prev=None;widths=set()
    for n,line in enumerate(raw.decode("ascii").splitlines(),1):
        if not line.strip():continue
        a=line.split()
        if len(a) not in (55,56,57):raise ValueError(f"Line {n}: unexpected column count {len(a)}")
        widths.add(len(a))
        if len(widths)>1:raise ValueError("Inconsistent format widths")
        y,d,h=map(int,a[:3])
        if y!=year:raise ValueError(f"Line {n}: year mismatch")
        t=timestamp(y,d,h)
        if t in seen or (prev and t<=prev):raise ValueError("Duplicate or nonmonotonic hour")
        seen.add(t);prev=t
        r={"timestamp":iso(t)}
        for key,(word,fill,unit,typ) in SPECS.items():
            v=convert_token(a[word-1],fill,typ)
            if v is not None and key in ("speed_kms","proton_density_cm3","proton_temperature_k","pressure_npa","b_scalar_nt","b_vector_mag_nt","alpha_proton_ratio","plasma_beta","alfven_mach","magnetosonic_mach") and v<0:
                raise ValueError(f"Negative nonnegative field {key} at line {n}")
            if v is not None and key=="flow_theta_deg" and abs(v)>90:raise ValueError("Invalid flow latitude")
            if v is not None and key=="flow_phi_deg" and abs(v)>360:raise ValueError("Invalid flow longitude")
            if v is not None and key=="kp10" and (v<0 or v>90 or v%10 not in (0,3,7)):raise ValueError("Invalid Kp encoding")
            r[key]=v
        r["vx_gse_kms"],r["vy_gse_kms"],r["vz_gse_kms"]=velocity(r["speed_kms"],r["flow_phi_deg"],r["flow_theta_deg"])
        r["kp"]=None if r["kp10"] is None else r["kp10"]/10
        if all(r[k] is None for k in MEASUREMENTS):
            all_missing+=1
        rows.append(r)
    if not rows or all_missing==len(rows): raise ValueError("No usable measurements")
    # Annual files can contain placeholder records; retain raw rows, not fake values.
    return rows,{"source_rows":len(rows),"fill_only_hours":all_missing,"hours_with_measurements":len(rows)-all_missing,
                 "missing_hour_records":(365+calendar.isleap(year))*24-len(rows),"source_columns":next(iter(widths))}
def coverage(rows):
    result={}
    for k in UNITS:
        rr=[r for r in rows if r[k] is not None]
        result[k]={"valid_hours":len(rr),"first_utc":rr[0]["timestamp"] if rr else None,
                   "last_utc":rr[-1]["timestamp"] if rr else None}
    return result
def build(raw,year,retrieved=None):
    rows,stats=parse(raw,year)
    meta={"provider":"NASA SPDF OMNI2","source_url":year_url(year),"year":year,"resolution":"1 hour",
          "retrieved_utc":retrieved or iso(datetime.now(timezone.utc)),
          "raw_sha256":hashlib.sha256(raw).hexdigest(),"stats":stats,"coverage":coverage(rows),
          "units":UNITS,"note":"Published near-Earth archive; upstream data shifted toward magnetosphere arrival. Not instantaneous telemetry or radiation dose. Dst/AE may be provisional or quick-look."}
    return rows,meta
def save(path,raw,meta):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(dir=path.parent,suffix=".tmp");os.close(fd)
    try:
        with zipfile.ZipFile(tmp,"w",zipfile.ZIP_DEFLATED) as z:
            z.writestr("source.dat",raw);z.writestr("manifest.json",json.dumps(meta,indent=2,allow_nan=False))
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)
def read(path):
    with zipfile.ZipFile(path) as z:
        for name in ("source.dat","manifest.json"):
            if z.getinfo(name).file_size>LIMIT:raise ValueError("Archive member too large")
        raw=z.read("source.dat");meta=json.loads(z.read("manifest.json"))
    if hashlib.sha256(raw).hexdigest()!=meta["raw_sha256"]:raise ValueError("OMNI source hash mismatch")
    rows,check=build(raw,meta["year"],meta["retrieved_utc"])
    if check!=meta:raise ValueError("Snapshot metadata mismatch")
    return rows,meta
def fetch(year):
    raw=download(year);rows,meta=build(raw,year);return raw,rows,meta
def csv_bytes(rows,keys=None):
    keys=keys or ["timestamp",*UNITS]
    s=io.StringIO();w=csv.DictWriter(s,fieldnames=keys,extrasaction="ignore");w.writeheader();w.writerows(rows)
    return s.getvalue().encode()
