"""Station administrator CLI. Credentials entered with hidden getpass, no command-line tokens."""
import argparse,os,json,getpass
from pathlib import Path
from live_engine.seismic_v10f.client import GatewayClient
def main():
 p=argparse.ArgumentParser();p.add_argument("action",choices=["register","rotate","disable"]);p.add_argument("--station-file");p.add_argument("--station-id");a=p.parse_args()
 c=GatewayClient(os.environ.get("SEISMIC_GATEWAY_URL","http://127.0.0.1:8765"),os.environ.get("SEISMIC_ADMIN_TOKEN") or getpass.getpass("Admin token: "))
 if a.action=="register":
  if not a.station_file:p.error("--station-file required")
  result=c.register(json.loads(Path(a.station_file).read_text()))
 elif a.action=="rotate":result=c.rotate(a.station_id)
 else:result=c.disable(a.station_id)
 print(json.dumps(result,indent=2));print("If a token was returned, store it securely. Never commit or share it.")
if __name__=="__main__":main()
