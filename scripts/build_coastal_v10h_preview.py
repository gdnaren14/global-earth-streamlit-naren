"""Create a four-panel, dated scientific preview from bundled provider data."""
import json
import numpy as np,pandas as pd,matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from live_engine.coastal_v10h import providers as p,analysis as a
def main():
    plt.rcParams.update({'font.size':10,'axes.titlesize':12,'axes.labelsize':10})
    fig,axs=plt.subplots(2,2,figsize=(14,9),layout='constrained')
    fig.suptitle('COASTAL-V1.0H | Tide gauges, coastal observations and sea level',fontsize=17,fontweight='bold',color='#17354e')
    ps,_=p.load('psmsl');cat=pd.DataFrame(ps['catalog']);india=cat[cat.india]
    ax=axs[0,0];ax.set_facecolor('#e9f2f5')
    for ft in json.loads((p.DATA/'archive/natural_earth_coastlines.geojson').read_text())['features']:
        g=ft['geometry'];lines=[g['coordinates']] if g['type']=='LineString' else g['coordinates'] if g['type']=='MultiLineString' else []
        for line in lines:
            z=np.array(line)
            if z[:,0].max()<66 or z[:,0].min()>96 or z[:,1].max()<5 or z[:,1].min()>26:continue
            for seg in np.split(z,np.where(abs(np.diff(z[:,0]))>180)[0]+1):
                if len(seg)>1:ax.plot(seg[:,0],seg[:,1],c='#8a9aa5',lw=.65)
    ax.scatter(india.lon,india.lat,s=22,c='#197c91',label='PSMSL RLR catalogue');m=india[india.id=='1423'];ax.scatter(m.lon,m.lat,s=70,c='#c16a2c',marker='*',label='Panambur');ax.set(xlim=(66,96),ylim=(5,26),xlabel='Longitude °E',ylabel='Latitude °N',title='Indian coastal gauge catalogue • historical locations');ax.legend(loc='lower right',fontsize=9)
    ax=axs[0,1];q=a.annual_rlr(ps['series']['1423']);s=a.trend(q);ax.plot(q.year,q.annual_mm,'o',c='#1a748d',ms=4,label='Complete unflagged years');ax.plot(q.year,s['fit'],'--',c='#c16a2c',label=f"OLS: {s['rate_mm_year']:+.2f} mm/yr");ax.set(title='Mangaluru Panambur • PSMSL station 1423',xlabel='Calendar year',ylabel='Annual local RLR (mm)');ax.legend(fontsize=9)
    ax=axs[1,0];o,_=p.load('tide_8518750');q=a.matched(o);t=pd.to_datetime(q.time,utc=True);ax.plot(t,q.observed_m,c='#18748b',label='Preliminary/verified obs.');ax.plot(t,q.predicted_m,c='#cc7a3b',label='Astronomical tides');ax.set(title='The Battery, New York • NOAA CO-OPS, Dec 22–24 UTC',ylabel='m relative to local MSL',xlabel='UTC');ax.legend(fontsize=9);ax.tick_params(axis='x',rotation=18)
    ax=axs[1,1];o,_=p.load('historical');q=a.matched(o);ax.plot(pd.to_datetime(q.time,utc=True),q.residual_m,c='#274e7c');ax.axhline(0,c='#8e9aa5',lw=.8);ax.set(title='The Battery • Oct 26–Nov 2, 2012 (historical)',ylabel='Observed − astronomical tide (m)',xlabel='UTC • residual, not pure surge');ax.tick_params(axis='x',rotation=18)
    for ax in axs.flat:ax.grid(alpha=.16)
    out=p.ROOT/'google_earth/coastal_v10h/coastal_observation_preview.png';fig.savefig(out,dpi=155);plt.close(fig);print(out)
if __name__=='__main__':main()
