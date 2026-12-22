"""Authenticated read then explicit local KML export of opt-in station metadata.
Never include tokens in URLs/KML. No automated publication."""
import argparse,os,getpass
from pathlib import Path
from live_engine.seismic_v10f.client import GatewayClient
from live_engine.seismic_v10f.exports import stations_kml
def main():
 p=argparse.ArgumentParser();p.add_argument("--output",default="data/seismic_v10f/runtime/stations.kml");a=p.parse_args()
 c=GatewayClient(os.environ.get("SEISMIC_GATEWAY_URL","http://127.0.0.1:8765"),os.environ.get("SEISMIC_READ_TOKEN") or getpass.getpass("Read token: "))
 d=c.stations();path=Path(a.output);path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(stations_kml(d["stations"],d["server_time"]));print("Wrote opt-in station snapshot:",path)
if __name__=="__main__":main()
