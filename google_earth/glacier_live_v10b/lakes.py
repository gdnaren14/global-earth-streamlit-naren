"""Hi-MAG historical inventory. Candidate matches are not confirmed lake identities."""
import pandas as pd
import numpy as np
from . import ARCH
from .optical import verified
def load():
 p=ARCH/'himag_2008_2017.csv.gz';m=verified(p,ARCH/'himag_metadata.json')
 d=pd.read_csv(p)
 if len(d)!=m['rows'] or d.duplicated(['year','source_row']).any():raise ValueError('Invalid source row identities')
 return d,m
def select(d,year,region='All',min_area=0):
 if not 2008<=year<=2017 or min_area<0:raise ValueError('Invalid selection')
 return d[(d.year==year)&(d.area_m2>=min_area)&d.valid_geometry&(d.subregion.eq(region) if region!='All' else True)].copy()
def matches(d,first=2008,last=2017,region='All',distance=300):
 if not 2008<=first<last<=2017 or not 0<distance<=1000:raise ValueError('Invalid years or match distance')
 a,b=[select(d,t,region) for t in (first,last)]
 for year in (first,last):
  original=d[d.year==year];dups=original.loc[original.lake_id.duplicated(keep=False),'lake_id']
  if year==first:a=a[a.lake_id.notna()&~a.lake_id.isin(dups)]
  else:b=b[b.lake_id.notna()&~b.lake_id.isin(dups)]
 x=a.merge(b,on='lake_id',suffixes=('_first','_last'),validate='one_to_one')
 x['centroid_shift_m']=np.hypot(x.x_last-x.x_first,x.y_last-x.y_first)
 x=x[(x.centroid_shift_m<=distance)&(x.subregion_first==x.subregion_last)&(x.area_m2_first>0)&(x.area_m2_last>0)].copy()
 x['area_change_m2']=x.area_m2_last-x.area_m2_first;x['change_pct']=100*x.area_change_m2/x.area_m2_first
 return x.sort_values('area_change_m2',ascending=False)
def review(x,min_area=100000,min_change=20000,pct=20):
 if min_area<0 or min_change<0 or pct<0:raise ValueError('Invalid thresholds')
 return x[(x.area_m2_last>=min_area)&(x.area_change_m2>=min_change)&(x.change_pct>=pct)].copy()
