"""Run on one host, persistent local volume, reverse proxy for external HTTPS."""
import argparse,os,uvicorn
from pathlib import Path
from live_engine.seismic_v10f.api import create_app
def main():
 p=argparse.ArgumentParser();p.add_argument("--port",type=int,default=8765);p.add_argument("--db",default="data/seismic_v10f/runtime/archive.sqlite");a=p.parse_args()
 if not os.environ.get("SEISMIC_ADMIN_TOKEN") or not os.environ.get("SEISMIC_READ_TOKEN"):raise SystemExit("Set SEISMIC_ADMIN_TOKEN and SEISMIC_READ_TOKEN in server environment")
 os.umask(0o077)
 app=create_app(a.db,os.environ["SEISMIC_ADMIN_TOKEN"],os.environ["SEISMIC_READ_TOKEN"])
 uvicorn.run(app,host="127.0.0.1",port=a.port,access_log=False,proxy_headers=False,limit_concurrency=32,timeout_keep_alive=5)
if __name__=="__main__":main()
