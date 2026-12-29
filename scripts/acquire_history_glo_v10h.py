from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from live_engine.glo_live_v10h import ARCH
from live_engine.glo_live_v10h.io import req,save,now,save_reference
from live_engine.glo_live_v10h.acquire import GDACS
def query(year):
 p={'eventlist':'FL','fromdate':f'{year}-01-01','todate':f'{year}-12-31','alertlevel':'red;orange;green'}
 try:
  a,h=req(GDACS,p,limit=20_000_000)
  if a.get('type')!='FeatureCollection':raise ValueError('schema')
  out=[]
  for f in a.get('features',[]):
   g=f.get('geometry') or {};v=f.get('properties') or {}
   if g.get('type')!='Point' or v.get('eventtype')!='FL':continue
   x,y=map(float,g['coordinates'][:2])
   if not (66<=x<=98 and 23<=y<=36):continue
   id=str(v.get('eventid',''));t=str(v.get('fromdate',''))[:10]
   try:date.fromisoformat(t)
   except ValueError:continue
   if id and t.startswith(str(year)):out.append({'source':'GDACS','event_id':id,'name':str(v.get('name') or v.get('eventname') or 'Reported flood'),'start_date':t,'end_date':str(v.get('todate',''))[:10],'country':str(v.get('country','')),'longitude':x,'latitude':y,'source_url':'https://www.gdacs.org/report.aspx?eventtype=FL&eventid='+id})
  return {'parameters':p,'raw_sha256':h,'total_features':len(a.get('features',[])),'rows':out,'status':'retrieved'}
 except Exception as e:return {'parameters':p,'status':'unavailable','reason':str(e)[:120],'rows':[]}
if __name__=='__main__':
 with ThreadPoolExecutor(max_workers=2) as pool:q=list(pool.map(query,range(2022,2026)))
 rows={r['event_id']:r for p in q for r in p['rows']}
 if rows:save_reference('gdacs_history',{'source':GDACS,'retrieved_utc':now(),'queries':[{k:v for k,v in p.items() if k!='rows'} for p in q],'rows':list(rows.values()),'definition':'Bounded GDACS regional event centre catalogue, not complete or flood footprint'})
 print('rows',len(rows),'queries',[(p['parameters']['fromdate'],p['status'],p.get('total_features'),len(p['rows'])) for p in q])
