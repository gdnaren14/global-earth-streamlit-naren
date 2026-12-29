from pathlib import Path
import sys,argparse
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from live_engine.glo_live_v10g.network import prepare,graph,counts
p=argparse.ArgumentParser(description='Prepare a private HydroRIVERS cache (do not commit it).')
p.add_argument('--accept-hydrosheds-terms',action='store_true')
p.add_argument('--source-zip')
args=p.parse_args()
d=prepare(args.source_zip,args.accept_hydrosheds_terms)
print(counts(graph(d['features'])))
