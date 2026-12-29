"""Rebuild from raw downloaded files. Requires optional pyshp for published point data."""
from pathlib import Path
import sys,io,zipfile,hashlib,json,csv,shutil
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from live_engine.coastal_v10k import providers as p
import shapefile
R=Path(sys.argv[1] if len(sys.argv)>1 else 'raw_k')
def r(f):return (R/f).read_bytes()
def rec(f):return json.loads(r(f))
meta={**rec('meta.json'),**rec('meta2.json')}
def src(f,u=None):
    if f in meta and 'sha256' in meta[f]:
        assert p.sha(r(f))==meta[f]['sha256'];return meta[f]
    return p.provenance(u,r(f))
def put(k,o):p.atomic(p.ARCH/(k+'.json'),o);print(k,len(o['rows']),o['valid_through'],flush=True)
def simple(name,rows,date,sources):return dict(kind=name,rows=rows,valid_through=date,sources=sources,retrieved_utc=p.now().isoformat())
fs=sorted(R.glob('micro_[0-9]*.json'))
c=p.parse_count(r('micro_count.json'))
put('microplastics',p.parse_micro([f.read_bytes() for f in fs],c,[src('micro_count.json')]+[src(f.name) for f in fs],p.now().isoformat()))
b=r('river.zip');m=rec('river_figshare.json')
assert hashlib.md5(b).hexdigest()==m['files'][0]['computed_md5']
with zipfile.ZipFile(io.BytesIO(b)) as z:
    s={f.rsplit('.',1)[-1]:io.BytesIO(z.read(f)) for f in z.namelist() if f.endswith(('.shp','.shx','.dbf'))}
    rd=shapefile.Reader(**s);rows=[]
    for i,s in enumerate(rd.iterShapeRecords(),1):
        x,y=s.shape.points[0];y,x=p.point(y,x);v=float(s.record[0])
        if v<0 or v>1e8:raise ValueError('Bad modeled value')
        rows.append(dict(id=i,lat=y,lon=x,tonnes_per_year=v))
assert len(rows)==31819
put('river_plastic',simple('Meijer et al. 2021 published mid-point floating macroplastic emissions model; 31,819 modeled river mouths, not monitoring stations',rows,'2021 publication',[src('river.zip'),src('river_figshare.json')]))
c=[]
for x in csv.DictReader(io.StringIO(r('country_model.csv').decode())):
    c.append(dict(entity=x['Entity'],code=x['Code'],year=int(x['Year']),tonnes_per_year=int(x['Plastic waste emitted to the ocean'])))
put('country_plastic',simple('Meijer et al. 2021 national annual model estimates for 2019, via Our World in Data; aggregates also included, do not sum country rows with regions',c,'2019',[src('country_model.csv','https://ourworldindata.org/grapher/plastic-waste-emitted-to-the-ocean.csv'),src('country_meta.json','https://ourworldindata.org/grapher/plastic-waste-emitted-to-the-ocean.metadata.json')]))
cw=(p.DATA/'cwqi_india.csv').read_bytes();c=[]
for x in csv.DictReader(io.StringIO(cw.decode())):
    c.append({k:(v if k in ['state','year'] else int(v) if v else None) for k,v in x.items()})
put('cwqi',simple('MoSPI EnviStats India 2024 Annexures 3.1(c,d), NCCR coastal water quality index (state/UT summaries; changing sample coverage)',c,'2023-24',[dict(url='https://www.mospi.gov.in/sites/default/files/publication_reports/EnviStats_India_2024.pdf#page=183',annexures='3.1(c),(d)',table_pages='165–168',transcribed_csv_sha256=p.sha(cw))]))
put('sar_catalogue',p.parse_sar(r('sar.json'),[src('sar.json')],p.now().isoformat()))
for f in ('metadata.json','river_figshare.json','country_meta.json','meta.json','meta2.json'):
    shutil.copyfile(R/f,p.DATA/'source_metadata'/f)
u='https://odims.ospar.org/public/submissions/marine_litter_beach_monitoring/median-total-counts-beach/2022-05/001/ospar_median_total_counts_beach_2022_05_001-gis.zip'
if (R/'ospar.zip').is_file():
    with zipfile.ZipFile(io.BytesIO(r('ospar.zip'))) as z:
        f=next(n for n in z.namelist() if n.endswith('.shp'));s={ext:io.BytesIO(z.read(f[:-3]+ext)) for ext in ('shp','shx','dbf')};rd=shapefile.Reader(**s);rows=[]
        for sr in rd.iterShapeRecords():
            i,y,x,v=sr.record;y,x=p.point(y,x)
            if abs(x-sr.shape.points[0][0])>1e-6 or abs(y-sr.shape.points[0][1])>1e-6 or v<0:raise ValueError('Invalid OSPAR geometry/value')
            rows.append(dict(id=i,lat=y,lon=x,median_total_count=int(v)))
        assert len(rows)==114 and len(set(x['id'] for x in rows))==114
    put('ospar_beach_litter',simple('OSPAR median total beach litter counts at 114 North-East Atlantic survey sites, 2018–2020, version 001; NOT worldwide or India coverage',rows,'2020',[src('ospar.zip',u)]))
