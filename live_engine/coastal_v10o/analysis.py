"""Scientific transformations; no synthetic provider records."""
import numpy as np,pandas as pd,math
from . import providers as p
def arrays(o,region,field):
    g=o['grids'][region];y=np.asarray(g['lat']);x=np.asarray(g['lon']);v=np.asarray(g['values'][field],dtype=float)
    if v.shape!=(len(y),len(x)):raise ValueError('Invalid grid shape')
    return y,x,v
def event_state(o,region):
    y,x,d=arrays(o,region,'duration');_,_,u=arrays(o,region,'uncertainty')
    # 0 = no event, 1 = duration ≥5 with no uncertainty flag, 2 = provider uncertainty, 3 = duration 1–4 (candidate).
    v=np.where(np.isfinite(d)&np.isfinite(u),np.where(u>0,2,np.where(d>=5,1,np.where(d>0,3,0))),np.nan)
    return y,x,v
def field(o,region,key):
    return event_state(o,region) if key=='event' else arrays(o,region,key)
def points(o,region,key):
    y,x,v=field(o,region,key);xx,yy=np.meshgrid(x,y);mask=np.isfinite(v)
    return pd.DataFrame({'lat':yy[mask],'lon':xx[mask],'value':v[mask]})
def weighted_share(y,v,condition):
    w=np.broadcast_to(np.cos(np.deg2rad(y))[:,None],v.shape);valid=np.isfinite(v)
    return float((w[valid]*condition[valid]).sum()/w[valid].sum()) if valid.any() else None
def summary(o,region,key):
    y,x,v=field(o,region,key)
    valid=np.isfinite(v);w=np.broadcast_to(np.cos(np.deg2rad(y))[:,None],v.shape)
    if not valid.any():return dict(cells=0,mean=None,max=None,positive_share=None)
    return dict(cells=int(valid.sum()),mean=float(np.sum(v[valid]*w[valid])/np.sum(w[valid])),max=float(np.max(v[valid])),positive_share=weighted_share(y,v,v>0))
def event_summary(o,region):
    y,x,v=event_state(o,region)
    return dict(valid=int(np.isfinite(v).sum()),ongoing=weighted_share(y,v,v==1),uncertain=weighted_share(y,v,v==2),candidate=weighted_share(y,v,v==3))
def timeseries(o,key):
    vals=o['series'][key]
    d=pd.DataFrame(vals,columns=['date','value','season'] if key in ('oni','roni') else ['date','value'])
    d['date']=pd.to_datetime(d['date']);return d.set_index('date').sort_index()
def episodes(oni,sign=1,threshold=.5,min_seasons=5):
    """Historical ONI criterion; break runs at a missing season; not official current ENSO declaration."""
    if sign not in (-1,1) or not math.isfinite(threshold) or threshold<=0 or not isinstance(min_seasons,int) or min_seasons<1:raise ValueError('Bad threshold/run')
    s=oni.sort_index().asfreq('MS')
    qualifying=(sign*s.value>=threshold)&s.value.notna()
    result=[];run=[]
    def finish():
        if len(run)>=min_seasons:
            vals=s.loc[run,'value']
            result.append(dict(start=run[0].strftime('%Y-%m'),end=run[-1].strftime('%Y-%m'),seasons=len(run),peak=float(vals.max() if sign==1 else vals.min()),open_at_archive_end=run[-1]==s.index[-1]))
    for t,b in qualifying.items():
        if b:run.append(t)
        else:finish();run=[]
    finish()
    return pd.DataFrame(result,columns=['start','end','seasons','peak','open_at_archive_end'])
def seasonal_join(index,rain,index_key):
    """JJAS same-year averages of four index center-month values and rainfall sums."""
    d=timeseries(index,index_key)[['value']].rename(columns={'value':'index'})
    rr=pd.DataFrame(rain['series'],columns=['date','rain_mm']);rr['date']=pd.to_datetime(rr['date']);rr=rr.set_index('date')
    j=d.join(rr,how='inner').dropna()
    j=j[j.index.month.isin([6,7,8,9])]
    rows=[]
    for yr,s in j.groupby(j.index.year):
        if set(s.index.month)=={6,7,8,9} and len(s)==4:
            rows.append(dict(year=int(yr),index=float(s['index'].mean()),rain_mm=float(s.rain_mm.sum())))
    return pd.DataFrame(rows,columns=['year','index','rain_mm'])
def pearson(d):
    q=d[['index','rain_mm']].dropna()
    if len(q)<10 or q['index'].nunique()<2 or q.rain_mm.nunique()<2:return None,len(q)
    return float(q['index'].corr(q.rain_mm)),len(q)
