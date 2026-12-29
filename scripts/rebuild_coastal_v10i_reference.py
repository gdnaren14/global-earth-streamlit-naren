"""Rebuild dated references from separately acquired provider files; no simulated observations."""
import argparse,json,sys,hashlib
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from live_engine.coastal_v10i import providers as p
def run(raw):
    m=json.loads((raw/'acquisition.json').read_text())
    for k,f,parser in [('heritage','heritage.csv',p.parse_heritage),('bathy','bathy_alt.csv',p.parse_bathy),('wave','wave.json',p.parse_wave)]:
        b=(raw/f).read_bytes();info=m.get(f,{});src=p.source(info.get('url',p.BATHY),b,info.get('retrieved_utc','2026-12-25 (UTC acquisition date)'))
        o=parser(b,[src]);p.save(p.ARCH/(k+'.json'),o);print(k,len(o.get('rows',o.get('lat',[]))))
    rows=[];sources=[]
    for f in ('stac2.json','stac.json'):
        b=(raw/f).read_bytes();info=m[f];sources.append(p.source(info['url'],b,info['retrieved_utc']))
        for x in json.loads(b)['features']:
            if '_43PDQ_' not in x['id']:continue
            rows.append(dict(id=x['id'],datetime=x['properties']['datetime'],scene_cloud_pct=x['properties']['eo:cloud_cover'],assets={k:x['assets'][k]['href'] for k in ('green','nir','scl')}))
    p.save(p.ARCH/'catalogue.json',dict(kind='Sentinel-2 L2A historical STAC item metadata; not image pixels',rows=rows,valid_through=max(x['datetime'] for x in rows),sources=sources))
    if (raw/'mangaluru_pair.npz').exists():
        for f in ('mangaluru_pair.npz','mangaluru_pair.json'):(p.ARCH/f).write_bytes((raw/f).read_bytes())
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('raw',type=Path);run(ap.parse_args().raw)
