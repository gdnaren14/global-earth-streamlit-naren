"""Independent pages; no secrets or heavy downloads handled by Streamlit."""
import json,hashlib,io
from datetime import date,timedelta,datetime,timezone
import numpy as np
import pandas as pd
import streamlit as st
import matplotlib.pyplot as plt
from . import DATA,ROOT
from . import insar,products,gnss,exports,demo,acquisition

def table(rows):st.dataframe(pd.DataFrame(rows),use_container_width=True,hide_index=True)
def chart(a,title,cmap='viridis',vmin=None,vmax=None,unit=''):
    fig,ax=plt.subplots(figsize=(9,4.8));im=ax.imshow(a,cmap=cmap,vmin=vmin,vmax=vmax,interpolation='nearest');ax.set_title(title);ax.set_xlabel('Raster column');ax.set_ylabel('Raster row');fig.colorbar(im,ax=ax,label=unit);fig.tight_layout();st.pyplot(fig);plt.close(fig)

def catalog(region=None,source=None):
    from live_engine.eqsat_v10a import catalogue as c
    local,label=c.load_local()
    if not local:st.info('Install EQSAT-LIVE-V1.0A and run its catalogue updater first.');return []
    st.caption(f'{label} · catalogue checked {local["checked_utc"]}; not image pixels')
    areas={a['id']:a for a in local['areas']}
    if not region:
        region=st.selectbox('Study region',list(areas),format_func=lambda k:areas[k]['label'])
    if region not in areas:st.info('Region not present in snapshot');return []
    a=areas[region]
    if a['event']:st.write(f"Catalogue anchor: {a['event']['place']} · {a['event']['time_utc']} · M {a['event']['mag']}")
    else:st.caption('No earthquake anchor in snapshot')
    rows=[]
    for p in local['packets']:
        if p['region_id']==region and (source is None or p['source'] in source):
            for r in p['rows']:
                rows.append({k:v for k,v in r.items() if k!='polygons'}|{'relation':c.relation(r,a['event']),'retrieved_utc':p['retrieved_utc'],'status':p['status']})
    if rows:table(rows)
    else:st.info('No matching metadata records')
    return rows

def acquisition_page(kind):
    st.write('Register at [NASA Earthdata Login](https://urs.earthdata.nasa.gov/), accept ASF access terms in [Vertex](https://search.asf.alaska.edu/), then generate an Earthdata token. Keep it local.')
    st.code("pip install -r requirements_eqsat_v10b_local.txt\n# Windows PowerShell: temporarily assign token to EARTHDATA_TOKEN\n$secret = Read-Host 'Earthdata token' -AsSecureString\n$env:EARTHDATA_TOKEN = [System.Net.NetworkCredential]::new('', $secret).Password\npython scripts/download_eqsat_v10b.py <product_url> --dest local_products --max-gb 5\nRemove-Item Env:EARTHDATA_TOKEN\nRemove-Variable secret",language='powershell')
    st.caption('Local opt-in download. Large source data must not be committed to GitHub. No token is read, rendered or sent by this page.')
    if kind=='auth':
        st.link_button('ASF download documentation','https://docs.asf.alaska.edu/asf_search/downloading/');return
    source={'s1':['sentinel1_slc'],'nisar':['nisar_gunw','nisar_gslc']}[kind]
    rows=catalog(source=source)
    if rows:
        valid=[]
        for i,r in enumerate(rows):
            try:acquisition.checked_url(r['url']);valid.append(i)
            except (ValueError,TypeError):pass
        if valid:
            idx=st.selectbox('Select product URL for local download',valid,format_func=lambda i:rows[i]['id'])
            st.code('python scripts/download_eqsat_v10b.py "'+rows[idx]['url']+'" --dest local_products --max-gb 5',language='powershell')
    st.warning('SLC and GSLC are complex acquisitions, not interferograms. Raw pair processing requires dedicated SNAP/ISCE/HyP3 tooling. GUNW is a processed interferogram, not verified earthquake motion.')

