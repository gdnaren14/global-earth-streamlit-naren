import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import argparse,json
from live_engine.eqsat_v10c.snap import command,execute
p=argparse.ArgumentParser(description='Local analyst-reviewed SNAP graph runner (dry run by default)')
for k in ('graph','product1','product2','output'):p.add_argument('--'+k,required=True)
p.add_argument('--gpt',default='gpt');p.add_argument('--execute',action='store_true')
a=p.parse_args();cmd=command(a.graph,a.product1,a.product2,a.output,a.gpt);print(json.dumps(cmd))
if a.execute:print(execute(cmd,a.output))
