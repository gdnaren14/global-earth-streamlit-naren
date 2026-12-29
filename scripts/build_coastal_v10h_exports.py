"""Generate discrete, dated KMZ layers. No interpolated inundation or forecast hazards."""
import pandas as pd
from live_engine.coastal_v10h import providers as p,analysis as a,exports as e
OUT=p.ROOT/'google_earth/coastal_v10h'
def main():
    OUT.mkdir(parents=True,exist_ok=True);names=[]
    def write(name,desc,rows,field=None,unit=''):
        if not rows:return
        path=OUT/(name+'.kmz');path.write_bytes(e.kmz(name.replace('_',' '),desc,rows,field,unit));names.append(path.name);print(name,len(rows))
    ps,_=p.load('psmsl');cat=ps['catalog'];lookup={r['id']:r for r in cat}
    write('global_tide_gauge_catalog','PSMSL historical RLR station locations, not current availability',cat)
    write('indian_tide_gauge_catalog','PSMSL RLR historical India mainland/island catalogue',[r for r in cat if r['india']])
    last=ps['series']['1423'][-1];write('mangaluru_panambur_rlr','PSMSL station 1423 historical monthly local RLR in mm; no current observation',[dict(**lookup['1423'],**last)],'rlr_mm','mm local RLR')
    latest=[];res=[];pred=[];ext=[]
    for code in p.STATIONS:
        o,w=p.load('tide_'+code);st=o['station'];ob,pr=a.frames(o)
        if len(ob):
            v=ob.iloc[-1];latest.append(dict(**st,time=v.time,observed_m=float(v.value_m),quality=v.quality,cache=w))
            q=ob.rename(columns={'value_m':'observed_m'});s=a.extremes(q);ext.append(dict(**st,time=s['peak_utc'],max_m=s['max_m'],samples=s['n'],window_start=o['first_obs'],window_end=o['last_obs']))
        q=a.matched(o)
        if len(q):
            v=q.iloc[-1];res.append(dict(**st,time=v.time,residual_m=float(v.residual_m),observed_m=float(v.observed_m),predicted_m=float(v.predicted_m),quality=v.quality))
        q=pr[pr.time>o['last_obs']]
        if len(q):
            v=q.loc[q.value_m.idxmax()];pred.append(dict(**st,time=v.time,predicted_m=float(v.value_m),window_end=o['last_prediction']))
    write('noaa_latest_observations','Each value references its own station-local MSL; do not compare absolute elevations between stations',latest,'observed_m','m')
    write('noaa_tide_prediction_window_peaks','Astronomical prediction maxima after last observation, not total-water-level forecast',pred,'predicted_m','m')
    write('noaa_latest_tidal_residual','Matched observed minus astronomical tide; includes multiple effects, not pure storm surge',res,'residual_m','m')
    write('noaa_short_window_observed_peaks','Short sampled window maximum, not return level or flood warning',ext,'max_m','m')
    hist,_=p.load('historical');q=a.matched(hist);v=q.loc[q.residual_m.idxmax()]
    write('historical_2012_residual_peak','Historical Hurricane Sandy period, The Battery; residual not pure surge',[dict(**hist['station'],time=v.time,residual_m=float(v.residual_m),observed_m=float(v.observed_m),predicted_m=float(v.predicted_m))],'residual_m','m')
    trend=[]
    for k,rows in ps['series'].items():
        q=a.annual_rlr(rows);s=a.trend(q)
        if s:trend.append(dict(**lookup[k],**{x:y for x,y in s.items() if x!='fit'}))
    write('relative_sea_level_trends','PSMSL relative local RLR OLS complete years, station flags retained; no uncertainty or attribution',trend,'rate_mm_year','mm/year')
    sla,_=p.load('altimetry')
    for grid in ['global','regional']:
        write('radar_altimetry_'+grid,'NOAA RADS gridded SLA; relative product reference, not gauge MSL; '+sla['last_time'],[r for r in sla['rows'] if r['grid']==grid],'sla_m','m SLA')
    e.atlas(OUT/'coastal_observation_atlas.kml',names);e.atlas(OUT/'coastal_observation_live_network.kml',names,True)
if __name__=='__main__':main()