def choose_grid():
    mode=st.radio('Data source',['No product loaded','GUNW HDF5 subset','Aligned GeoTIFF layers','Synthetic training fixture'])
    if mode=='No product loaded':st.info('Select a product or the explicit training fixture. No ground movement inferred from catalogue metadata.');return None,None
    if mode=='Synthetic training fixture':st.warning('SYNTHETIC — numerical training only; not an earthquake measurement.');return demo.grid(),{'data_class':'SYNTHETIC','input_sha256':[]}
    if mode=='GUNW HDF5 subset':
        f=st.file_uploader('GUNW HDF5 file (≤120 MB)',type=['h5','hdf5'])
        if f is None:return None,None
        if f.size>products.MAX_UPLOAD:raise ValueError('Browser file cap 120 MB; use local subset tool instead')
        b=f.getvalue();paths=products.hdf_inventory(io.BytesIO(b))
        if not paths:raise ValueError('No supported NISAR GUNW unwrapped phase dataset found')
        p=st.selectbox('Unwrapped phase dataset',paths);h,w=products.gunw_shape(io.BytesIO(b),p)
        r0=st.number_input('Start row',0,max(0,h-2),0);c0=st.number_input('Start column',0,max(0,w-2),0)
        rh=st.number_input('Rows',2,min(2000,h-int(r0)),min(1000,h-int(r0)));cw=st.number_input('Columns',2,min(2000,w-int(c0)),min(1000,w-int(c0)))
        return products.read_gunw(io.BytesIO(b),p,'User-supplied '+f.name,(int(r0),int(r0+rh),int(c0),int(c0+cw))),{'data_class':'USER-SUPPLIED, source not independently authenticated','input_sha256':[hashlib.sha256(b).hexdigest()],'dataset':p,'window':[int(r0),int(r0+rh),int(c0),int(c0+cw)]}
    st.caption('Use single-band north-up aligned phase (radians), coherence (0–1) and connected-component ID TIFFs. All grids and CRS must match.')
    files=[st.file_uploader(n,type=['tif','tiff'],key='raster'+str(i)) for i,n in enumerate(['Unwrapped phase','Coherence','Connected components'])]
    if not all(files):return None,None
    bs=[f.getvalue() for f in files]
    if any(len(b)>products.MAX_UPLOAD for b in bs):raise ValueError('Each browser file must be ≤120 MB')
    return products.read_tiffs(*bs),{'data_class':'USER-SUPPLIED, source not independently authenticated','input_sha256':[hashlib.sha256(b).hexdigest() for b in bs]}
def radar(kind):
    try:
        grid,meta=choose_grid()
        if grid is None:return
        if grid.source.startswith('SYNTHETIC'):
            meta['data_class']='SYNTHETIC';st.warning('SYNTHETIC training product — not real observations.')
        st.caption(f'{grid.source} | EPSG:{grid.epsg} | grid {grid.phase.shape} | wavelength from product: {grid.wavelength}')
        threshold=st.slider('Minimum coherence',0.,1.,.4,.05)
        q=insar.quality(grid,threshold);st.json(q)
        if kind=='phase':chart(grid.phase,'Unwrapped phase','twilight',unit='radian');return
        if kind=='quality':chart(grid.coherence,'Coherence magnitude','viridis',0,1,'0–1');chart(np.where(insar.valid_mask(grid,threshold),grid.components,np.nan),'Valid connected component IDs','tab20',unit='ID');return
        st.warning('Positive LOS is increasing radar range (away from sensor). Reference a stable compatible connected component, verify product phase convention, and evaluate atmospheric, ionospheric and topographic residuals. This is relative line-of-sight motion, not vertical motion or confirmed coseismic displacement.')
        n,m=grid.phase.shape;r=st.number_input('Reference row',0,n-1,min(10,n-1));c=st.number_input('Reference column',0,m-1,min(10,m-1))
        radius=st.number_input('Reference patch radius (pixels)',0,30,2)
        lam=st.number_input('Radar wavelength (metres; verify product)',.01,1.,float(grid.wavelength or .0555),.0001,format='%.5f')
        sign=st.selectbox('Verified phase-to-LOS convention',['Not verified','+ phase means positive LOS motion','− phase means positive LOS motion'])
        dates=st.text_input('Reference and secondary acquisition dates / timestamps (from product; required for context)')
        confirmed=st.checkbox('I verified stable reference, wavelength, sign, dates and product-specific masking conventions')
        if sign=='Not verified' or not confirmed or not dates.strip():st.info('Confirm metadata and reference before calculating LOS.');return
        arr,detail=insar.displacement(grid,threshold,(int(r),int(c)),lam,1 if sign.startswith('+') else -1,int(radius))
        meta.update(detail,source=grid.source,acquisition_dates=dates,epsg=int(grid.epsg),unit='m',interpretation='Relative LOS phase conversion; corrections not applied; no causal attribution')
        vmax=st.number_input('Colour scale ± mm',1.,10000.,100.,1.)
        chart(arr*1000,'Relative LOS — '+meta['data_class'],'RdBu_r',-vmax,vmax,'mm')
        st.json(meta)
        st.download_button('Download georeferenced LOS GeoTIFF',exports.geotiff(grid,arr,meta),'relative_los.tif','image/tiff')
        st.download_button('Download metadata JSON',json.dumps(meta,indent=2),'los_provenance.json','application/json')
        try:st.download_button('Download Google Earth KMZ overlay',exports.kmz(grid,arr,meta,vmax),'relative_los.kmz','application/vnd.google-earth.kmz')
        except ValueError as e:st.warning(str(e))
    except (ValueError,OSError,RuntimeError,ImportError,OverflowError) as e:st.error('Product not processed: '+str(e)[:300])

