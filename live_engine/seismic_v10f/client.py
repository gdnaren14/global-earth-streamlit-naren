"""Clients use operator-configured HTTPS URL or explicit loopback for local development."""
import os,json,ipaddress
from pathlib import Path
from urllib.parse import urlsplit,quote
import requests
from .schema import sid,MAX_BODY
class GatewayError(RuntimeError):
    def __init__(self,status,message):self.status=status;super().__init__(message)
def checked_url(value):
    u=urlsplit(value)
    if not u.hostname or u.username or u.password or u.query or u.fragment or u.path not in ("","/"):raise ValueError("Gateway must be a bare HTTPS origin, without credentials or path")
    if u.scheme=="https":return value.rstrip("/")
    if u.scheme=="http" and u.hostname in ("127.0.0.1","localhost","::1"):return value.rstrip("/")
    raise ValueError("HTTPS required for remote gateways")
class GatewayClient:
    def __init__(self,url,token):
        self.base=checked_url(url)
        if not isinstance(token,str) or not token or len(token)>256 or any(c.isspace() for c in token):raise ValueError("Missing or invalid credential")
        self.token=token
    def request(self,method,path,data=None):
        # Endpoint paths are constructed below, never copied from downloaded data.
        headers={"Authorization":"Bearer "+self.token,"Accept":"application/json"}
        try:
            with requests.request(method,self.base+path,headers=headers,json=data,timeout=(5,20),allow_redirects=False,stream=True) as r:
                if not 200<=r.status_code<300:raise GatewayError(r.status_code,f"Gateway request failed (HTTP {r.status_code})")
                b=bytearray()
                for chunk in r.iter_content(65536):
                    if len(b)+len(chunk)>MAX_BODY+100_000:raise GatewayError(0,"Response too large")
                    b.extend(chunk)
                return json.loads(b)
        except requests.RequestException as e:raise GatewayError(0,"Gateway connection failed; check URL, TLS and availability") from e
    def stations(self):return self.request("GET","/v1/stations")
    def stats(self):return self.request("GET","/v1/stats")
    def history(self,id,limit=30,offset=0):return self.request("GET",f"/v1/stations/{sid(id)}/history?limit={int(limit)}&offset={int(offset)}")["packets"]
    def latest(self,id):return self.request("GET",f"/v1/stations/{sid(id)}/latest")
    def waveform(self,id,pid):
        import re
        if not re.fullmatch("[0-9a-f]{64}",pid):raise ValueError("Invalid packet ID")
        return self.request("GET",f"/v1/stations/{sid(id)}/waveforms/{pid}")
    def register(self,v):return self.request("POST","/v1/stations",v)
    def rotate(self,id):return self.request("POST",f"/v1/stations/{sid(id)}/rotate")
    def disable(self,id):return self.request("POST",f"/v1/stations/{sid(id)}/disable")
    def heartbeat(self,id):return self.request("POST",f"/v1/heartbeat/{sid(id)}")
    def ingest(self,id,v):return self.request("POST",f"/v1/telemetry/{sid(id)}",v)
