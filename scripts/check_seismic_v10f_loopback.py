"""End-to-end real local HTTP tests: no outgoing network, no tokens persisted."""
import socket,threading,tempfile,time,json,os
from pathlib import Path
import uvicorn
from live_engine.seismic_v10f.api import create_app
from live_engine.seismic_v10f.client import GatewayClient,GatewayError
from live_engine.seismic_v10f.demo import DemoClient,FIX
from live_engine.seismic_v10f.store import make_token
from live_engine.seismic_v10f.exports import stations_kml
def run():
 with tempfile.TemporaryDirectory() as tmp:
  path=Path(tmp)/"gateway.sqlite";adm,read=make_token(),make_token();app=create_app(path,adm,read)
  sock=socket.socket();sock.bind(("127.0.0.1",0));port=sock.getsockname()[1]
  server=uvicorn.Server(uvicorn.Config(app,log_level="warning",access_log=False,lifespan="off",proxy_headers=False))
  th=threading.Thread(target=lambda:server.run(sockets=[sock]),daemon=True);th.start()
  steps=[]
  try:
   for _ in range(100):
    if server.started:break
    time.sleep(.05)
   assert server.started
   url=f"http://127.0.0.1:{port}";admin=GatewayClient(url,adm);reader=GatewayClient(url,read);demo=DemoClient()
   tokens={}
   for r in demo.stations()["stations"]:
    id=r["station_id"];reg=json.loads((FIX/("register_"+id+".json")).read_text())
    v=admin.register(reg);tokens[id]=v["station_token"]
    client=GatewayClient(url,tokens[id]);client.heartbeat(id)
    for old in reversed(demo.d["waveforms"][id]):
     a=client.ingest(id,old["packet"]);assert not a["duplicate"]
    again=client.ingest(id,demo.latest(id)["packet"]);assert again["duplicate"]
    assert reader.latest(id)["packet"]==demo.latest(id)["packet"]
    steps.append({"station_id":id,"snapshots":len(demo.history(id)),"latest_samples":again["samples"],"duplicate_rejected":True,"readback":"exact"})
   try:GatewayClient(url,tokens["DEMO-HASSAN"]).ingest("ANMO-REPLAY",demo.latest("ANMO-REPLAY")["packet"]);raise AssertionError("Cross station write allowed")
   except GatewayError as e:assert e.status==403
   try:reader.register(json.loads((FIX/"register_DEMO-HASSAN.json").read_text()));raise AssertionError("Reader could register")
   except GatewayError as e:assert e.status==403
   new=admin.rotate("DEMO-HASSAN")
   try:GatewayClient(url,tokens["DEMO-HASSAN"]).heartbeat("DEMO-HASSAN");raise AssertionError("Old token usable")
   except GatewayError as e:assert e.status==403
   GatewayClient(url,new["station_token"]).heartbeat("DEMO-HASSAN")
   d=reader.stations();s=reader.stats();assert s["stations"]==3 and s["packets"]==5
   kml=stations_kml(d["stations"],d["server_time"])
   import xml.etree.ElementTree as ET
   assert len(ET.fromstring(kml).findall(".//{*}Placemark"))==3
   # Read-only remote Streamlit UI against the same real local HTTP server.
   from streamlit.testing.v1 import AppTest
   from unittest.mock import patch
   with patch.dict(os.environ,{"SEISMIC_GATEWAY_URL":url,"SEISMIC_READ_TOKEN":read}):
    page=Path("pages/214_Remote_Seismic_Gateway.py").resolve();a=AppTest.from_file(str(page),default_timeout=60).run()
    a.radio[0].set_value("Configured remote gateway").run()
    assert not a.exception and not a.error and a.metric[0].value=="3" and a.metric[1].value=="5"
   result={"remote_streamlit_read_path":"PASS","mode":"local_loopback_only","stations":3,"stored_snapshots":5,"duplicate_uploads":3,"cross_station_write_denied":True,"reader_write_denied":True,"old_rotated_token_denied":True,"kml_placemarks":3,"steps":steps}
  finally:
   server.should_exit=True;th.join(5);sock.close()
  if th.is_alive():raise RuntimeError("Local server did not stop")
  return result
if __name__=="__main__":
 result=run();(FIX/"loopback_verification.json").write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))
