"""CPU-only Streamlit pages for research, no operational hazard attribution."""
import io,json
import numpy as np,pandas as pd,streamlit as st,matplotlib.pyplot as plt
from . import DATA,ROOT,demo,timeseries as ts,ingest,exporters as ex,regional,archive
TITLES=['Persistent Scatterer Candidate Analysis','Small Baseline Subset InSAR','MintPy Time Series Integration','LiCSAR and LiCSBAS Integration','Long Term LOS Velocity Mapping','Himalayan Tectonic Deformation','Western Ghats Ground Deformation','Mining Area Ground Deformation Research','Reservoir Deformation and Seismicity Research','Post Seismic Deformation Analysis','Global Surface Displacement Archive','Integrated Earthquake Geodetic Digital Twin']
def maps(items):
    fig,axes=plt.subplots(1,len(items),figsize=(4.4*len(items),3.6),squeeze=False,layout='constrained')
    for ax,(title,a,cm,unit) in zip(axes.ravel(),items):
        im=ax.imshow(a,cmap=cm);ax.set_title(title);ax.set_xlabel('Pixel column');ax.set_ylabel('Pixel row');fig.colorbar(im,ax=ax,shrink=.75,label=unit)
    st.pyplot(fig);plt.close(fig)
def data_source(region='global'):
    mode=st.radio('Data source',['Synthetic example','Upload geocoded MintPy HDF5'],key='cube_source')
    if mode=='Synthetic example':
        c=demo.make(region);st.warning('SYNTHETIC: fictional data, no measured deformation or event association.');return c
    f=st.file_uploader('Geocoded MintPy timeseries.h5 (max 80 MB)',type=['h5','hdf5'])
    src=st.text_input('Product provenance / frame / processor version')
    if f is None or not src.strip() or not st.checkbox('I confirmed standard MintPy LOS sign, spatial and temporal reference, masks and preprocessing.'):return None
    if f.size>80_000_000:raise ValueError('Upload exceeds 80 MB')
    return ingest.mintpy(io.BytesIO(f.getvalue()),'USER SUPPLIED (unverified): '+src)
def velocity(c,download=True):
    st.caption(c.source+' | '+c.notes);st.caption(f'{c.dates[0]} – {c.dates[-1]} | WGS84 {min(c.x):.4f}…{max(c.x):.4f}° longitude, {min(c.y):.4f}…{max(c.y):.4f}° latitude')
    if len(c.dates)<3:raise ValueError('At least three epochs required')
    v,se,n=ts.velocity_map(c.dates,c.values,min(5,len(c.dates)))
    maps([('Relative LOS velocity',v*1000,'RdBu_r','mm/year'),('Conditional trend SE',se*1000,'magma','mm/year')]);st.metric('Valid velocity pixels',int(np.isfinite(v).sum()))
    if download:
        st.download_button('Download velocity GeoTIFF',ex.geotiff(c,v),'relative_velocity.tif');st.download_button('Download Google Earth KMZ',ex.kmz(c,v),'relative_velocity.kmz')
    return v
