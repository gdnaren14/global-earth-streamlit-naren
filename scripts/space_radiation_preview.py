"""Optional standalone preview generation; pip install matplotlib first."""
from live_engine.space_radiation_live import DATA, read, observations, series, utc, UTC
import argparse
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
def plot(archive,dest):
    d=read(archive)
    plt.rcParams.update({'font.size':11,'font.family':'DejaVu Sans','axes.labelcolor':'#d7e3f0','xtick.color':'#a9bcd0','ytick.color':'#a9bcd0','axes.edgecolor':'#30465b','text.color':'#edf3f8','axes.titlecolor':'#edf3f8'})
    fig,axs=plt.subplots(2,1,figsize=(12.6,7.5),sharex=True);fig.patch.set_facecolor('#101b2b')
    fig.text(.08,.94,'GOES space radiation • measured particle flux',size=22,weight='bold')
    fig.text(.08,.903,'NOAA SWPC  |  Historical spacecraft observations  |  Archive assembled '+d['retrieved_at'],size=10,color='#a9bcd0')
    colors={18:'#70c6fa',19:'#ffae60'}
    for ax,(sp,en) in zip(axs,[('protons',10),('electrons',2)]):
        ax.set_facecolor('#18293b')
        rr=[x for x in observations(d,sp) if x['energy_mev']==en]
        for (role,sat,_,_),rows in series(rr).items():
            ax.plot([utc(r['time_tag']) for r in rows],[r['flux'] if r['flux']>0 else float('nan') for r in rows],color=colors.get(sat),linewidth=1.6,label=f'GOES-{sat} · {role}')
        ax.set_yscale('log');ax.grid(alpha=.19);ax.set_title(f'Integral {sp} ≥ {en} MeV',loc='left',pad=13,size=14,weight='bold')
        ax.set_ylabel('particles cm⁻² s⁻¹ sr⁻¹')
        leg=ax.legend(loc='lower right',bbox_to_anchor=(1,1.015),borderaxespad=0,frameon=False,ncol=2)
        for t in leg.get_texts():t.set_color('#d7e3f0')
    axs[-1].xaxis.set_major_locator(mdates.HourLocator(interval=4,tz=UTC));axs[-1].xaxis.set_major_formatter(mdates.DateFormatter('%d %b %H:%M',tz=UTC));axs[-1].set_xlabel('Observation time (UTC)')
    fig.text(.08,.027,'Flux is not radiation dose or evidence of terrestrial nuclear leakage. No global interpolation is applied.',size=10,color='#a9bcd0')
    fig.subplots_adjust(left=.11,right=.96,top=.83,bottom=.12,hspace=.38)
    fig.savefig(dest,dpi=150,facecolor=fig.get_facecolor());plt.close(fig)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--file',default=DATA/'historical'/'goes_20261219.json')
    p.add_argument('--output',default='space_radiation_preview.png');a=p.parse_args();plot(a.file,a.output)
