"""Controlled HTTP and archive lifecycle test, no external provider requests."""
import json,tempfile,socket,threading,time,os
from pathlib import Path
import uvicorn
from unittest.mock import patch
from streamlit.testing.v1 import AppTest
from live_engine.seismic_v10f.api import create_app
from live_engine.seismic_v10f.client import GatewayClient
from live_engine.seismic_v10f.store import make_token
from live_engine.seismic_v10g.demo import FIX,demo_client
from live_engine.seismic_v10g.quality import continuity,receipt_order,timed_read
from live_engine.seismic_v10g.archive import audit,preview,prune,restore

def run():
    with tempfile.TemporaryDirectory() as tmp:
        p=Path(tmp);db=p/"archive.sqlite";admin_key,reader_key=make_token(),make_token()
        app=create_app(db,admin_key,reader_key)
        sock=socket.socket();sock.bind(("127.0.0.1",0));url=f"http://127.0.0.1:{sock.getsockname()[1]}"
        server=uvicorn.Server(uvicorn.Config(app,log_level="error",access_log=False,lifespan="off",proxy_headers=False))
        th=threading.Thread(target=lambda:server.run(sockets=[sock]),daemon=True);th.start()
        try:
            for _ in range(100):
                if server.started:break
                time.sleep(.05)
            assert server.started
            admin=GatewayClient(url,admin_key);reader=GatewayClient(url,reader_key);demo=demo_client()
            fields=("station_id","label","lat","lon","stream_id","source_kind","location_basis","publish_kml")
            for r in demo.stations()["stations"]:
                id=r["station_id"];t=admin.register({k:r[k] for k in fields})["station_token"];sender=GatewayClient(url,t)
                sender.heartbeat(id)
                for h in sorted(demo.history(id),key=lambda h:h["received"]):
                    val=demo.waveform(id,h["packet_id"])["packet"];out=sender.ingest(id,val)
                    assert reader.waveform(id,out["packet_id"])["packet"]==val
            assert reader.stats()["packets"]==8
            id="DEMO-CHIKKAMAGALURU";h=reader.history(id)
            q=continuity([reader.waveform(id,x["packet_id"])["packet"] for x in h])
            assert (q["missing_samples"],q["overlap_samples"],q["unique_samples"])==(20,100,1180)
            assert sum(x["archive_out_of_order"] is True for x in receipt_order(h))==1
            rtt=timed_read(reader,3);assert all(x["ok"] for x in rtt)
            with patch.dict(os.environ,{"SEISMIC_GATEWAY_URL":url,"SEISMIC_READ_TOKEN":reader_key}):
                for page in ("228_Waveform_Continuity_Analysis.py","237_Integrated_Seismic_Network_Diagnostics.py"):
                    a=AppTest.from_file(str((Path("pages")/page).resolve()),default_timeout=60).run()
                    a.radio[0].set_value("Configured remote gateway").run()
                    assert not a.exception and not a.error,(page,[x.value for x in a.error])
                    if page.startswith("228"):assert a.metric[2].value=="20"
                    else:assert a.metric[0].value=="4" and a.metric[1].value=="8"
            result={"mode":"local HTTP only","stations":4,"exact_readback_snapshots":8,"chikkamagaluru_synthetic":{"missing_samples":20,"overlap_samples":100,"unique_samples":1180,"late_windows":1},"remote_pages":[228,237],"rtt_success":3}
        finally:
            server.should_exit=True;th.join(10);sock.close()
        assert not th.is_alive()
        b=p/"backup.sqlite";cut=time.time()+60;assert preview(db,cut)["candidates"]==4
        removed=prune(db,cut,b,True);assert removed["remaining"]==4 and audit(b)["packets"]==8
        recovered=restore(b,p/"restored.sqlite");assert recovered["packets"]==8 and recovered["stations_disabled"]
        result.update(retention_prune=removed,restored_archive=recovered)
        return result
if __name__=="__main__":
    r=run();(FIX/"loopback_verification.json").write_text(json.dumps(r,indent=2));print(json.dumps(r,indent=2))
