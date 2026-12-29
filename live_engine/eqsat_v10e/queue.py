"""Metadata-only pair and product review. No SLC registration or earthquake inference."""
import hashlib,re
from datetime import timedelta
from shapely.geometry import shape,box as rectangle,Point
from shapely.ops import unary_union
from . import catalog as c

def geom(polygons):
    # Do not join antimeridian-crossing longitude coordinates into a false world-spanning polygon.
    for p in polygons:
        for r in p:
            if any(abs(a[0]-b[0])>180 for a,b in zip(r,r[1:])):raise ValueError('Antimeridian footprint requires external handling')
    g=shape({'type':'MultiPolygon','coordinates':polygons})
    if g.is_empty or not g.is_valid or g.area<=0:raise ValueError('Invalid footprint geometry')
    return g

def matches(rows,region,min_overlap=.5,max_days=48,limit=30):
    if not 0<min_overlap<=1 or not 1<=max_days<=180 or not 1<=limit<=100:raise ValueError('Invalid pair settings')
    roi=rectangle(*c.bbox(region['box']));event=region.get('event');pt=Point(event['lon'],event['lat']) if event else None;epoch=c.date(event['time_utc']) if event else None
    valid=[]
    for r in rows:
        try:
            g=geom(r['polygons'])
            if g.intersection(roi).area<=0:continue
            if pt is not None and not g.covers(pt):continue
            valid.append((r,g))
        except ValueError:continue
    result=[]
    def add(kind,ids,start,end,overlap,source,checks,coverage):
        key=hashlib.sha256(('|'.join([region['id'],kind,*ids])).encode()).hexdigest()[:24]
        result.append({'job_id':key,'region_id':region['id'],'kind':kind,'product_ids':ids,'start_utc':start,'end_utc':end,'overlap_fraction_proxy':overlap,'roi_coverage_fraction_proxy':coverage,'source':source,'event_id':event['id'] if event else None,'status':'REVIEW_REQUIRED','checks':checks})
    for i,(a,g) in enumerate(valid):
        if a['product']=='GUNW':
            if epoch is None or c.date(a['start_utc'])<epoch<c.date(a['end_utc']):
                add('GUNW_PRODUCT',[a['id']],a['start_utc'],a['end_utc'],None,a['source'],'Inspect actual HDF reference/secondary times, maturity, coherence, phase components, corrections and licensing.',round(g.intersection(roi).area/roi.area,4))
        if a['product']!='SLC':continue
        for b,h in valid[i+1:]:
            if b['product']!='SLC' or not all(a[k] and a[k]==b[k] for k in ('path','direction','beam','polarization')):continue
            pre,post=sorted([a,b],key=lambda x:c.date(x['start_utc']));delta=c.date(post['start_utc'])-c.date(pre['start_utc'])
            if delta<timedelta(days=1) or delta>timedelta(days=max_days):continue
            if epoch and not c.date(pre['end_utc'])<epoch<c.date(post['start_utc']):continue
            inter=g.intersection(h);overlap=inter.area/min(g.area,h.area)
            if overlap<min_overlap or inter.intersection(roi).area<=0:continue
            add('SLC_PAIR',[pre['id'],post['id']],pre['start_utc'],post['end_utc'],round(overlap,4),'sentinel1_slc','Check same burst/subswath and orbital baseline, coregistration, DEM, phase quality, common reference and analyst approval.',round(inter.intersection(roi).area/roi.area,4))
    result.sort(key=lambda x:(x['kind'],x['end_utc'],x['job_id']),reverse=True)
    return result[:limit]

def build(snapshot,min_overlap=.5,max_days=48):
    c.validate(snapshot);jobs=[]
    for r in snapshot['regions']:
        rows=[];seen=set()
        for p in snapshot['packets']:
            if p['region_id']!=r['id']:continue
            for x in p['rows']:
                if x['id'] not in seen:rows.append(x);seen.add(x['id'])
        jobs.extend(matches(rows,r,min_overlap,max_days))
    return {'checked_utc':snapshot['checked_utc'],'rows':jobs,'warning':'Metadata only. Overlap is a planar degree-area proxy, not geodesic coverage. No image download, processing or detected deformation.'}

def event_archive(snapshot,queue,previous=None):
    events={e['id']:dict(e) for e in (previous or {}).get('events',[])}
    for e in snapshot['events']['rows']:
        events[e['id']]={**e,'last_catalogue_checked_utc':snapshot['checked_utc'],'candidate_jobs':sum(j['event_id']==e['id'] for j in queue['rows']),'classification':'Reported seismic event; no measured deformation'}
    return {'updated_utc':snapshot['checked_utc'],'events':sorted(events.values(),key=lambda e:e['time_utc'],reverse=True)[:500],'warning':'Selected reported seismic events (bounded latest USGS sample), not a catalogue of proven earthquake deformation.'}

def frame_select(geojson,roi,source):
    """Analyst-supplied COMET frame footprint GeoJSON; do not infer LiCSAR frame IDs from ASF path."""
    if not source.strip() or geojson.get('type')!='FeatureCollection' or len(geojson['features'])>10000:raise ValueError('Frame source and bounded FeatureCollection required')
    b=rectangle(*c.bbox(roi));rows=[];seen=set()
    for f in geojson['features']:
        p=f.get('properties',{});i=str(p.get('frame_id',p.get('frame','')))
        if not re.fullmatch(r'\d{3}[AD]_\d{5}_\d{6}',i) or i in seen:raise ValueError('Invalid or duplicate LiCSAR frame ID')
        seen.add(i)
        g=geom(c.polygons(f['geometry']));a=g.intersection(b).area
        if a>0:rows.append({'frame_id':i,'direction':'ascending' if i[3]=='A' else 'descending','orbit':int(i[:3]),'roi_coverage_proxy':round(a/b.area,4),'source':source,'status':'USER_SUPPLIED_UNVERIFIED'})
    return sorted(rows,key=lambda x:x['roi_coverage_proxy'],reverse=True)
