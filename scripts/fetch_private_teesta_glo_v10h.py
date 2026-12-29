from pathlib import Path
import sys,argparse
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from live_engine.glo_live_v10h.private_teesta import extract
p=argparse.ArgumentParser();p.add_argument('--accept-hydrosheds-terms',action='store_true');p.add_argument('--source-zip')
a=p.parse_args();print(extract(a.source_zip,a.accept_hydrosheds_terms)['properties'])
