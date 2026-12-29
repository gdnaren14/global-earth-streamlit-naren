"""Prepared complex raster pipeline. No raw SLC processing or automatic interpretation."""
import json,zipfile
import numpy as np
from .interferometry import integer_registration,translate,form_interferogram,remove_phase,unwrap_quality,MAX_PIXELS
from live_engine.eqsat_v10b.insar import Grid,displacement

def process(a,b,x,y,epsg,lam,sign,reference,corrections,source,max_shift=5,threshold=.45):
    reg=integer_registration(a,b,max_shift)
    if reg['ambiguous']:raise ValueError('Registration ambiguous; review before processing')
    wrapped,coh,_=form_interferogram(a,translate(b,(reg['row_shift'],reg['col_shift'])))
    corr=remove_phase(wrapped,corrections,True) if corrections else wrapped
    u,components,quality=unwrap_quality(corr,coh,threshold)
    grid=Grid(u,coh,components,np.asarray(x),np.asarray(y),epsg,lam,source)
    los,meta=displacement(grid,threshold,reference,lam,sign,radius=0)
    meta.update({'source':source,'registration':reg,'unwrap':quality,'corrections':[{'type':n,'sign_subtracted':s} for n,_,_,s in corrections],'warning':'Prepared compatible raster approximation; local unwrapping and residual phase may be ambiguous. No earthquake attribution.'})
    return grid,los,meta,wrapped,corr

def load_prepared(path,manifest):
    """Local only: bounded NPZ, non-pickle arrays, explicit metadata."""
    with zipfile.ZipFile(path) as z:
        if len(z.infolist())>12 or sum(i.file_size for i in z.infolist())>40_000_000 or any(not i.filename.endswith('.npy') or '/' in i.filename for i in z.infolist()):raise ValueError('Invalid/big NPZ')
    if manifest.get('prepared_confirmed') is not True or manifest.get('common_grid_confirmed') is not True or not str(manifest.get('source','')).strip() or not manifest.get('acquisition_dates'):raise ValueError('Confirm prepared common-grid complex raster and acquisition provenance')
    with np.load(path,allow_pickle=False) as a:
        data={k:a[k] for k in a.files}
    for k in ('reference','secondary','x','y'):
        if k not in data or data[k].size>MAX_PIXELS:raise ValueError('Missing or oversized array: '+k)
    corrections=[]
    for item in manifest.get('corrections',[]):
        corrections.append((item['type'],data[item['array']],item.get('already_applied',True),item['sign_subtracted']))
    return process(data['reference'],data['secondary'],data['x'],data['y'],manifest['epsg'],manifest['wavelength_m'],manifest['phase_to_los_sign'],tuple(manifest['reference_pixel']),corrections,manifest['source']+' | '+str(manifest['acquisition_dates']),manifest.get('max_shift',5),manifest.get('coherence_minimum',.45))

def queue_from_catalogue():
    from live_engine.eqsat_v10a import catalogue as c
    d,label=c.load_local()
    if not d:return {'source':label,'checked_utc':None,'rows':[],'warning':'Catalogue unavailable; no jobs generated'}
    jobs=[]
    for area in d['areas']:
        event=area.get('event')
        if not event:continue
        rows=[r for p in d['packets'] if p['region_id']==area['id'] for r in p['rows']]
        for pair in c.pair_candidates(rows,event)[:20]:
            jobs.append({'region':area['label'],'region_id':area['id'],'event':event,**pair,'status':'REVIEW_REQUIRED','checks':'Footprint overlap, event coverage, orbit, burst/subswath, baseline, DEM, coherence, licensing, analyst approval'})
    return {'source':label,'checked_utc':d['checked_utc'],'rows':jobs,'warning':'Metadata candidate pairs only; no imagery downloaded, no processing executed, no detected deformation.'}