def station_page(region=None):
    st.caption('IGS20 daily final position solutions from Nevada Geodetic Laboratory (NGL); typically delayed. Cite Blewitt et al. 2018 and original station operators.')
    stations={k:v for k,v in gnss.STATIONS.items() if region is None or v['region']==region}
    table([{'station':c,**r,'station_page':f'https://geodesy.unr.edu/NGLStationPages/stations/{c}.sta'} for c,r in stations.items()])
    if stations:
        fig,ax=plt.subplots(figsize=(8,3.5))
        for code,r in stations.items():
            ax.scatter(r['lon'],r['lat'],s=65);ax.annotate(code,(r['lon'],r['lat']),xytext=(5,5),textcoords='offset points')
        ax.set_xlim(-180,180);ax.set_ylim(-90,90);ax.set_xlabel('Longitude');ax.set_ylabel('Latitude');ax.grid(alpha=.3);ax.set_title('Verified station coordinates (not epicentres)');st.pyplot(fig);plt.close(fig)
    try:
        status=json.loads((DATA/'gnss/status.json').read_text());st.caption('Last scheduler check '+status['checked_utc']);table([r for r in status['stations'] if r['station'] in stations])
    except (OSError,ValueError,KeyError):st.info('No scheduler status snapshot yet.')
    st.download_button('Station locations KML',exports.stations_kml(stations),'gnss_stations.kml','application/vnd.google-earth.kml+xml')
    mode=st.radio('Position data',['Published station snapshot','Upload normalized CSV','Synthetic training fixture'])
    dr={};data_class=None
    try:
        if mode=='Published station snapshot':
            code=st.selectbox('Station',list(stations))
            p=gnss.load_packet(DATA/'gnss'/(code+'.json'),code);rows=p['rows']
            data_class='NGL IGS20 daily final solutions';dr={'source_url':p['source_url'],'source_sha256':p['source_sha256'],'last_source_date':p['last_source_date'],'retrieved_utc':p['retrieved_utc']}
            st.json(dr)
            age=(datetime.now(timezone.utc).date()-date.fromisoformat(p['last_source_date'])).days
            if age>20:st.warning(f'Latest solution is {age} days old. It is not current.')
        elif mode=='Upload normalized CSV':
            f=st.file_uploader('Station coordinates/uncertainties CSV',type='csv')
            st.code(','.join(gnss.FIELDS),language='text')
            if not f:return
            if f.size>5_000_000:raise ValueError('CSV too large')
            rows=gnss.parse_csv(f.getvalue());code=st.selectbox('Choose station',sorted(set(r['station'] for r in rows)));rows=[r for r in rows if r['station']==code]
            frame=st.text_input('Reference frame and processing provenance')
            if not frame:return
            data_class='USER-SUPPLIED CSV: '+frame;dr={'source_sha256':hashlib.sha256(f.getvalue()).hexdigest()}
        else:
            st.warning('SYNTHETIC — no station or real event represented');rows=demo.positions();code='SYN1';data_class='SYNTHETIC'
        st.caption(data_class+' | relative to first sample; millimetres')
        df=pd.DataFrame(rows);df['date']=pd.to_datetime(df['date']);pos=df.set_index('date')[gnss.FIELDS[2:5]];st.line_chart((pos-pos.iloc[0])*1000)
        st.download_button('Download station position CSV',gnss.csv_bytes(rows),code+'_positions.csv','text/csv')
        evt=st.date_input('Event date (UTC; day excluded)',date.fromisoformat(rows[len(rows)//2]['date']))
        days=st.slider('Days before and after',3,90,14)
        try:
            res=gnss.contrast(rows,evt,days);res.update(data_class=data_class,**dr);st.json(res)
            if code in stations and mode=='Published station snapshot':st.download_button('Station result KML',exports.stations_kml({code:stations[code]},{code:res}),code+'_contrast.kml','application/vnd.google-earth.kml+xml')
            st.download_button('Contrast report JSON',json.dumps(res,indent=2),'gnss_contrast.json','application/json')
        except ValueError as e:st.info(str(e))
    except FileNotFoundError:st.warning('No valid GNSS snapshot. The updater could not acquire a station solution yet. Use verified uploaded positions or the marked training fixture.')
    except (ValueError,KeyError) as e:st.error(str(e))
def optical():
    st.write('Select same-band, same-grid, same-CRS pre/post GeoTIFFs after cloud/shadow masking and radiometric calibration. Difference is not verified damage.')
    files=[st.file_uploader(n,type=['tif','tiff'],key=n) for n in ['Before','After']]
    before=st.date_input('Before acquisition date',date.today()-timedelta(days=10));after=st.date_input('After acquisition date',date.today())
    sb=st.number_input('Before scale',min_value=.00000001,value=1.,format='%.8f');sa=st.number_input('After scale',min_value=.00000001,value=1.,format='%.8f')
    ob=st.number_input('Before offset',value=0.);oa=st.number_input('After offset',value=0.)
    confirmed=st.checkbox('I verified same spectral band, alignment, units and cloud/shadow masks')
    if all(files) and confirmed:
        try:
            if before>=after:raise ValueError('Before date must precede after date')
            a,b,d=products.optical_compare(*[f.getvalue() for f in files],sb,sa,ob,oa)
            both=np.concatenate([a[np.isfinite(a)],b[np.isfinite(b)]]);low,high=np.percentile(both,[2,98]);lim=max(1e-9,float(np.nanpercentile(abs(d),98)))
            chart(a,'Before','gray',low,high);chart(b,'After','gray',low,high);chart(d,'After minus before','RdBu_r',-lim,lim,'calibrated input units')
            st.caption('Difference may include seasonal, viewing, illumination or residual cloud effects.')
        except (ValueError,OSError,RuntimeError) as e:st.error(str(e))
def bhoonidhi():
    st.write('ISRO publishes NISAR S-band data through the [Bhoonidhi portal](https://bhoonidhi.nrsc.gov.in/NISAR/). Authorized programmatic access depends on your account; this version does not invent an API endpoint or transmit credentials.')
    st.write('Download GUNW HDF5 if available or export same-grid unwrapped phase, coherence and connected component layers using provider/QGIS tools. Use the analyzer with verified wavelength and sign.')
    radar('los')
def regional(region):
    st.write('Review latest catalogue event and satellite products, then check independently acquired GNSS solutions. A regional station is not a local epicentral measurement.')
    catalog(region=region.lower())
    station_page(region)
def page(kind):
    titles={'auth':'NASA Earthdata authentication','s1':'Sentinel-1 product acquisition','nisar':'NISAR interferogram acquisition','phase':'InSAR phase visualization','quality':'InSAR coherence and quality','los':'Relative LOS displacement','bhoonidhi':'ISRO Bhoonidhi product integration','gnss':'GNSS station displacement','karnataka':'Karnataka deformation monitoring','peru':'Peru deformation monitoring','optical':'Pre/post optical comparison','export':'Google Earth deformation overlays'}
    st.title(titles[kind]);st.caption('EQSAT-LIVE-V1.0B | research and visualization, not earthquake prediction')
    if kind in ('auth','s1','nisar'):acquisition_page(kind)
    elif kind in ('phase','quality','los','export'):radar(kind)
    elif kind=='bhoonidhi':bhoonidhi()
    elif kind=='gnss':station_page()
    elif kind in ('karnataka','peru'):regional(kind.capitalize())
    elif kind=='optical':optical()
