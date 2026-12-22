"""Authorized miniSEED 2 and StationXML inspection. No response removal or event matching."""
import io
import math
import re
from defusedxml.ElementTree import fromstring
from obspy import read,read_inventory
from obspy.core import UTCDateTime
import numpy as np

MAX_MSEED=2_000_000
MAX_XML=2_000_000
MAX_SAMPLES=250_000
MAX_TRACES=24
MAX_CHANNELS=500
# MiniSEED record detection is delegated to ObsPy; v2 only for this release.
def parse_mseed(raw):
    if not isinstance(raw,bytes) or not 48<=len(raw)<=MAX_MSEED:raise ValueError("MiniSEED must be 48 bytes–2 MB")
    if not re.fullmatch(rb"[0-9 ]{6}",raw[:6]) or raw[6:7] not in (b"D",b"R",b"Q",b"M"):
        raise ValueError("Only uncompressed miniSEED 2 files are supported")
    try:
        # Header-only preflight bounds decoded data prior to loading values.
        headers=read(io.BytesIO(raw),format="MSEED",headonly=True)
        if not 1<=len(headers)<=MAX_TRACES or sum(tr.stats.npts for tr in headers)>MAX_SAMPLES:raise ValueError("Trace/sample cap exceeded")
        if any(tr.stats.npts<=0 or not math.isfinite(tr.stats.sampling_rate) or tr.stats.sampling_rate<=0 for tr in headers):
            raise ValueError("Invalid trace metadata")
        stream=read(io.BytesIO(raw),format="MSEED")
    except Exception as e:raise ValueError("Cannot read miniSEED 2 within limits") from e
    if len(stream)!=len(headers) or sum(len(tr.data) for tr in stream)>MAX_SAMPLES:
        raise ValueError("Decoded trace limit mismatch")
    for tr,h in zip(stream,headers):
        if tr.id!=h.id or len(tr.data)!=h.stats.npts or np.ma.isMaskedArray(tr.data) or not np.isfinite(tr.data).all():
            raise ValueError("Invalid decoded trace data")
    return stream

def parse_stationxml(raw):
    if not isinstance(raw,bytes) or not 1<=len(raw)<=MAX_XML:raise ValueError("StationXML must be 1–2 MB")
    try:
        root=fromstring(raw,forbid_dtd=True,forbid_entities=True,forbid_external=True)
        if root.tag!="{http://www.fdsn.org/xml/station/1}FDSNStationXML":raise ValueError("Wrong XML root")
        if sum(el.tag.endswith("}Channel") for el in root.iter())>MAX_CHANNELS:raise ValueError("Too many channels")
        inv=read_inventory(io.BytesIO(raw),format="STATIONXML")
        if not 1<=sum(len(st.channels) for net in inv for st in net)<=MAX_CHANNELS:raise ValueError("No channels / limit exceeded")
        return inv
    except Exception as e:raise ValueError("Cannot read safe StationXML within limits") from e

def trace_rows(stream):
    return [dict(trace_id=tr.id,start_utc=str(tr.stats.starttime),end_utc=str(tr.stats.endtime),
        samples=tr.stats.npts,sample_rate_hz=tr.stats.sampling_rate,units="unconfirmed raw sample values") for tr in stream]

def channel_rows(inv):
    rows=[]
    for net in inv:
        for sta in net:
            for c in sta:
                rows.append(dict(channel_id=".".join([net.code,sta.code,c.location_code,c.code]),
                    epoch_start=str(c.start_date) if c.start_date is not None else None,
                    epoch_end=str(c.end_date) if c.end_date is not None else None,declared_rate_hz=c.sample_rate,
                    response_present=c.response is not None,declared_input_units=(c.response.instrument_sensitivity.input_units if c.response and c.response.instrument_sensitivity else None)))
    return rows

def metadata_match(stream,inv):
    channels=channel_rows(inv);out=[]
    for tr in stream:
        start,end=tr.stats.starttime,tr.stats.endtime
        matches=[]
        for c in channels:
            if c["channel_id"]!=tr.id:continue
            if c["epoch_start"] and UTCDateTime(c["epoch_start"])>start:continue
            if c["epoch_end"] and UTCDateTime(c["epoch_end"])<end:continue
            matches.append(c)
        out.append(dict(trace_id=tr.id,covering_channel_epochs=len(matches),
            declared_rate_matches=(len(matches)==1 and matches[0]["declared_rate_hz"] is not None and math.isclose(float(matches[0]["declared_rate_hz"]),tr.stats.sampling_rate,rel_tol=1e-6)),
            response_present=(len(matches)==1 and matches[0]["response_present"]),
            note="Metadata consistency only; neither calibration nor event association"))
    return out
