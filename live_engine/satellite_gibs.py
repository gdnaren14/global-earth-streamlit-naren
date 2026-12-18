"""Bounded WMS acquisition with explicit UTC, catalogue validation and no guessed data."""
import calendar
import hashlib
import io
import re
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta
from PIL import Image
from .satellite_catalog import WMS, PRODUCTS

UTC = timezone.utc
CAPS_URL = WMS + "?SERVICE=WMS&VERSION=1.1.1&REQUEST=GetCapabilities"
MAX_BYTES = 18 * 1024 * 1024
DATE = re.compile(r"\d{4}-\d{2}-\d{2}(?:T\d{2}:\d{2}:\d{2}Z)?\Z")

def parse_time(value):
    if not isinstance(value,str) or not DATE.fullmatch(value):
        raise ValueError("Expected YYYY-MM-DD or YYYY-MM-DDTHH:MM:SSZ")
    return datetime.fromisoformat(value.replace("Z","+00:00")).replace(tzinfo=UTC)

def fmt(dt, day):
    return dt.date().isoformat() if day else dt.strftime("%Y-%m-%dT%H:%M:%SZ")

def fetch_bytes(url, limit=MAX_BYTES, timeout=40):
    req=urllib.request.Request(url, headers={"User-Agent":"GlobalEarthDigitalTwin/1.6 (educational; bounded WMS requests)"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        if urllib.parse.urlparse(r.geturl()).hostname != "gibs.earthdata.nasa.gov":
            raise ValueError("Unexpected response host")
        if int(r.headers.get("Content-Length","0")) > limit:
            raise ValueError("Response exceeds size limit")
        content=r.read(limit+1)
    if not content or len(content)>limit:
        raise ValueError("Empty or oversize response")
    return content

def catalogue(xml):
    if len(xml)>MAX_BYTES: raise ValueError("Capabilities too large")
    # Reject DTD entity declarations (GIBS WMS has an external DOCTYPE).
    if b"<!ENTITY" in xml.upper(): raise ValueError("Unexpected XML entities")
    root=ET.fromstring(xml)
    if root.tag != "WMT_MS_Capabilities" or root.get("version")!="1.1.1":
        raise ValueError("Expected WMS 1.1.1 capabilities")
    wanted={p.layer for p in PRODUCTS.values()}
    results={}
    for layer in root.iter("Layer"):
        name=layer.findtext("Name")
        if name not in wanted: continue
        extent=layer.find("Extent[@name='time']")
        results[name]={
            "layer":name, "title":layer.findtext("Title"),
            "default":extent.get("default") if extent is not None else None,
            "domain":(extent.text or "").strip() if extent is not None else None,
            "nearest":extent.get("nearestValue") if extent is not None else None,
            "styles":[x.findtext("Name") for x in layer.findall("Style")],
        }
    return results

def period_step(period):
    m=re.fullmatch(r"P(?:(\d+)D|T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?)",period)
    if m:
        days,hours,mins,secs=(int(x or 0) for x in m.groups())
        seconds=days*86400+hours*3600+mins*60+secs
        if seconds>0:return ("seconds",seconds)
    m=re.fullmatch(r"P(\d+)([MY])",period)
    if m and int(m[1])>0:return ("months", int(m[1])*(12 if m[2]=="Y" else 1))
    raise ValueError(f"Unsupported time interval {period}")

def add_months(start,n):
    y,m=divmod(start.year*12+start.month-1+n,12)
    return start.replace(year=y,month=m+1,day=min(start.day,calendar.monthrange(y,m+1)[1]))

def latest_at_or_before(domain, cutoff):
    """Handle enumerated instants, fixed daily/subdaily and calendar periods; never snap forward."""
    end_limit=parse_time(cutoff)
    if not domain: return None
    candidates=[]
    for interval in domain.split(","):
        parts=interval.strip().split("/")
        if len(parts)==1:
            start=parse_time(parts[0]); end=start
            if start<=end_limit:candidates.append((start,len(parts[0])==10))
            continue
        if len(parts)!=3: raise ValueError("Unsupported time domain")
        start,end=parse_time(parts[0]),parse_time(parts[1])
        if end<start: raise ValueError("Reversed time domain")
        lim=min(end,end_limit)
        if lim<start: continue
        kind,step=period_step(parts[2])
        if kind=="seconds":
            candidate=start+timedelta(seconds=int((lim-start).total_seconds()//step)*step)
        else:
            count=((lim.year-start.year)*12+lim.month-start.month)//step
            candidate=add_months(start,count*step)
            if candidate>lim:candidate=add_months(start,(count-1)*step)
        if start<=candidate<=lim:candidates.append((candidate,len(parts[0])==10))
    if not candidates:return None
    instant,day=max(candidates,key=lambda x:x[0])
    return fmt(instant,day)

def resolve_time(product, item, cutoff, exact=None):
    if item is None or item["layer"]!=product.layer:
        raise ValueError("Product not advertised in catalogue")
    parse_time(cutoff)
    if exact:
        if parse_time(exact)>parse_time(cutoff):raise ValueError("Requested time is after cutoff")
        if item["domain"]:
            actual=latest_at_or_before(item["domain"],exact)
            if actual!=exact:raise ValueError("Exact requested time not advertised")
            return actual,"advertised"
        if product.explicit_time:return exact,"explicit request; provider date domain absent"
        raise ValueError("No time domain for requested product")
    if item["domain"]:
        actual=latest_at_or_before(item["domain"],cutoff)
        if actual:return actual,"advertised"
        raise ValueError("No advertised time before cutoff")
    if product.explicit_time:return cutoff[:10],"explicit request; provider date domain absent"
    raise ValueError("No time domain for product")

def map_url(product, instant, width=1440):
    parse_time(instant)
    if type(width)!=int or width<360 or width>2048 or width%2:
        raise ValueError("Width must be even, 360–2048")
    # WMS 1.1.1 explicitly uses longitude,latitude order (unlike WMS 1.3.0 EPSG:4326).
    q=dict(SERVICE="WMS",VERSION="1.1.1",REQUEST="GetMap",LAYERS=product.layer,
           STYLES="size5" if product.explicit_time else "",SRS="EPSG:4326",BBOX="-180,-90,180,90",
           WIDTH=width,HEIGHT=width//2,FORMAT="image/png",TRANSPARENT="TRUE",TIME=instant)
    return WMS+"?"+urllib.parse.urlencode(q)

def decode_png(raw,width,allow_empty=False):
    if not raw.startswith(b"\x89PNG\r\n\x1a\n"):raise ValueError("WMS returned non-PNG (possibly exception XML/HTML)")
    with Image.open(io.BytesIO(raw)) as img:
        if img.size!=(width,width//2) or img.format!="PNG":raise ValueError("Unexpected raster size/format")
        img.verify()
    with Image.open(io.BytesIO(raw)) as img:
        rgba=img.convert("RGBA")
        hist=rgba.getchannel("A").histogram()
        count=rgba.width*rgba.height-hist[0]
        if not count and not allow_empty:raise ValueError("Fully transparent browse response")
        return rgba, count/(rgba.width*rgba.height)

def acquire(product, item, cutoff, exact=None, width=1440, fetch=fetch_bytes):
    valid,status=resolve_time(product,item,cutoff,exact)
    url=map_url(product,valid,width)
    raw=fetch(url)
    _,fraction=decode_png(raw,width,allow_empty=product.explicit_time)
    meta=dict(schema=1,kind="provider_browse",key=product.key,layer=product.layer,title=product.title,
              product_class=product.category,provider="NASA GIBS",requested_time=valid,
              time_status=status,time_catalogue=item.get("time_catalogue","WMS"),acquired_utc=datetime.now(UTC).isoformat(),
              raster_sha256=hashlib.sha256(raw).hexdigest(),width=width,height=width//2,
              bounds=[-180,-90,180,90],crs="EPSG:4326",opaque_or_partial_alpha_fraction=fraction,
              url=url,limitation=product.limitation)
    return raw,meta

def merge_wmts_times(wms_items,xml):
    """WMS vector layers omit dates; WMTS advertises their explicit time domain."""
    if len(xml)>MAX_BYTES or b"<!ENTITY" in xml.upper():raise ValueError("Invalid WMTS capabilities")
    ns={"w":"http://www.opengis.net/wmts/1.0","o":"http://www.opengis.net/ows/1.1"}
    root=ET.fromstring(xml)
    if root.tag!="{"+ns["w"]+"}Capabilities":raise ValueError("Expected WMTS capabilities")
    for layer in root.findall(".//w:Contents/w:Layer",ns):
        identifier=layer.findtext("o:Identifier",namespaces=ns)
        if identifier not in wms_items or wms_items[identifier]["domain"]:continue
        for dim in layer.findall("w:Dimension",ns):
            if (dim.findtext("o:Identifier",namespaces=ns) or "").lower()!="time":continue
            values=[v.text.strip() for v in dim.findall("w:Value",ns) if v.text]
            if values:
                wms_items[identifier].update(domain=",".join(values),default=dim.findtext("w:Default",namespaces=ns),time_catalogue="WMTS")
    return wms_items
