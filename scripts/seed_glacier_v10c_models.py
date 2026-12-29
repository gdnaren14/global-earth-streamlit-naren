"""Validate previously downloaded model data. No observations inferred from forecasts."""
import sys,argparse,json
from pathlib import Path
from datetime import datetime,timezone
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from live_engine.glacier_live_v10c import ARCH,providers as p
a=argparse.ArgumentParser();a.add_argument('--raw',type=Path,required=True);r=a.parse_args().raw
spec=p.requests_spec();spec['summer']=('https://archive-api.open-meteo.com/v1/archive',{'latitude':27.898,'longitude':86.926,'start_date':'2025-06-01','end_date':'2025-08-31','daily':'temperature_2m_mean,precipitation_sum,snowfall_sum','timezone':'GMT','models':'provider default'})
for k in ('river','weather','summer'):
 path=r/(k+'.json');raw=json.loads(path.read_text());url,params=spec[k];p.atomic(ARCH/(k+'.json'),p.assemble(k,raw,url,params,datetime.fromtimestamp(path.stat().st_mtime,timezone.utc).isoformat()));print(k,'validated')
