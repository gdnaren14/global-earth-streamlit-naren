"""Bounded source adapters. Keep event identities, scales and sources separate."""
import csv, io, re
from datetime import datetime,timedelta
from html.parser import HTMLParser
from urllib.parse import urlencode,urlsplit
from urllib.request import Request,urlopen
from urllib.error import HTTPError
from live_engine.seismic_v10a.core import UTC,IST,REGION,iso,number,select,timestamp
from live_engine.seismic_v10a.providers import save_json,ROOT

NCS="https://riseq.seismo.gov.in/riseq/earthquake/recent_earthquake"
FDSN={"EMSC":"https://www.seismicportal.eu/fdsnws/event/1/query",
      "GFZ":"https://geofon.gfz.de/fdsnws/event/1/query"}
STATIONS="https://service.earthscope.org/fdsnws/station/1/query"
BBOX={"minlatitude":8,"maxlatitude":19,"minlongitude":72,"maxlongitude":81}
LATEST=ROOT/"data/seismic_v10b/snapshots"

def read_url(url,cap=3_000_000,partial=False):
    req=Request(url,headers={"User-Agent":"KarnatakaSeismicResearchDashboard/1.0"})
    try:
        with urlopen(req,timeout=20) as response:
            status=response.status
            data=response.read(cap+1)
    except HTTPError as e:
        if e.code==204: return 204,b"",False
        raise
    truncated=len(data)>cap
    if truncated and not partial: raise ValueError("Response exceeds configured size")
    return status,data[:cap],truncated

def fdsn_time(value):
    """Naive FDSN times are explicitly UTC by specification."""
    t=datetime.fromisoformat(value.strip().replace("Z","+00:00"))
    return iso(t.replace(tzinfo=UTC) if t.tzinfo is None else t)

def row_event(source,eid,t,lat,lon,depth,mag,magtype,place,url,**extras):
    lat,lon=number(lat),number(lon)
    if not -90<=lat<=90 or not -180<=lon<=180 or not str(eid).strip(): raise ValueError("Invalid coordinates/id")
    return dict(id=str(eid),source=source,time_utc=iso(timestamp(t)),lat=lat,lon=lon,
        depth_km=None if depth in (None,"") else number(depth),
        mag=None if mag in (None,"") else number(mag),mag_type=magtype or "unspecified",
        place=place,url=url,status=extras.pop("status","provider report"),
        **extras)

def pipe_table(text,required):
    """Parse by named columns; reject schema changes and unexpected HTML."""
    rows=[r for r in text.lstrip("\ufeff").splitlines() if r.strip()]
    if not rows: raise ValueError("Empty response without HTTP 204")
    header=rows.pop(0).lstrip("#")
    norm=lambda s: re.sub(r"[^a-z0-9]","",s.lower())
    keys=[norm(s) for s in header.split("|")]
    if len(set(keys))!=len(keys) or not set(required)<=set(keys): raise ValueError("Unexpected FDSN header")
    out=[]
    for line in rows:
        if line.startswith("#"):continue
        values=[s.strip() for s in line.split("|")]
        if len(values)!=len(keys):raise ValueError("Malformed FDSN row")
        out.append(dict(zip(keys,values)))
    return out

def parse_fdsn(text,provider):
    rows=pipe_table(text,["eventid","time","latitude","longitude","depthkm","magtype","magnitude","eventlocationname"])
    out={}
    for r in rows:
        e=row_event(provider,r["eventid"],fdsn_time(r["time"]),r["latitude"],r["longitude"],
            r["depthkm"],r["magnitude"],r["magtype"],r["eventlocationname"],FDSN[provider]+"?"+urlencode({"eventid":r["eventid"],"format":"text"}),
            event_type=r.get("eventtype") or "unspecified",contributor=r.get("contributor",""),contributor_id=r.get("contributorid",""))
        if e["id"] in out and out[e["id"]]!=e: raise ValueError("Conflicting repeated provider event ID")
        out[e["id"]]=e
    return list(out.values())

def query_fdsn(provider,start,end,limit=2000):
    if provider not in FDSN or start.tzinfo is None or end.tzinfo is None or not start<end or end-start>timedelta(days=366):
        raise ValueError("Use one supported provider and timezone-aware range of at most 366 days")
    if not 1<=limit<=2000:raise ValueError("Limit 1–2000")
    url=FDSN[provider]+"?"+urlencode(dict(BBOX,starttime=start.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%S"),endtime=end.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%S"),format="text",limit=limit))
    status,body,truncated=read_url(url)
    events=[] if status==204 else parse_fdsn(body.decode("utf-8-sig"),provider)
    return {"provider":provider,"retrieved_utc":iso(datetime.now(UTC)),"status":status,"url":url,
            "coverage":"Provider query, regional box; catalogue completeness not guaranteed",
            "start_utc":iso(start),"end_utc":iso(end),"possibly_limited":len(events)>=limit,"events":events}

