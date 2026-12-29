"""Conservation reporting helpers. No abundance, migration route or management recommendation."""
import math
import numpy as np
import pandas as pd
def coverage_year(o,yr):
    return pd.DataFrame([dict(**r,**o['countries'][r['code']]) for r in o['rows'] if r['year']==yr])
def coverage_history(o,code):
    return pd.DataFrame([r for r in o['rows'] if r['code']==code],columns=['code','year','value']).sort_values('year')
def coverage_scenario(domain,protected,proposed,overlap):
    """Hypothetical union areas (same units). No site suitability or measured legal coverage."""
    a,b,c,d=map(float,(domain,protected,proposed,overlap))
    if not all(math.isfinite(x) for x in (a,b,c,d)) or a<=0 or min(b,c,d)<0 or max(b,c)>a or d>min(b,c) or b+c-d>a:raise ValueError('Areas/overlap inconsistent with the domain')
    return dict(before_pct=100*b/a,after_pct=100*(b+c-d)/a,additional_pct=100*(c-d)/a,additional_area=c-d)
def grid_stats(o,threshold):
    if threshold<o['min_records']:raise ValueError('Threshold cannot undo suppression')
    sel=[r for r in o['rows'] if r['value']>=threshold];return dict(cells=len(sel),records=sum(r['value'] for r in sel),rows=sel)
def mangrove_trend(o,code):
    return pd.DataFrame([r for r in o['rows'] if r['code']==code]).sort_values('year')
def plot_decades(o):
    return pd.DataFrame(o['rows']).sort_values('decade')
def species_summary(o):
    s=o['statistics'];return {k:s[k] for k in ('records','species','taxa','datasets','specieslevel') if k in s}