def pixel(c):
    r=int(st.number_input('Pixel row',0,len(c.y)-1,len(c.y)//2));j=int(st.number_input('Pixel column',0,len(c.x)-1,len(c.x)//2))
    st.caption(f'Pixel center: {c.y[r]:.5f}°, {c.x[j]:.5f}°');return c.values[:,r,j]
def line(c,y,pred=None):
    d={'LOS mm':np.asarray(y)*1000}
    if pred is not None:d['Model mm']=np.asarray(pred)*1000
    st.line_chart(pd.DataFrame(d,index=pd.to_datetime(c.dates)))
def stack_form():
    mode=st.radio('Input',['Synthetic pair stack','Upload prepared NPZ pair stack'])
    if mode=='Synthetic pair stack':
        st.warning('SYNTHETIC pairs — not observations.');c,p,z,q=demo.network();return c,p,z,q
    f=st.file_uploader('Prepared stack NPZ (dates, pairs, delta_m, coherence, x, y)',type='npz')
    src=st.text_input('Source / frame / processing provenance')
    if f is None or not src.strip() or not st.checkbox('I verified chronology, same frame, unwrapped component consistency, metre units, positive away, common grid and spatial referencing.'):return
    if f.size>32_000_000:raise ValueError('Upload too large')
    a=ingest.load_npz(io.BytesIO(f.getvalue()),['dates','pairs','delta_m','coherence','x','y']);d=a['dates'].astype(str).tolist();p=[tuple(x) for x in a['pairs'].astype(str).tolist()]
    if a['delta_m'].ndim!=3 or len(d)*np.prod(a['delta_m'].shape[1:])>ts.MAX_ELEMENTS:raise ValueError('Oversized output')
    c=ingest.validate(ingest.Cube(d,np.zeros((len(d),*a['delta_m'].shape[1:])),a['x'],a['y'],'USER SUPPLIED (unverified): '+src,'Prepared same-frame pairs; user confirmed sign and reference.'))
    return c,p,a['delta_m'],a['coherence']
def page(k):
    st.title(TITLES[k]);st.caption('EQSAT-LIVE-V1.0D · Geodetic research. Positive LOS = increased radar range (away from satellite). Not earthquake prediction.')
    try:
        if k==0:
            mode=st.radio('Input',['Synthetic stacks','Upload prepared NPZ'])
            if mode=='Synthetic stacks':a,p=demo.scatterers();st.warning('SYNTHETIC amplitude and residual phase stack.')
            else:
                f=st.file_uploader('NPZ amplitude, phase_residual (radians)',type='npz')
                if not f or not st.checkbox('Common calibrated amplitude and residual phase verified.'):return
                if f.size>32_000_000:raise ValueError('Upload too large')
                z=ingest.load_npz(io.BytesIO(f.getvalue()),['amplitude','phase_residual']);a,p=z['amplitude'],z['phase_residual'];st.info('USER SUPPLIED — unverified')
            da0=st.slider('Maximum amplitude dispersion',.05,.8,.25,.05);q0=st.slider('Minimum circular phase stability',.1,1.,.75,.05)
            da,q,m=ts.candidate_metrics(a,p,da0,q0);maps([('Amplitude dispersion',da,'viridis','ratio'),('Phase stability',q,'viridis','0–1'),('Candidate mask',m,'gray','flag')]);st.metric('Candidate pixels',int(m.sum()));st.caption('Candidate screening only, not StaMPS or a complete PS solution.');return
        if k==1:
            v=stack_form()
            if v is None:return
            c,p,z,q=v;limit=st.number_input('Max temporal baseline days',1,3650,150);threshold=st.slider('Minimum coherence',.05,1.,.4,.05);r=int(st.number_input('Stable reference row',0,z.shape[1]-1,0));j=int(st.number_input('Stable reference column',0,z.shape[2]-1,0))
            a,m=ts.invert(c.dates,p,z,q,threshold,limit,(r,j));c=ingest.Cube(c.dates,a,c.x,c.y,c.source,c.notes+' Reference pixel '+str((r,j)))
            maps([('Final displacement',a[-1]*1000,'RdBu_r','mm'),('Pair closure residual RMS',m['residual_rms_m']*1000,'magma','mm'),('Pair support',m['pair_count'],'viridis','pairs')]);st.metric('Complete connected pixels',m['complete_pixels']);st.caption(m['note']);velocity(c);return
        if k==2:
            st.link_button('MintPy official documentation','https://mintpy.readthedocs.io/en/stable/');st.code('smallbaselineApp.py reviewed_smallbaseline.cfg')
            st.caption('Run MintPy locally with verified unwrapped stacks, geometry and reference. This importer reads geocoded degree-coordinate HDF5, standard positive-toward values are sign-inverted. The full MintPy engine was not executed here.')
            c=data_source()
            if c is None:return
            line(c,pixel(c));velocity(c);return
        if k==3:
            st.link_button('COMET LiCSAR products','https://comet.nerc.ac.uk/comet-lics-portal-product-details/');st.link_button('LiCSBAS source and documentation','https://github.com/yumorishita/LiCSBAS2')
            st.caption('Local same-frame raster import; external LiCSBAS processing not run. Chronology, masks and connected components must be reviewed first.')
            mode=st.radio('Pair data',['Synthetic LiCSAR-format pair','Upload real pair TIFFs'])
            if mode=='Synthetic LiCSAR-format pair':
                a=sorted((DATA/'fixtures').glob('SYNTHETIC_*.geo.unw.tif'))[0];b=a.with_name(a.name.replace('geo.unw','geo.cc'));pa,co=a.read_bytes(),b.read_bytes();st.warning('SYNTHETIC pair, not COMET data.')
            else:
                a=st.file_uploader('Unwrapped phase GeoTIFF (radians)',type=['tif','tiff']);b=st.file_uploader('Coherence GeoTIFF',type=['tif','tiff'])
                if a is None or b is None or not st.checkbox('I confirmed chronological sign, common grid and valid unwrapped components.'):return
                pa,co=a.getvalue(),b.getvalue()
            wl=float(st.number_input('Radar wavelength (m)',.01,1.,.0555,format='%.4f'));sign=st.selectbox('Phase-to-positive-away sign',[1,-1]);scale=st.selectbox('Coherence scale',[255,1])
            z,q,x,y=ingest.licsar_pair(pa,co,wl,sign,scale,mode!='Synthetic LiCSAR-format pair');maps([('Pair LOS change (unreferenced)',z*1000,'RdBu_r','mm'),('Coherence',q,'viridis','0–1')]);st.code('python scripts/process_licsar_eqsat_v10d.py --manifest reviewed_manifest.json --output output/licsar');return
        if k in (4,5,6,7,8,9,11):
            reg={5:'himalaya',6:'western_ghats',7:'mining',8:'reservoir'}.get(k,'global')
            if k==11:reg=st.selectbox('Research window',list(demo.REGIONS),format_func=lambda x:demo.REGIONS[x][0])
            c=data_source(reg)
            if c is None:return
            if k==9:
                y=pixel(c)
                if 'SYNTHETIC' in c.source:
                    event=c.dates[len(c.dates)//2];t=ts.years(c.dates);A,n=ts.model(c.dates,event,90);y=A@np.array([0.,.018,.024,.008])+np.random.default_rng(19).normal(0,.001,len(t));st.warning('Fictional event step and log relaxation injected for demonstration.')
                else:event=str(st.date_input('Analyst-selected event date',value=pd.to_datetime(c.dates[len(c.dates)//2]).date()))
                tau=st.number_input('Fixed log relaxation scale (days)',1,5000,90);r=ts.series_fit(c.dates,y,step_date=event,tau_days=tau);line(c,y,r['prediction_m']);st.json({k:v for k,v in r.items() if k!='prediction_m'});return
            v=velocity(c);y=pixel(c);line(c,y)
            if k==7:
                st.subheader('Target versus control region')
                # Distinct default halves; editable extents for real user data.
                xmin,xmax=float(min(c.x)),float(max(c.x));ymin,ymax=float(min(c.y)),float(max(c.y));mid=(xmin+xmax)/2
                target=[st.number_input('Target '+n,value=val,format='%.5f') for n,val in zip(('west','south','east','north'),(xmin,ymin,mid,ymax))]
                control=[st.number_input('Control '+n,value=val,format='%.5f') for n,val in zip(('west','south','east','north'),(mid,ymin,xmax,ymax))]
                a,na,_=regional.region_mean(c,target);b,nb,_=regional.region_mean(c,control);line(c,a-b);st.caption('Target minus control LOS; contrast does not identify mining or earthquake cause.');st.dataframe(pd.DataFrame({'date':c.dates,'target_pixels':na,'control_pixels':nb}))
            if k==8:
                st.subheader('Water level / deformation comparison')
                if 'SYNTHETIC' in c.source:
                    levels={d:100+2*np.sin(i/4) for i,d in enumerate(c.dates)};st.caption('Fictional water levels; no actual reservoir observations.')
                else:
                    f=st.file_uploader('Water-level CSV: date,water_level_m',type='csv')
                    if f is None:return
                    if f.size>1_000_000:raise ValueError('CSV too large')
                    df=pd.read_csv(f);levels=dict(zip(df.date.astype(str),df.water_level_m.astype(float)))
                st.json(regional.paired_levels(c.dates,y,levels));st.info('Correlation does not establish reservoir-induced seismicity. Seismic catalogues and geomechanical evidence require separate review.')
                st.link_button('USGS earthquake catalogue','https://earthquake.usgs.gov/earthquakes/search/')
                e=st.file_uploader('Optional deduplicated event CSV: time_utc,lat,lon,mag',type='csv')
                if e is not None:
                    if e.size>10_000_000:raise ValueError('Catalogue CSV too large')
                    cutoff=st.number_input('Catalogue magnitude filter',-2.,10.,2.5,.1)
                    ev=pd.read_csv(e).to_dict('records');count=regional.event_counts(c.dates,ev,[min(c.x),min(c.y),max(c.x),max(c.y)],cutoff)
                    days=np.diff(pd.to_datetime(c.dates).values).astype('timedelta64[D]').astype(float)
                    st.bar_chart(pd.DataFrame({'reported events/day':count/days},index=pd.to_datetime(c.dates[1:])))
                    st.caption('Counts use user-supplied catalogue rows, region bounds and UTC day intervals; no completeness correction, causality or induced-seismicity identification.')
            if k==11:
                q=ROOT/'data/eqsat_v10c/latest/processing_queue.json'
                if q.exists():
                    d=json.loads(q.read_text());st.metric('Prior catalogue candidate pairs',len(d.get('rows',[])));st.caption('Metadata candidate queue, separate from deformation stack; provider time '+str(d.get('checked_utc')))
                st.caption('Combined workflow: catalogue → reviewed pair selection → specialist processing → time-series import → relative velocity export. No automatic causal or near-real-time earthquake claims.')
            return
        if k==10:
            st.dataframe(pd.DataFrame(archive.PROVIDERS));p=DATA/'latest/archive_index.json'
            if p.exists():
                q=json.loads(p.read_text());st.caption(q['status']+' | '+q['indexed_utc']);st.dataframe(pd.DataFrame(q['files']));st.download_button('Download local archive index',json.dumps(q,indent=2),'archive_index.json')
            st.info('Archive contains local submitted products; synthetic files are identified explicitly. Real provider imagery requires frame selection, download, processing and review.');return
    except (ValueError,KeyError,TypeError,OSError,IndexError,RuntimeError) as e:st.error(str(e))
