"""CPU-rendered scientific pages. All bundled numerical examples are synthetic."""
import io,json,shutil
from datetime import date,timedelta
import numpy as np
import pandas as pd
import streamlit as st
import matplotlib.pyplot as plt
from . import DATA,ROOT,demo,interferometry as it,geodesy,history,science,pipeline
from live_engine.eqsat_v10b import products,exports,insar
TITLES=['ESA SNAP Processing','SAR Registration','Interferogram and Coherence','Topographic Phase Correction','Phase Unwrapping','Atmospheric Phase Correction','NISAR Ionospheric Correction','Ascending and Descending Displacement','GNSS InSAR Comparison','3D Ground Displacement','Karnataka Historical Deformation','Post Earthquake Satellite Queue']
def maps(items):
    fig,axes=plt.subplots(1,len(items),figsize=(4.1*len(items),3.7),squeeze=False,layout='constrained')
    for ax,(title,arr,cmap,unit) in zip(axes[0],items):
        im=ax.imshow(arr,cmap=cmap);ax.set_title(title);ax.set_xlabel('Column');ax.set_ylabel('Row');fig.colorbar(im,ax=ax,shrink=.75,label=unit)
    st.pyplot(fig);plt.close(fig)
def output(g,l,m):
    maps([('Relative LOS',l*1000,'RdBu_r','mm')])
    st.json(m,expanded=False)
    st.download_button('Download GeoTIFF',exports.geotiff(g,l,m),'relative_LOS.tif')
    st.download_button('Download Google Earth KMZ',exports.kmz(g,l,m,80),'relative_LOS.kmz')
