"""Read public COMET portal embedded JSON as data only; no JS evaluation or account access."""
from html.parser import HTMLParser
import json,re
from shapely.geometry import box
from . import catalog as c
from .queue import geom
URL='https://comet.nerc.ac.uk/licsar/LiCSAR_portal.html'
class Parser(HTMLParser):
    def __init__(self):super().__init__();self.active=False;self.parts=[];self.docs=[]
    def handle_starttag(self,tag,attrs):
        if tag=='script' and dict(attrs).get('type')=='application/json':self.active=True;self.parts=[]
    def handle_data(self,data):
        if self.active:self.parts.append(data)
    def handle_endtag(self,tag):
        if tag=='script' and self.active:self.docs.append(''.join(self.parts));self.active=False
def parse(raw,regions):
    if len(raw)>20_000_000:raise ValueError('Portal HTML too large')
    parser=Parser();parser.feed(raw.decode('utf-8'));groups=set();records={};skipped=0
    for doc in parser.docs:
        d=json.loads(doc)
        for call in d.get('x',{}).get('calls',[]):
            if call.get('method')!='addPolygons':continue
            a=call['args'];g=str(a[2])
            direction='A' if g.startswith('Ascending') else 'D' if g.startswith('Descending') else ''
            if not direction or direction in groups:continue
            groups.add(direction);shapes,labels=a[0],a[6]
            if len(shapes)!=len(labels) or len(shapes)>10000:raise ValueError('Portal shape mismatch')
            for s,label in zip(shapes,labels):
                m=re.match(r'^(\d{3}[AD]_\d{5}_\d{6}) Products: (\d+)',label)
                if not m or m[1][3]!=direction:skipped+=1;continue
                try:
                    polys=[]
                    for poly in s:
                        rings=[]
                        for ring in poly:
                            if len(ring['lng'])!=len(ring['lat']):raise ValueError('Mismatched coordinate array')
                            r=[[x,y] for x,y in zip(ring['lng'],ring['lat'])]
                            if r and r[0]!=r[-1]:r.append(r[0])
                            rings.append(r)
                        polys.append(rings)
                    polys=c.polygons({'type':'MultiPolygon','coordinates':polys});geom(polys)
                except (ValueError,KeyError,TypeError):skipped+=1;continue
                records[m[1]]={'frame_id':m[1],'portal_product_count':int(m[2]),'geometry':polys}
    if groups!={'A','D'} or not records or skipped>len(records)*.15:raise ValueError('Portal metadata structure changed')
    rows=[]
    for region in regions:
        b=box(*c.bbox(region['box']))
        for row in records.values():
            a=geom(row['geometry']).intersection(b).area
            if a>0:rows.append({**row,'region_id':region['id'],'roi_coverage_proxy':round(a/b.area,4)})
    return {'source_url':URL,'retrieved_utc':c.iso(c.now()),'raw_sha256':c.sha(raw),'status':'fetched','parsed_frame_count':len(records),'skipped_invalid':skipped,'rows':rows,'warning':'Portal frame metadata and product counters; counts may lag and actual product availability not guaranteed. No interferograms downloaded.'}
def fetch(regions):
    import requests
    raw=bytearray()
    with requests.get(URL,stream=True,timeout=(8,40),headers={'User-Agent':'GlobalEarthDigitalTwin/EQSAT-V1.0E metadata'}) as r:
        r.raise_for_status()
        for b in r.iter_content(65536):
            raw.extend(b)
            if len(raw)>20_000_000:raise ValueError('Portal HTML too large')
    return parse(bytes(raw),regions)