class NcsTable(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.table=False;self.found=False;self.complete=False;self.rows=[];self.cells=None;self.cell=None;self.href=None
    def handle_starttag(self,tag,attrs):
        attrs=dict(attrs)
        if tag=="table" and attrs.get("id")=="archive_eqs": self.table=True;self.found=True
        if not self.table:return
        if tag=="tr": self.cells=[];self.href=None
        elif tag in ("td","th") and self.cells is not None:self.cell=[]
        elif tag=="a" and self.cell is not None and "/earthquake/event/" in attrs.get("href",""):self.href=attrs["href"]
    def handle_data(self,data):
        if self.table and self.cell is not None:self.cell.append(data)
    def handle_endtag(self,tag):
        if not self.table:return
        if tag in ("td","th") and self.cell is not None:
            self.cells.append(" ".join("".join(self.cell).split())); self.cell=None
        elif tag=="tr" and self.cells:
            self.rows.append((self.cells,self.href));self.cells=None;self.cell=None
        elif tag=="table":self.table=False;self.complete=True

def parse_ncs(html):
    parser=NcsTable();parser.feed(html)
    header=["Origin Time","Lat","Long","Depth","Magnitude","Region","Location","Details"]
    if not parser.found or not parser.rows or parser.rows[0][0]!=header:
        raise ValueError("NCS public-table schema changed; use official page/manual import")
    events={};bad=0
    for fields,url in parser.rows[1:]:
        try:
            if len(fields)!=8 or not url:raise ValueError("Malformed NCS row")
            u=urlsplit(url)
            if u.scheme!="https" or u.hostname!="riseq.seismo.gov.in" or not u.path.startswith("/riseq/earthquake/event/"):
                raise ValueError("Unexpected report URL")
            if not fields[0].endswith(" IST"):raise ValueError("Unknown time zone")
            dt=datetime.strptime(fields[0],"%Y-%m-%d %H:%M:%S IST").replace(tzinfo=IST)
            eid=u.path.split("/")[4]
            e=row_event("NCS",eid,iso(dt),fields[1],fields[2],fields[3],fields[4],"unspecified",
                        fields[5]+" — "+fields[6],url,status=u.path.split("/")[-1])
            events[eid]=e
        except (ValueError,IndexError,TypeError):bad+=1
    if bad or not events:raise ValueError(f"NCS table has {bad} malformed rows or no valid data; no partial success claimed")
    return list(events.values()),parser.complete

def fetch_ncs():
    status,body,limited=read_url(NCS,cap=3_000_000,partial=True)
    events,complete=parse_ncs(body.decode("utf-8-sig",errors="replace"))
    return {"provider":"NCS","retrieved_utc":iso(datetime.now(UTC)),"url":NCS,"status":status,
        "coverage":"Public HTML table; bounded prefix (not documented API, default query unknown, completeness unverified)",
        "possibly_limited":limited or not complete,"events":events}

def regional(snapshot,days=30,radius=150,center=REGION):
    end=timestamp(snapshot["retrieved_utc"])
    return select(snapshot["events"],center,radius,end-timedelta(days=days),end)

def source_snapshot(provider):
    end=datetime.now(UTC)
    data=fetch_ncs() if provider=="NCS" else query_fdsn(provider,end-timedelta(days=30),end)
    # Keep only a bounding box in stored snapshot; live view still filters radius/time.
    data["events"]=[r for r in data["events"] if 8<=r["lat"]<=19 and 72<=r["lon"]<=81]
    return data

def save_snapshot(snapshot):
    save_json(LATEST/(snapshot["provider"].lower()+".json"),snapshot)

def load_snapshot(provider):
    import json
    data=json.loads((LATEST/(provider.lower()+".json")).read_text())
    if data["provider"]!=provider:raise ValueError("Wrong snapshot")
    return data

def station_parse(text):
    rows=pipe_table(text,["network","station","latitude","longitude","elevation","sitename","starttime","endtime"])
    for r in rows:
        if not -90<=number(r["latitude"])<=90 or not -180<=number(r["longitude"])<=180:raise ValueError("Invalid station coordinates")
    return [{"network":r["network"],"station":r["station"],"lat":number(r["latitude"]),"lon":number(r["longitude"]),
             "elevation_m":number(r["elevation"]),"site":r["sitename"],"start":r["starttime"],"end":r["endtime"],
             "data_kind":"synthetic station" if r["network"]=="SY" or "synthetic" in r["sitename"].lower() else "provider station metadata"}
            for r in rows]
def station_query():
    url=STATIONS+"?"+urlencode(dict(BBOX,level="station",format="text"))
    code,data,_=read_url(url)
    return [] if code==204 else station_parse(data.decode("utf-8-sig"))