def page(k):
    st.title(TITLES[k]);st.caption('EQSAT-LIVE-V1.0C · Scientific research, not an earthquake early warning or prediction service.')
    try:
        if k==0:
            st.markdown('### Local Sentinel-1 TOPS workflow')
            st.write('Read both SLC products → TOPSAR-Split → Apply-Orbit-File → Back-Geocoding → ESD when required → Interferogram → TOPSAR-Deburst → TopoPhaseRemoval → multilook/filter → Write → SNAPHU unwrapping → terrain correction/export.')
            st.write('SNAP gpt on server:',shutil.which('gpt') or 'Not installed');st.write('SNAPHU on server:',shutil.which('snaphu') or 'Not installed')
            st.link_button('ESA SNAP documentation','https://step.esa.int/main/doc/tutorials/')
            st.code('python scripts/snap_eqsat_v10c.py --graph my_graph.xml --product1 before.zip --product2 after.zip --output result.dim')
            st.info('Dry run by default. Export graph from your installed SNAP, review parameters, then use --execute locally. No Java/SNAP process runs in this web page.')
            return
        if k in (1,2,3,4,5):
            st.warning('SYNTHETIC training arrays. Not real satellite observations.')
            a=demo.prepared();reg=it.integer_registration(a['reference'],a['secondary'],5)
            aligned=it.translate(a['secondary'],(reg['row_shift'],reg['col_shift']))
            p,c,_=it.form_interferogram(a['reference'],aligned)
            if k==1:
                maps([('Reference amplitude',abs(a['reference']),'viridis','amplitude'),('Shifted secondary',abs(a['secondary']),'viridis','amplitude'),('Aligned secondary',abs(aligned),'viridis','amplitude')]);st.json(reg);return
            if k==2:
                maps([('Wrapped phase',p,'twilight','rad'),('Local coherence',c,'viridis','0–1')]);st.caption('Cross phase = angle(reference × conjugate(secondary)); coherence from a 5×5 support window.');return
            if k in (3,5):
                keys=[('topographic','topo')] if k==3 else [('tropospheric','tropo'),('ionospheric','iono')]
                chosen=st.multiselect('Subtract known synthetic phase screens',[x[0] for x in keys],default=[x[0] for x in keys])
                correction=[(n,a[v],False,1) for n,v in keys if n in chosen]
                after=it.remove_phase(p,correction,True) if correction else p
                maps([('Input phase',p,'twilight','rad'),('Selected screens',sum((v for _,v,_,_ in correction),np.zeros_like(p)),'coolwarm','rad'),('Residual phase',after,'twilight','rad')]);st.caption('Corrections must share the phase grid, units and verified convention.');return
            threshold=st.slider('Minimum coherence',0.,1.,.45,.05)
            u,labels,q=it.unwrap_quality(p,c,threshold);maps([('Wrapped phase',p,'twilight','rad'),('Local unwrapped phase',u,'viridis','rad'),('Components',labels,'tab20','ID')]);st.json(q);return
        if k==6:
            mode=st.radio('Data source',['Synthetic fixture','Uploaded NISAR GUNW subset'])
            if mode=='Synthetic fixture':
                st.warning('SYNTHETIC HDF5, not observed deformation.')
                f=DATA/'fixtures/SYNTHETIC_IONO_GUNW.h5'
            else:
                f=st.file_uploader('NISAR GUNW HDF5 (max 120 MB)',type=['h5','hdf5'])
                if f is None:return
                if f.size>120_000_000:raise ValueError('Upload exceeds 120 MB; use local subset extraction')
                f=io.BytesIO(f.getvalue())
            options=products.hdf_inventory(f)
            if not options:raise ValueError('No supported GUNW polarizations')
            path=st.selectbox('Phase dataset',options);h,w=products.gunw_shape(f,path)
            r=int(st.number_input('Start row',0,max(0,h-2),0));c=int(st.number_input('Start column',0,max(0,w-2),0))
            limit=st.slider('Maximum screen uncertainty (radians)',.1,5.,1.)
            sign=st.selectbox('Screen sign to subtract',[1,-1])
            if mode!='Synthetic fixture' and not st.checkbox('I verified this is an unapplied correction, on the same grid, in radians, with this sign.'):return
            g,sc,unc,m=science.ionosphere(f,path,(r,min(h,r+512),c,min(w,c+512)),sign,limit)
            maps([('Ionospheric phase screen',sc,'coolwarm','rad'),('Screen uncertainty',unc,'viridis','rad'),('Corrected unwrapped phase',g.phase,'viridis','rad')]);st.json(m);return
        if k in (7,8,9):
            mode=st.radio('Data source',['Synthetic example','Enter observations'])
            if mode=='Synthetic example':
                st.warning('SYNTHETIC observations with hypothetical satellite look directions.')
                rows,los,sigma,truth=demo.geometry();df=pd.DataFrame({'incidence_deg':[r[0] for r in rows],'azimuth_deg':[r[1] for r in rows],'los_m':los,'sigma_m':sigma})
            else:
                st.caption('Positive LOS = increasing radar range; azimuth is ground-to-satellite clockwise from north. Use the same target, reference and acquisition interval.')
                text=st.text_area('CSV: incidence_deg,azimuth_deg,los_m,sigma_m','incidence_deg,azimuth_deg,los_m,sigma_m\n')
                if not st.checkbox('I confirmed common reference, epoch, units, look direction and error assumptions.'):return
                df=pd.read_csv(io.StringIO(text))
            if k==7 and mode=='Synthetic example':df=df.iloc[:2]
            if k==8:df=df.iloc[:1]
            st.dataframe(df)
            A=np.array([geodesy.look_vector(r.incidence_deg,r.azimuth_deg) for r in df.itertuples()])
            if k==8:
                e=st.number_input('East (m)',value=.025 if mode=='Synthetic example' else 0.,format='%.4f');n=st.number_input('North (m)',value=-.014 if mode=='Synthetic example' else 0.,format='%.4f');u=st.number_input('Up (m)',value=.042 if mode=='Synthetic example' else 0.,format='%.4f');s=st.number_input('Independent ENU sigma (m)',min_value=.0001,value=.005,format='%.4f')
                result=geodesy.compare_gnss([e,n,u],np.eye(3)*s*s,df.los_m.iloc[0],df.sigma_m.iloc[0],A[0]);st.json(result)
            else:
                if k==7:
                    n=st.number_input('Assumed independent north prior (m)',value=0.,format='%.4f');s=st.number_input('North prior sigma (m)',min_value=0.,value=.02,format='%.4f');r=geodesy.invert(df.los_m,A,df.sigma_m,'EU',n,s)
                else:r=geodesy.invert(df.los_m,A,df.sigma_m)
                est=pd.DataFrame({'estimate_m':r['estimate_m'],'sigma_m':r['sigma_m']});st.bar_chart(est[['estimate_m']]);st.dataframe(est);st.json(r,expanded=False)
            return
        if k==10:
            mode=st.radio('Time series source',['Synthetic illustrative series','Upload CSV'])
            if mode=='Synthetic illustrative series':
                st.warning('SYNTHETIC sequence. No measured Karnataka motion is implied.');dt=[date(2026,10,1)+timedelta(days=12*j) for j in range(12)];event=date(2026,12,22);df=pd.DataFrame({'date':[str(d) for d in dt],'los_m':[.012*(d-dt[0]).days/365.25+.007*(d>=event) for d in dt],'sigma_m':.002})
            else:
                f=st.file_uploader('date,los_m,sigma_m CSV',type='csv')
                if not f:return
                if f.size>1_000_000:raise ValueError('CSV too large')
                df=pd.read_csv(f);event=st.date_input('Event date',date(2026,12,22))
                if not st.checkbox('I verified a common reference, location and LOS convention for all dates.'):return
            step=st.checkbox('Fit optional event-date step',value=True)
            r=history.fit(df.date,df.los_m,df.sigma_m,str(event) if step else None)
            st.line_chart(pd.DataFrame({'date':pd.to_datetime(r['dates']),'observed':r['observed_m'],'fit':r['fitted_m']}).set_index('date'))
            st.json(r['estimate']);st.json(r['sigma']);st.caption(r['warning']);return
        if k==11:
            q=pipeline.queue_from_catalogue()
            st.caption(f"Catalogue: {q['source']} · {q['checked_utc']}")
            st.metric('Candidate pairs requiring review',len(q['rows']));st.info(q['warning'])
            if q['rows']:
                df=pd.DataFrame([{**{k:v for k,v in r.items() if k!='event'},'event_magnitude':r['event']['mag'],'event_lat':r['event']['lat'],'event_lon':r['event']['lon'],'event_utc':r['event']['time_utc']} for r in q['rows']])
                st.dataframe(df);st.download_button('Download processing queue',json.dumps(q,indent=2),'eqsat_queue.json')
            st.subheader('Prepared-array numerical pipeline')
            st.warning('SYNTHETIC example only. Real prepared NPZ can be processed with the local CLI.')
            if st.button('Run synthetic pipeline'):
                g,l,m,*_=demo.result();output(g,l,m)
    except (ValueError,KeyError,TypeError,OSError,RuntimeError,IndexError) as e:
        st.error(str(e))
