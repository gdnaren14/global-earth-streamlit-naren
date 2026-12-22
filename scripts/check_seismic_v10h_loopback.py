"""Real localhost HTTP integration, not remote provider connectivity."""
import json,tempfile,socket,threading,time,os
from pathlib import Path
import uvicorn,numpy as np
from unittest.mock import patch
from streamlit.testing.v1 import AppTest
from live_engine.seismic_v10f.api import create_app
from live_engine.seismic_v10f.client import GatewayClient
from live_engine.seismic_v10f.store import make_token
from live_engine.seismic_v10h.demo import client,FIX
from live_engine.seismic_v10h.signal import bandpass,sta_lta
def run():
    with tempfile.TemporaryDirectory() as tmp:
        a,r=make_token(),make_token();app=create_app(Path(tmp)/"gateway.sqlite",a,r)
        sock=socket.socket();sock.bind(("127.0.0.1",0));url=f"http://127.0.0.1:{sock.getsockname()[1]}"
        server=uvicorn.Server(uvicorn.Config(app,log_level="error",access_log=False,lifespan="off",proxy_headers=False))
        th=threading.Thread(target=lambda:server.run(sockets=[sock]),daemon=True);th.start()
        try:
            for _ in range(100):
                if server.started:break
                time.sleep(.05)
            assert server.started
            admin=GatewayClient(url,a);reader=GatewayClient(url,r);demo=client()
            fields=("station_id","label","lat","lon","stream_id","source_kind","location_basis","publish_kml")
            results=[]
            for s in demo.stations()["stations"]:
                id=s["station_id"];token=admin.register({k:s[k] for k in fields})["station_token"]
                p=demo.latest(id)["packet"];up=GatewayClient(url,token)
                up.ingest(id,p);raw=reader.latest(id)["packet"];assert raw==p
                q=sta_lta(raw);local=sta_lta(p);assert q["triggers"]==local["triggers"]
                assert np.array_equal(bandpass(p,1.,10.)["y"],bandpass(raw,1.,10.)["y"],equal_nan=True)
                results.append(dict(station_id=id,source_kind=p["source_kind"],samples=len(p["t"]),exact_waveform=True,trigger_candidates=q["total_triggers"]))
            assert reader.stats()["stations"]==reader.stats()["packets"]==6
            with patch.dict(os.environ,{"SEISMIC_GATEWAY_URL":url,"SEISMIC_READ_TOKEN":r}):
                for name in ("238_Real_Time_Seismic_Signal_Filtering.py","249_Integrated_Earthquake_Research_Console.py"):
                    u=AppTest.from_file(str((Path("pages")/name).resolve()),default_timeout=60).run()
                    u.radio[0].set_value("Configured remote gateway").run()
                    assert not u.exception and not u.error,(name,[x.value for x in u.error])
                    assert any("synthetic_acceleration" in x.value for x in u.markdown)
                    if name.startswith("249"):
                        assert len(u.metric)==2 # no location model in remote mode
            return dict(mode="localhost HTTP controlled demonstration only",stations=6,exact_readback_snapshots=6,remote_pages=[238,249],filter_and_trigger_roundtrip="PASS",records=results)
        finally:
            server.should_exit=True;th.join(10);sock.close()
            assert not th.is_alive()
if __name__=="__main__":
    q=run();(FIX/"loopback_verification.json").write_text(json.dumps(q,indent=2));print(json.dumps(q,indent=2))
