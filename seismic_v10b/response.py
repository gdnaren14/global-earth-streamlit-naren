"""One-shot instrument correction via ObsPy; no continuous dataselect polling."""
import io, re
import numpy as np
from live_engine.seismic_v10a.core import timestamp
from .motion import validate_trace
def validate_codes(network,station,location,channel):
    for value,rule in [(network,r"[A-Z0-9]{1,2}"),(station,r"[A-Z0-9]{1,5}"),(location,r"(?:[A-Z0-9]{2}|--)"),(channel,r"[A-Z0-9]{3}")]:
        if re.fullmatch(rule,value) is None:raise ValueError("Exact uppercase FDSN codes required (no wildcards)")
def corrected_trace(st,inventory,output,pre_filt):
    if output not in ("ACC","VEL","DISP"):raise ValueError("Unsupported output")
    if len(st)!=1:raise ValueError("Exactly one contiguous trace required (no automatic gap filling)")
    tr=st[0].copy()
    if np.ma.isMaskedArray(tr.data) and np.ma.getmaskarray(tr.data).any():raise ValueError("Gapped waveform")
    if not 4<=tr.stats.npts<=200000:raise ValueError("Trace length unsupported")
    f=tuple(float(x) for x in pre_filt)
    if len(f)!=4 or not 0<f[0]<f[1]<f[2]<f[3]<tr.stats.sampling_rate/2:
        raise ValueError("Four increasing positive prefilter corners below Nyquist required")
    tr.remove_response(inventory=inventory,output=output,pre_filt=f,water_level=None,
                       zero_mean=True,taper=True,taper_fraction=.05)
    t,x=validate_trace(tr.times(),tr.data)
    return t,x,str(tr.id),str(tr.stats.starttime)
def from_files(mseed,stationxml,output,pre_filt):
    from obspy import read,read_inventory
    return corrected_trace(read(io.BytesIO(mseed),format="MSEED"),read_inventory(io.BytesIO(stationxml),format="STATIONXML"),output,pre_filt)
def from_earthscope(network,station,location,channel,start,end,output,pre_filt):
    validate_codes(network,station,location,channel)
    a,b=timestamp(start),timestamp(end)
    if not 0<(b-a).total_seconds()<=300:raise ValueError("One-shot waveform interval must be 0–300 seconds")
    from obspy import UTCDateTime
    from obspy.clients.fdsn import Client
    client=Client("https://service.earthscope.org",timeout=20)
    loc="" if location=="--" else location
    args=(network,station,loc,channel,UTCDateTime(a),UTCDateTime(b))
    st=client.get_waveforms(*args)
    inv=client.get_stations(network=network,station=station,location=loc,channel=channel,starttime=args[-2],endtime=args[-1],level="response")
    return corrected_trace(st,inv,output,pre_filt)
